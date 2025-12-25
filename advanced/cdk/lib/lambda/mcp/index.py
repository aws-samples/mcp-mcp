from typing import Dict, Any, Optional, Union
import boto3
from datetime import datetime
import json
import time
import uuid
import os
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.utilities.typing import LambdaContext

logger = Logger(service="mcp_lambda")
tracer = Tracer()

DYNAMODB_TABLE_NAME = os.environ.get("DYNAMODB_TABLE_NAME")
TOPIC_BASE = "mcpmcp/"
TOPIC_COMMAND = f"{TOPIC_BASE}command"

iot_client = boto3.client("iot-data")
dynamodb_client = boto3.resource("dynamodb")
response_table = dynamodb_client.Table(DYNAMODB_TABLE_NAME)


def send_message_and_wait(
    command: str,
    thing_name: str,
    message: Dict[str, Any],
    timeout: int = 10,
    required_result: bool = True,
) -> Optional[Dict[str, Any]]:
    """IoTメッセージを送信し、レスポンスを待機"""

    request_id = str(uuid.uuid4())
    header = {"id": request_id, "command": command}
    message = header | message
    logger.debug(message)

    device_topic = f"{TOPIC_COMMAND}/{thing_name}"
    iot_client.publish(topic=device_topic, payload=json.dumps(message))
    if not required_result:
        return None

    time.sleep(1)

    start_time = datetime.now()
    while (datetime.now() - start_time).seconds < timeout:
        try:
            response = response_table.get_item(
                Key={"id": request_id, "thing_name": thing_name}
            )
            if "Item" in response:
                return {
                    "return_code": response["Item"]["return_code"],
                    "response": response["Item"]["result"],
                }
        except Exception as e:
            logger.error(e)

        logger.debug("Waiting response")
        time.sleep(1)  # 1秒待機

    return {"return_code": -1, "response": "Command time out."}


def get_error_message(response_code: int, response_message: str) -> str:
    """エラーメッセージを生成"""
    error_msg = f"Command failed with return code {response_code}: {response_message}"
    logger.error(error_msg)

    # エラーコードに基づいた詳細なエラーメッセージ
    error_details = {
        -1: "Command time out.",
        1: "Invalid value provided",
        2: "Connection error to Minecraft server",
        3: "Invalid argument",
        4: "Unexpected error in script execution",
    }

    error_detail = error_details.get(response_code, "Unknown error")
    result = f"Error: {error_detail} - {error_msg}"
    logger.error(result)
    return result


def get_block(thing_name: str, x: int, y: int, z: int) -> Union[int, str]:
    """
    Get the block type at the specified coordinates.

    Args:
        thing_name: Target thing name
        x: x coordinate, required, int
        y: y coordinate, required, int
        z: z coordinate, required, int

    Returns:
        Block type ID as an integer
    """
    logger.info(f"get_block thing_name: {thing_name}, x: {x}, y: {y}, z: {z}")
    # 入力値の検証
    try:
        # 整数型の検証
        for param_name, param_value in [("x", x), ("y", y), ("z", z)]:
            if not isinstance(param_value, int):
                error_msg = f"Parameter {param_name} must be an integer, got {type(param_value).__name__}"
                return get_error_message(1, error_msg)

        # y座標の範囲検証
        if y < 0 or y > 255:
            error_msg = f"y must be between 0 and 255, got {y}"
            return get_error_message(1, error_msg)
    except Exception as e:
        error_msg = f"Parameter validation error: {str(e)}"
        return get_error_message(1, error_msg)

    # コマンドの送信
    message = {"x": x, "y": y, "z": z}
    result = send_message_and_wait("getBlock", thing_name, message)

    # 実行結果の処理
    if result["return_code"] == 0:
        logger.info(f"Command executed successfully: {result["response"]}")
        return result["response"]
    else:
        return get_error_message(result["return_code"], result["response"])


