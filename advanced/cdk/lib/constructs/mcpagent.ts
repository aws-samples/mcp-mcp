import { CfnOutput, Stack, Duration, RemovalPolicy } from 'aws-cdk-lib';
import { Construct } from 'constructs';
import { aws_iam, aws_dynamodb, aws_lambda, aws_logs } from 'aws-cdk-lib';
import * as aws_bedrockagentcore_alpha from '@aws-cdk/aws-bedrock-agentcore-alpha';
import * as aws_iot_alpha from '@aws-cdk/aws-iot-alpha';
import * as aws_iot_actions_alpha from '@aws-cdk/aws-iot-actions-alpha';
import path from 'path';

type McpMcpAgentProps = {};

export class McpMcpAgent extends Construct {
  public readonly runtimeARN: string;
  constructor(scope: Construct, id: string, props: McpMcpAgentProps) {
    super(scope, id);

    // コマンドの結果を保存するTable
    const commandResultTable = new aws_dynamodb.TableV2(this, 'CommandResult', {
      partitionKey: { name: 'id', type: aws_dynamodb.AttributeType.STRING },
      sortKey: { name: 'thing_name', type: aws_dynamodb.AttributeType.STRING },
      removalPolicy: RemovalPolicy.DESTROY,
      billing: aws_dynamodb.Billing.onDemand(),
      encryption: aws_dynamodb.TableEncryptionV2.awsManagedKey(),
      timeToLiveAttribute: 'ttl',
    });

    // Greengrassから送信された結果をDynamoDBに保存する為のIoT Rule
    new aws_iot_alpha.TopicRule(this, 'CommandReport', {
      sql: aws_iot_alpha.IotSql.fromStringAsVer20160323(
        "SELECT id, topic(3) as thing_name, return_code, result, (timestamp() + 86400000) as ttl FROM 'mcpmcp/report/#'"
      ),
      actions: [
        new aws_iot_actions_alpha.DynamoDBv2PutItemAction(commandResultTable),
        // for debuging
        new aws_iot_actions_alpha.IotRepublishMqttAction(
          'republish/${topic()}',
          {
            qualityOfService:
              aws_iot_actions_alpha.MqttQualityOfService.ZERO_OR_MORE_TIMES,
          }
        ),
      ],
    });

    // Lambda layer for Lambda Powertools
    // For install instruction, See: https://docs.aws.amazon.com/powertools/python/latest/#lambda-layer
    const lambdaPowertools = aws_lambda.LayerVersion.fromLayerVersionArn(
      this,
      'lambda-powertools-layer',
      `arn:aws:lambda:${
        Stack.of(this).region
      }:017000801446:layer:AWSLambdaPowertoolsPythonV3-python313-arm64:23`
    );

    // MCPMCPサーバとなるLambdaのログ
    const lambdaLogGroup = new aws_logs.LogGroup(this, 'LambdaLogGroup', {
      retention: aws_logs.RetentionDays.ONE_MONTH,
      removalPolicy: RemovalPolicy.DESTROY,
    });

    // MCPMCPサーバとなるLambdaのRole
    const lambdaExecutionRole = new aws_iam.Role(this, 'LambdaExecutionRole', {
      assumedBy: new aws_iam.ServicePrincipal('lambda.amazonaws.com'),
      inlinePolicies: {
        AllowIoTCore: new aws_iam.PolicyDocument({
          statements: [
            new aws_iam.PolicyStatement({
              effect: aws_iam.Effect.ALLOW,
              actions: ['iot:Publish'],
              resources: ['*'],
            }),
          ],
        }),
      },
    });
    lambdaLogGroup.grantWrite(lambdaExecutionRole);
    commandResultTable.grantReadWriteData(lambdaExecutionRole);

    // MCPMCPサーバとなるLambda
    const mcpmcpHandler = new aws_lambda.Function(this, `MCPMCPLambda`, {
      runtime: aws_lambda.Runtime.PYTHON_3_13,
      architecture: aws_lambda.Architecture.ARM_64,
      role: lambdaExecutionRole,
      handler: 'index.handler',
      code: aws_lambda.Code.fromAsset('lib/lambda/mcp'),
      environment: {
        POWERTOOLS_LOG_LEVEL: 'DEBUG',
        COMMAND_TOPIC: 'minecraft/command',
        DYNAMODB_TABLE_NAME: commandResultTable.tableName,
      },
      tracing: aws_lambda.Tracing.ACTIVE,
      memorySize: 128,
      logGroup: lambdaLogGroup,
      layers: [lambdaPowertools],
      timeout: Duration.seconds(30),
    });

    const gateway = new aws_bedrockagentcore_alpha.Gateway(this, 'Gateway', {
      gatewayName: 'mcpmcpgateway',
      authorizerConfiguration: new aws_bedrockagentcore_alpha.IamAuthorizer(),
    });

    const target = aws_bedrockagentcore_alpha.GatewayTarget.forLambda(
      this,
      'GatewayTarget',
      {
        gatewayTargetName: 'mcpmcp-lambda',
        gateway: gateway,
        lambdaFunction: mcpmcpHandler,
        toolSchema: aws_bedrockagentcore_alpha.ToolSchema.fromLocalAsset(
          path.join(__dirname, '../lambda/mcp/schema.json')
        ),
      }
    );

    const agentRuntimeArtifact =
      aws_bedrockagentcore_alpha.AgentRuntimeArtifact.fromAsset(
        path.join(__dirname, '../agent')
      );

    const runtime = new aws_bedrockagentcore_alpha.Runtime(this, 'Runtime', {
      runtimeName: 'MCPMCPAgentRuntime',
      agentRuntimeArtifact: agentRuntimeArtifact,
      environmentVariables: {
        AWS_DEFAULT_REGION: Stack.of(this).region,
        GATEWAY_URL: gateway.gatewayUrl!,
        THING_GROUP_NAME: 'RpiMCP',
      },
    });
    runtime.node.addDependency(gateway);
    runtime.addToRolePolicy(
      new aws_iam.PolicyStatement({
        effect: aws_iam.Effect.ALLOW,
        actions: [
          'bedrock:InvokeModel',
          'bedrock:InvokeModelWithResponseStream',
        ],
        resources: [
          'arn:aws:bedrock:*::foundation-model/*',
          `arn:aws:bedrock:${Stack.of(this).region}:${
            Stack.of(this).account
          }:*`,
        ],
      })
    );
    runtime.addToRolePolicy(
      new aws_iam.PolicyStatement({
        actions: ['iot:ListThingsInThingGroup'],
        resources: [
          `arn:aws:iot:${Stack.of(this).region}:${
            Stack.of(this).account
          }:thinggroup/RpiMCP`,
        ],
      })
    );
    gateway.grantInvoke(runtime);

    this.runtimeARN = runtime.agentRuntimeArn;
    new CfnOutput(this, `RuntimeARN`, {
      value: runtime.agentRuntimeArn,
      key: 'RuntimeARN',
    });
  }
}
