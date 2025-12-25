import * as cdk from 'aws-cdk-lib';
import { Construct } from 'constructs';
import { WebApp } from './constructs/webapp';
import { McpMcpAgent } from './constructs/mcpagent';

export class MCPMCPStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props?: cdk.StackProps) {
    super(scope, id, props);

    const agent = new McpMcpAgent(this, 'McpMcpAgent', {});

    // WebAppに必要なリソースを作成
    // TODO: S3+CloudFrontを使ってホストする場合は、このスタックに処理を追加
    new WebApp(this, 'WebApp', {
      runtimeARN: agent.runtimeARN,
    });
  }
}