def set_block(
    thing_name: str,
    x: int,
    y: int,
    z: int,
    blockType: int,
    blockData: Optional[int] = None,
) -> str:
    """
    Set a block at the specified coordinates.

    Args:
        thing_name: Target thing name
        x: x coordinate, required, int
        y: y coordinate, required, int
        z: z coordinate, required, int
        blockType: type of block to set (0-255), required, int
        blockData: data value for the block (0-15), optional, int

    Returns:
        Result message
    """
    logger.info(
        f"set_block thing_name: {thing_name}, x: {x}, y: {y}, z: {z}, blockType: {blockType}, blockData: {blockData}"
    )
    # 入力値の検証 / Input validation
    try:
        # 整数型の検証
        for param_name, param_value in [
            ("x", x),
            ("y", y),
            ("z", z),
            ("blockType", blockType),
        ]:
            if not isinstance(param_value, int):
                error_msg = f"Parameter {param_name} must be an integer, got {type(param_value).__name__}"
                return get_error_message(1, error_msg)

        # blockDataが指定されている場合は整数型の検証
        if blockData is not None and not isinstance(blockData, int):
            error_msg = f"Parameter blockData must be an integer, got {type(blockData).__name__}"
            return get_error_message(1, error_msg)

        # blockType の範囲検証
        if blockType < 0 or blockType > 255:
            error_msg = f"blockType must be between 0 and 255, got {blockType}"
            return get_error_message(1, error_msg)

        # blockData の範囲検証（指定されている場合）
        if blockData is not None and (blockData < 0 or blockData > 15):
            error_msg = f"blockData must be between 0 and 15, got {blockData}"
            return get_error_message(1, error_msg)

        # y座標の範囲検証
        if y < 0 or y > 255:
            error_msg = f"y must be between 0 and 255, got {y}"
            return get_error_message(1, error_msg)
    except Exception as e:
        error_msg = f"Parameter validation error: {str(e)}"
        return get_error_message(1, error_msg)

    # コマンドの送信
    message = {
        "x": x,
        "y": y,
        "z": z,
        "blockType": str(blockType),
    }
    if blockData is not None:
        message["blockData"] = str(blockData)
    result = send_message_and_wait("setBlock", thing_name, message)

    # 実行結果の処理
    if result["return_code"] == 0:
        logger.info(f"Command executed successfully: {result["response"]}")
        return result["response"]
    else:
        return get_error_message(result["return_code"], result["response"])


