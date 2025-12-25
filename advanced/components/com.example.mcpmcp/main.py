# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0

import json
import logging
import signal
import os
from mcpi.minecraft import Minecraft

from awsiot.greengrasscoreipc.clientv2 import GreengrassCoreIPCClientV2
import time

# ログの設定
logger = logging.getLogger()
logger.setLevel(logging.INFO)
handler = logging.StreamHandler()
handler.setFormatter(
    logging.Formatter("[%(levelname)8s] %(filename)s(%(lineno)s) %(message)s")
)
logger.addHandler(handler)

config = {}  # RecipeのConfig
start_shutdown = False  # プロセスの終了が呼ばれたかを判断
ipc_client = None  # IPC通信用のクライアント
client_configuration_subscription_operation = None
report_topic_name = "test/report"  # default settings
command_topic_name = "test/command"  # default settings
thing_name = os.environ.get("AWS_IOT_THING_NAME")


def get_configuration():
    """
    ComponentConfiguration の情報を取得
    """
    global config, report_topic_name, command_topic_name
    logger.info("Get Config:AppSettings")

    res = ipc_client.get_configuration()
    config = res.value["AppSettings"]
    # ログレベルを設定
    logger.setLevel(logging._nameToLevel[config.get("LogLevel", "INFO").upper()])
    # Topicを指定
    report_topic_base = config.get("ReportTopic", "test/ping")
    report_topic_name = f"{report_topic_base}/{thing_name}"
    command_topic_base = config.get("CommandTopic", "test/command")
    command_topic_name = f"{command_topic_base}/{thing_name}"
    logger.info(config)


def on_configuration_update_event(event):
    """
    RecipeのConfigが変更された時に呼ばれる。新しいConfigの情報を取得する
    """
    global config
    logger.info("Config update")
    try:
        # コンポーネントの設定情報を取得
        config = get_configuration()
    except Exception as e:
        logger.error(e)


def subscribe_configuration_updates():
    """
    RecipeのConfigがデプロイ時に変更されたかをサブスクライブする
    """
    global client_configuration_subscription_operation

    logger.info("subscribe_configuration_updates")
    if client_configuration_subscription_operation == None:
        # SubscribeToConfigurationUpdate returns a tuple with the response and the operation.
        (
            _,
            client_configuration_subscription_operation,
        ) = ipc_client.subscribe_to_configuration_update(
            on_stream_event=on_configuration_update_event
        )
        logger.info("Subscribe to component config updates")


def publish_report(report_id, return_code, result):
    """
    レポートをPublishする
    """
    global ipc_client
    logger.info(f"report_id: {report_id}, return_code: {return_code}")
    logger.info(result)

    try:
        publish_message = {
            "id": report_id,
            "return_code": return_code,
            "result": result,
        }
        ipc_client.publish_to_iot_core(
            topic_name=report_topic_name, qos=1, payload=json.dumps(publish_message)
        )
    except Exception as e:
        logger.error(e)


def on_message_arrived(event):
    """
    SubscribeしたTopicに届いたメッセージを受けとる
    """

    payload = event.message.payload.decode()
    # Minecraftの操作を行う
    msg = json.loads(payload)
    logger.info(msg)

    # Minecraftサーバーに接続
    mc = None
    result = None
    return_code = 4

    try:
        mc = connect_to_minecraft()
    except Exception as e:
        logger.error(e)
        publish_report(msg["id"], 2, "")
        return

    # 受信したコマンドに従って操作コマンドを送る
    try:
        cmd = msg["command"]
        if cmd == "getBlock":
            result = mc.getBlock(msg["x"], msg["y"], msg["z"])
            return_code = 0
        elif cmd == "getHeight":
            result = mc.getHeight(msg["x"], msg["z"])
            return_code = 0
        elif cmd == "getPlayerPos":
            if "tile" in msg and msg["tile"]:
                pos = mc.player.getTilePos()
            else:
                pos = mc.player.getPos()
            result = {"x": pos.x, "y": pos.y, "z": pos.z}
            return_code = 0
        elif cmd == "postToChat":
            mc.postToChat(msg["message"])
            result = "チャットにメッセージを投稿しました"
            return_code = 0
        elif cmd == "setBlock":
            if "blockData" in msg and msg["blockData"] is not None:
                mc.setBlock(
                    msg["x"],
                    msg["y"],
                    msg["z"],
                    int(msg["blockType"]),
                    msg["blockData"],
                )
                result = (
                    "ブロック(ID: {}, データ値: {})を ({},{},{}) に設置しました".format(
                        msg["blockType"], msg["blockData"], msg["x"], msg["y"], msg["z"]
                    )
                )
            else:
                mc.setBlock(msg["x"], msg["y"], msg["z"], int(msg["blockType"]))
                result = "ブロック(ID: {})を ({},{},{}) に設置しました".format(
                    msg["blockType"], msg["x"], msg["y"], msg["z"]
                )
            return_code = 0
        elif cmd == "setBlocks":
            # ブロックを設置
            mc.setBlocks(
                msg["x0"],
                msg["y0"],
                msg["z0"],
                msg["x1"],
                msg["y1"],
                msg["z1"],
                msg["blockType"],
            )
            result = "ブロック(ID: {})を ({},{},{}) から ({},{},{}) の範囲に設置しました".format(
                msg["blockType"],
                msg["x0"],
                msg["y0"],
                msg["z0"],
                msg["x1"],
                msg["y1"],
                msg["z1"],
            )
            return_code = 0
        elif cmd == "setPlayerPos":
            if "tile" in msg and msg["tile"]:
                mc.player.setTilePos(msg["x"], msg["y"], msg["z"])
                result = "プレイヤーのタイル位置を ({},{},{}) に設定しました".format(
                    msg["x"], msg["y"], msg["z"]
                )
            else:
                mc.player.setPos(msg["x"], msg["y"], msg["z"])
                result = "プレイヤーの位置を ({},{},{}) に設定しました".format(
                    msg["x"], msg["y"], msg["z"]
                )
            return_code = 0
    except Exception as e:
        result = str(e)
        return_code = 1

    publish_report(msg["id"], return_code, result)


def connect_to_minecraft(max_retries=3, retry_delay=2):
    """Minecraftサーバーへの接続を試みる（リトライ機能付き）"""
    for attempt in range(max_retries):
        try:
            mc = Minecraft.create()
            return mc
        except ConnectionRefusedError:
            if attempt < max_retries - 1:
                logger.info(
                    f"接続が拒否されました。{retry_delay}秒後に再試行します... ({attempt+1}/{max_retries})"
                )
                time.sleep(retry_delay)
            else:
                raise ConnectionError(
                    "Minecraftサーバーへの接続が拒否されました。サーバーが起動しているか確認してください。"
                )
        except Exception as e:
            raise ConnectionError(
                f"Minecraftサーバーへの接続中にエラーが発生しました: {str(e)}"
            )


def main():
    global ipc_client, start_shutdown

    ipc_client = GreengrassCoreIPCClientV2()
    # RecipeのConfigを取得
    get_configuration()
    # RecipeのConfigをサブスクライブ
    subscribe_configuration_updates()
    res, sub_client = ipc_client.subscribe_to_iot_core(
        topic_name=command_topic_name, qos=1, on_stream_event=on_message_arrived
    )
    # sub_client.activate(request=res)

    while not start_shutdown:
        # コマンドを待ち受ける
        time.sleep(1)

    exit(1)


def sigterm_handler(signum, frame) -> None:
    global start_shutdown
    start_shutdown = True
    logger.info("signal: {}".format(signum))


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, sigterm_handler)
    main()
