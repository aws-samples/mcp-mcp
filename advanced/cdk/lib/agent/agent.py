import boto3
import os

from contextlib import asynccontextmanager
from bedrock_agentcore import BedrockAgentCoreApp
from strands import Agent, tool
from strands.models import BedrockModel
from strands.tools.mcp.mcp_client import MCPClient
from mcp_proxy_for_aws.client import aws_iam_streamablehttp_client

AWS_DEFAULT_REGION = os.environ.get("AWS_DEFAULT_REGION")
GATEWAY_URL = os.environ.get("GATEWAY_URL")
THING_GROUP_NAME = os.environ.get("THING_GROUP_NAME")

# AgentCore Runtime Appを初期化
app = BedrockAgentCoreApp()


class MCPMCPAgentTool:
    """Raspberry Pi上のMincraftを遠隔から操作するAgent"""

    def __init__(self, gateway_url: str):
        self.gateway_url = gateway_url

    @asynccontextmanager
    async def create_streamable_http_transport(self):
        """
        IAMを使った認証のため、SIGV4を利用するstreamablehttp clientを作成する
        https://github.com/aws/mcp-proxy-for-aws
        """

        async with aws_iam_streamablehttp_client(
            endpoint=self.gateway_url,
            aws_service="bedrock-agentcore",
            aws_region=AWS_DEFAULT_REGION,
        ) as result:
            yield result

    @tool
    def invoke_mcpmcp_agent(self, thing_name: str, instruction: str):
        """Minecraftの操作をするMCPサーバを利用するAgent tool
        Args:
            thing_name: AWS IoT Thing name
            instruction: instructions for the agent
        Returns:
            {"device": "ThingName": "result": "result from device"}
        """
        device_prompt = f"""
    You are a Minecraft specialist for device: {thing_name}
    You must:
    1. Always capture current situation first
    2. Respond based on YOUR device's specific context
    3. Report results back to orchestrator agent
    4. Coordinate with other devices when requested

    Target device: {thing_name}
    """

        mcp_client = MCPClient(lambda: self.create_streamable_http_transport())

        model = BedrockModel(model_id="jp.anthropic.claude-haiku-4-5-20251001-v1:0")
        with mcp_client:
            mcp_tools = mcp_client.list_tools_sync()

            mcpmcp_agent = Agent(
                model=model, tools=[mcp_tools], system_prompt=device_prompt
            )

            # デバイス固有の指示でエージェント実行
            target = f"\n操作対象デバイス: {thing_name}\n指示: {instruction}"
            response = mcpmcp_agent(target)

            return {
                "device": thing_name,
                "result": response.message["content"][0]["text"],
            }


def get_things_in_group(thing_group_name: str) -> list:
    """Thing Group内のデバイス一覧を取得"""
    iot_client = boto3.client("iot")
    response = iot_client.list_things_in_thing_group(thingGroupName=thing_group_name)
    return response["things"]


ORCHESTRTOR_PROMPT = """
You are the Coordinator of Minecraft Agent.
You manage multiple device agents and coordinate their actions.

Available devices: {thing_names}

Your responsibilities:
1. Analyze user requests and break them into device-specific tasks
2. Call individual device agents with specific instructions
3. Coordinate between devices for complex builds
4. Aggregate results from all devices

You can call device agents using: invoke_mcpmcp_agent(thing_name, instruction)
"""


@app.entrypoint
def invoke(payload):
    """AgentCore Runtimeエントリーポイント関数"""

    # 画面で入力されたプロンプト
    app.logger.info(payload)
    user_input = payload.get("prompt", "")

    # デバイス上のMinecraftを遠隔から操作するためのAgent
    mcpmcp_tool = MCPMCPAgentTool(GATEWAY_URL)

    model = BedrockModel(model_id="jp.anthropic.claude-haiku-4-5-20251001-v1:0")

    # Thing Group内のデバイス一覧取得
    thing_names = get_things_in_group(THING_GROUP_NAME)
    app.logger.info(f"Devices in {THING_GROUP_NAME}: {thing_names}")

    # Orchestrator Agent用プロンプト生成
    orchestrator_prompt = ORCHESTRTOR_PROMPT.format(thing_names=thing_names)

    orchestrator_agent = Agent(
        model=model,
        tools=[mcpmcp_tool.invoke_mcpmcp_agent],
        system_prompt=orchestrator_prompt,
    )

    # Orchestrator Agentを実行
    target = f"\nThing Group: {THING_GROUP_NAME}\nDevices: {thing_names}\nUser Request: {user_input}"
    response = orchestrator_agent(target)
    app.logger.info(response)

    return response.message["content"][0]["text"]


if __name__ == "__main__":
    app.run()
    # invoke({"prompt": "Create a house for me."})