def set_blocks(
    thing_name: str,
    x0: int,
    y0: int,
    z0: int,
    x1: int,
    y1: int,
    z1: int,
    blockType: int,
) -> str:
    """
    A function that places Blocks within the range of a 3D bounding box specified by arguments (defined by coordinates 1(x,y,z) and 2(x,y,z)) in Minecraft.

    Args:
        thing_name: Target thing name
        x0: x value of coordinate 0, required , int
        y0: y value of coordinate 0, required , int
        z0: z value of coordinate 0, required , int
        x1: x value of coordinate 1, required , int
        y1: y value of coordinate 1, required , int
        z1: z value of coordinate 1, required , int
        BlockType: required
            Air is 0
            Stone is 1
            Grass is 2
            Dirt is 3
            Cobblestone is 4
            Oak Wood Plank is 5
            Oak Sapling is 6
            Bedrock is 7
            Flowing Water is 8
            Still Water is 9
            Flowing Lava is 10
            Still Lava is 11
            Sand is 12
            Gravel is 13
            Gold Ore is 14
            Iron Ore is 15
            Coal Ore is 16
            Oak Wood is 17
            Sponge is 19
            Glass is 20
            Lapis Lazuli Ore is 21
            Lapis Lazuli Block is 22
            Dispenser is 23
            Sandstone is 24
            Note Block is 25
            Bed is 26
            Powered Rail is 27
            Detector Rail is 28
            Sticky Piston is 29
            Cobweb is 30
            Dead Shrub is 31
            Dead Bush is 32
            Piston is 33
            Piston Head is 34
            White Wool is 35
            Dandelion is 37
            Poppy is 38
            Brown Mushroom is 39
            Red Mushroom is 40
            Gold Block is 41
            Iron Block is 42
            Double Stone Slab is 43
            Stone Slab is 44
            Bricks is 45
            TNT is 46
            Bookshelf is 47
            Moss Stone is 48
            Obsidian is 49
            Torch is 50
            Fire is 51
            Monster Spawner is 52
            Oak Wood Stairs is 53
            Chest is 54
            Redstone Wire is 55
            Diamond Ore is 56
            Diamond Block is 57
            Crafting Table is 58
            Wheat Crops is 59
            Farmland is 60
            Furnace is 61
            Burning Furnace is 62
            Standing Sign Block is 63
            Oak Door Block is 64
            Ladder is 65
            Rail is 66
            Cobblestone Stairs is 67
            Wallmounted Sign Block is 68
            Lever is 69
            Stone Pressure Plate is 70
            Iron Door Block is 71
            Wooden Pressure Plate is 72
            Redstone Ore is 73
            Glowing Redstone Ore is 74
            Redstone Torch Off is 75
            Redstone Torch On is 76
            Stone Button is 77
            Snow is 78
            Ice is 79
            Snow Block is 80
            Cactus is 81
            Clay is 82
            Sugar Canes is 83
            Jukebox is 84
            Oak Fence is 85
            Pumpkin is 86
            Netherrack is 87
            Soul Sand is 88
            Glowstone is 89
            Nether Portal is 90
            Jack O'Lantern is 91
            Cake Block is 92
            Redstone Repeater Block Off is 93
            Redstone Repeater Block On is 94
            White Stained Glass is 95
            Wooden Trapdoor is 96
            Stone Monster Egg is 97
            Stone Bricks is 98
            Brown Mushroom Block is 99
            Red Mushroom Block is 100
            Iron Bars is 101
            Glass Pane is 102
            Melon Block is 103
            Pumpkin Stem is 104
            Melon Stem is 105
            Vines is 106
            Oak Fence Gate is 107
            Brick Stairs is 108
            Stone Brick Stairs is 109
            Mycelium is 110
            Lily Pad is 111
            Nether Brick is 112
            Nether Brick Fence is 113
            Nether Brick Stairs is 114
            Nether Wart is 115
            Enchantment Table is 116
            Brewing Stand is 117
            Cauldron is 118
            End Portal is 119
            End Portal Frame is 120
            End Stone is 121
            Dragon Egg is 122
            Redstone Lamp Inactive is 123
            Redstone Lamp Active is 124
            Double Oak Wood Slab is 125
            Oak Wood Slab is 126
            Cocoa is 127
            Sandstone Stairs is 128
            Emerald Ore is 129
            Ender Chest is 130
            Tripwire Hook is 131
            Tripwire is 132
            Emerald Block is 133
            Spruce Wood Stairs is 134
            Birch Wood Stairs is 135
            Jungle Wood Stairs is 136
            Command Block is 137
            Beacon is 138
            Cobblestone Wall is 139
            Flower Pot is 140
            Carrots is 141
            Potatoes is 142
            Wooden Button is 143
            Mob Head is 144
            Anvil is 145
            Trapped Chest is 146
            Weighted Pressure Plate Light is 147
            Weighted Pressure Plate Heavy is 148
            Redstone Comparator Inactive is 149
            Redstone Comparator Active is 150
            Daylight Sensor is 151
            Redstone Block is 152
            Nether Quartz Ore is 153
            Hopper is 154
            Quartz Block is 155
            Quartz Stairs is 156
            Activator Rail is 157
            Dropper is 158
            White Hardened Clay is 159
            White Stained Glass Pane is 160
            Acacia Leaves is 161
            Acacia Wood is 162
            Acacia Wood Stairs is 163
            Dark Oak Wood Stairs is 164
            Slime Block is 165
            Barrier is 166
            Iron Trapdoor is 167
            Prismarine is 168
            Sea Lantern is 169
            Hay Bale is 170
            White Carpet is 171
            Hardened Clay is 172
            Block of Coal is 173
            Packed Ice is 174
            Sunflower is 175
            Freestanding Banner is 176
            Wallmounted Banner is 177
            Inverted Daylight Sensor is 178
            Red Sandstone is 179
            Red Sandstone Stairs is 180
            Double Red Sandstone Slab is 181
            Red Sandstone Slab is 182
            Spruce Fence Gate is 183
            Birch Fence Gate is 184
            Jungle Fence Gate is 185
            Dark Oak Fence Gate is 186
            Acacia Fence Gate is 187
            Spruce Fence is 188
            Birch Fence is 189
            Jungle Fence is 190
            Dark Oak Fence is 191
            Acacia Fence is 192
            Spruce Door Block is 193
            Birch Door Block is 194
            Jungle Door Block is 195
            Acacia Door Block is 196
            Dark Oak Door Block is 197
            End Rod is 198
            Chorus Plant is 199
            Chorus Flower is 200
            Purpur Block is 201
            Purpur Pillar is 202
            Purpur Stairs is 203
            Purpur Double Slab is 204
            Purpur Slab is 205
            End Stone Bricks is 206
            Beetroot Block is 207
            Grass Path is 208
            End Gateway is 209
            Repeating Command Block is 210
            Chain Command Block is 211
            Frosted Ice is 212
            Magma Block is 213
            Nether Wart Block is 214
            Red Nether Brick is 215
            Bone Block is 216
            Structure Void is 217
            Observer is 218
            White Shulker Box is 219
            Orange Shulker Box is 220
            Magenta Shulker Box is 221
            Light Blue Shulker Box is 222
            Yellow Shulker Box is 223
            Lime Shulker Box is 224
            Pink Shulker Box is 225
            Gray Shulker Box is 226
            Light Gray Shulker Box is 227
            Cyan Shulker Box is 228
            Purple Shulker Box is 229
            Blue Shulker Box is 230
            Brown Shulker Box is 231
            Green Shulker Box is 232
            Red Shulker Box is 233
            Black Shulker Box is 234
            White Glazed Terracotta is 235
            Orange Glazed Terracotta is 236
            Magenta Glazed Terracotta is 237
            Light Blue Glazed Terracotta is 238
            Yellow Glazed Terracotta is 239
            Lime Glazed Terracotta is 240
            Pink Glazed Terracotta is 241
            Gray Glazed Terracotta is 242
            Light Gray Glazed Terracotta is 243
            Cyan Glazed Terracotta is 244
            Purple Glazed Terracotta is 245
            Blue Glazed Terracotta is 246
            Brown Glazed Terracotta is 247
            Green Glazed Terracotta is 248
            Red Glazed Terracotta is 249
            Black Glazed Terracotta is 250
            White Concrete is 251
            White Concrete Powder is 252
            Structure Block is 255

    Returns:
        Result message
    """
    logger.info(
        f"set_blocks thing_name: {thing_name}, x0: {x0}, y0: {y0}, z0: {z0}, x1: {x1}, y1: {y1}, z1: {z1}, blockType: {blockType}"
    )
    # 入力値の検証
    try:
        # 整数型の検証
        for param_name, param_value in [
            ("x0", x0),
            ("y0", y0),
            ("z0", z0),
            ("x1", x1),
            ("y1", y1),
            ("z1", z1),
            ("blockType", blockType),
        ]:
            if not isinstance(param_value, int):
                error_msg = f"Parameter {param_name} must be an integer, got {type(param_value).__name__}"
                return get_error_message(1, error_msg)

        # blockType の範囲検証
        if blockType < 0 or blockType > 255:
            error_msg = f"blockType must be between 0 and 255, got {blockType}"
            return get_error_message(1, error_msg)
    except Exception as e:
        error_msg = f"Parameter validation error: {str(e)}"
        return get_error_message(1, error_msg)

    # コマンドの送信
    message = {
        "x0": x0,
        "y0": y0,
        "z0": z0,
        "x1": x1,
        "y1": y1,
        "z1": z1,
        "blockType": blockType,
    }
    result = send_message_and_wait("setBlocks", thing_name, message)

    # 実行結果の処理
    if result["return_code"] == 0:
        logger.info(f"Command executed successfully: {result["response"]}")
        return result["response"]
    else:
        return get_error_message(result["return_code"], result["response"])


