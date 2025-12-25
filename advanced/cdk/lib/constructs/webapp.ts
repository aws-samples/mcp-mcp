import { Stack, RemovalPolicy, Duration, CfnOutput } from 'aws-cdk-lib';
import { Construct } from 'constructs';
import { aws_iam, aws_cognito, aws_cognito_identitypool } from 'aws-cdk-lib';

// 引数で渡す情報の定義
export interface WebAppProps {
  runtimeARN: string;
}

export class WebApp extends Construct {
  public readonly clientID: string;

  constructor(scope: Construct, id: string, props: WebAppProps) {
    super(scope, id);

    //////////////////////////////////////////////
    // Amazon Cognito
    //////////////////////////////////////////////

    // Web UIにログインするためのCognito user pool
    const userPool = new aws_cognito.UserPool(this, 'UserPool', {
      selfSignUpEnabled: false,
      featurePlan: aws_cognito.FeaturePlan.PLUS,
      removalPolicy: RemovalPolicy.DESTROY,
      passwordPolicy: {
        minLength: 12,
        requireLowercase: true,
        requireUppercase: true,
        requireDigits: true,
        requireSymbols: true,
        tempPasswordValidity: Duration.days(1),
      },
    });

    const mcpMCPServerPoolClient = userPool.addClient('UserPoolClient', {
      authFlows: {
        userPassword: true,
        userSrp: true,
      },
    });

    // ログインユーザーが直接Agent Core Runtimeを実行するのでIdentity poolを使用
    const identityPool = new aws_cognito_identitypool.IdentityPool(
      this,
      'IdentityPool',
      {
        authenticationProviders: {
          userPools: [
            new aws_cognito_identitypool.UserPoolAuthenticationProvider({
              userPool,
              disableServerSideTokenCheck: true,
              userPoolClient: mcpMCPServerPoolClient,
            }),
          ],
        },
      }
    );

    // 認証済みユーザーに権限を付与
    identityPool.authenticatedRole.attachInlinePolicy(
      new aws_iam.Policy(this, 'AuthUserPolicy', {
        statements: [
          new aws_iam.PolicyStatement({
            effect: aws_iam.Effect.ALLOW,
            actions: [
              'mobileanalytics:PutEvents',
              'cognito-sync:*',
              'cognito-identity:*',
            ],
            resources: ['*'],
          }),
          new aws_iam.PolicyStatement({
            effect: aws_iam.Effect.ALLOW,
            actions: ['bedrock-agentcore:InvokeAgentRuntime'],
            resources: [
              props.runtimeARN,
              `${props.runtimeARN}/runtime-endpoint/DEFAULT`,
            ],
          }),
        ],
      })
    );

    this.clientID = mcpMCPServerPoolClient.userPoolClientId;

    new CfnOutput(this, `UserPoolId`, {
      value: userPool.userPoolId,
      key: 'UserPoolId',
    });
    new CfnOutput(this, `UserPoolClientID`, {
      value: mcpMCPServerPoolClient.userPoolClientId,
      key: 'UserPoolClientID',
    });
    new CfnOutput(this, `IdentityPoolID`, {
      value: identityPool.identityPoolId,
      key: 'IdentityPoolID',
    });
  }
}