def get_player_position(
    thing_name: str, tile: bool = False
) -> Union[Dict[str, float], str]:
    """
    Get the player's current position.

    Args:
        thing_name: Target thing name
        tile: If True, get tile position instead of exact position, optional, bool

    Returns:
        Dictionary containing x, y, z coordinates
    """
    logger.info(f"get_player_position thing_name: {thing_name}, tile: {tile}")
    try:
        if not isinstance(tile, bool):
            error_msg = f"Parameter tile must be a boolean, got {type(tile).__name__}"
            return get_error_message(1, error_msg)
    except Exception as e:
        error_msg = f"Parameter validation error: {str(e)}"
        return get_error_message(1, error_msg)

    # コマンドの送信
    message = {}
    if tile:
        message["tile"] = True
    else:
        message["tile"] = False
    result = send_message_and_wait("getPlayerPos", thing_name, message)

    # 実行結果の処理
    if result["return_code"] == 0:
        logger.info(f"Command executed successfully: {result["response"]}")
        return result["response"]
    else:
        return get_error_message(result["return_code"], result["response"])


def set_player_position(
    thing_name: str, x: float, y: float, z: float, tile: bool = False
) -> str:
    """
    Set the player's position.

    Args:
        thing_name: Target thing name
        x: x coordinate, required, float
        y: y coordinate, required, float
        z: z coordinate, required, float
        tile: If True, set tile position instead of exact position, optional, bool

    Returns:
        Result message
    """
    logger.info(
        f"set_player_position thing_name: {thing_name}, x: {x}, y: {y}, z: {z}, tile: {tile}"
    )
    # 入力値の検証
    try:
        # 数値型の検証
        for param_name, param_value in [("x", x), ("y", y), ("z", z)]:
            if not isinstance(param_value, (int, float)):
                error_msg = f"Parameter {param_name} must be a number, got {type(param_value).__name__}"
                return get_error_message(1, error_msg)

        # tile パラメータの検証
        if not isinstance(tile, bool):
            error_msg = f"Parameter tile must be a boolean, got {type(tile).__name__}"
            return get_error_message(1, error_msg)

        # y座標の範囲検証
        if y < 0 or y > 255:
            error_msg = f"y must be between 0 and 255, got {y}"
            return get_error_message(1, error_msg)
    except Exception as e:
        error_msg = f"Parameter validation error: {str(e)}"
        return get_error_message(1, error_msg)

    # コマンドの送信
    message = {"x": x, "y": y, "z": z}
    result = send_message_and_wait("setPlayerPos", thing_name, message)

    # 実行結果の処理
    if result["return_code"] == 0:
        logger.info(f"Command executed successfully: {result["response"]}")
        return result["response"]
    else:
        return get_error_message(result["return_code"], result["response"])


def post_to_chat(thing_name: str, message: str) -> str:
    """
    Post a message to the Minecraft chat.

    Args:
        thing_name: Target thing name
        message: Message to post to chat, required, str

    Returns:
        Result message
    """
    logger.info(f"post_to_chat thing_name: {thing_name}, message: {message}")
    # 入力値の検証
    try:
        if not isinstance(message, str):
            error_msg = (
                f"Parameter message must be a string, got {type(message).__name__}"
            )
            return get_error_message(1, error_msg)

        if not message:
            error_msg = "Message cannot be empty"
            return get_error_message(1, error_msg)
    except Exception as e:
        error_msg = f"Parameter validation error: {str(e)}"
        return get_error_message(1, error_msg)

    # コマンドの送信
    message_payload = {"message": message}
    send_message_and_wait(
        "postToChat", thing_name, message_payload, required_result=False
    )

    return "送信しました"


def get_height(thing_name: str, x: int, z: int) -> Union[int, str]:
    """
    Get the height of the highest non-air block at the specified x,z coordinates.

    Args:
        thing_name: Target thing name
        x: x coordinate, required, int
        z: z coordinate, required, int

    Returns:
        Height (y-coordinate) as an integer
    """
    logger.info(f"get_height thing_name: {thing_name}, x: {x}, z:{z}")
    # 入力値の検証
    try:
        # 整数型の検証
        for param_name, param_value in [("x", x), ("z", z)]:
            if not isinstance(param_value, int):
                error_msg = f"Parameter {param_name} must be an integer, got {type(param_value).__name__}"
                return get_error_message(1, error_msg)
    except Exception as e:
        error_msg = f"Parameter validation error: {str(e)}"
        return get_error_message(1, error_msg)

    # コマンドの送信
    message = {"x": x, "z": z}
    result = send_message_and_wait("getHeight", thing_name, message)

    # 実行結果の処理
    if result["return_code"] == 0:
        logger.info(f"Command executed successfully: {result["response"]}")
        return result["response"]
    else:
        return get_error_message(result["return_code"], result["response"])


@logger.inject_lambda_context(log_event=True)
@tracer.capture_lambda_handler
def handler(event: Dict[str, Any], context: LambdaContext) -> Any:
    """Lambda関数のメインハンドラー"""

    logger.info(context)
    logger.info(event)
    delimiter = "___"

    # Get the tool name from the context
    originalToolName = context.client_context.custom["bedrockAgentCoreToolName"]
    toolName = originalToolName[originalToolName.index(delimiter) + len(delimiter) :]

    result = {}
    match toolName:
        case "get_block":
            result = get_block(**event)
        case "set_block":
            result = set_block(**event)
        case "set_blocks":
            result = set_blocks(**event)
        case "get_player_position":
            result = get_player_position(**event)
        case "set_player_position":
            result = set_player_position(**event)
        case "post_to_chat":
            result = post_to_chat(**event)
        case "get_height":
            result = get_height(**event)
        case _:
            result = None

    logger.info(result)
    return result
