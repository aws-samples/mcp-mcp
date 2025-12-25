# AWS IoT Greengrassを使ってラズパイで動いている Minecraft を操作する

このサンプルは [Buildersflash](https://aws.amazon.com/jp/builders-flash/)の記事「クラウドを利用して、MCP (Model Context Protocol) で MCP (Minecraft Play)して親の威厳をもう一度取り戻す冬 〜 AWS IoT サービスを添えて 〜」で利用しているサンプルです。
セットアップの詳しい方法については記事を参考にしてください。

アドバンスド版では、ラズパイに AWS IoT Greengrass をセットアップし、Minecraftを操作する為のカスタムコンポーネントを実行します。
このコンポーネントを AWS IoT Core 経由でコマンドを送ったり結果を受け取る MCP サーバを通して操作します。
MCP サーバとそれを利用する Strands Agents は Amazon Bedrock AgentCore Runtime と Gateway を利用しています。

アーキテクチャ

![アーキテクチャ](/advanced/images/architecture.png)

## 各ディレクトリの説明

advancedのディレクトリには、以下のサンプルが含まれています

- cdk
  - Bedrock AgentCore Runtime 上で動く Strands Agent を使った Agent と AWS IoT Greengrass 上で動くMinecraftを操作する機能を提供する MCP サーバ (Lambda) を利用する為の Gateway の環境を構築します
- components
  - AWS IoT Greengrass 上で動作するMinecraftを操作する為のコンポーネント
- gginstaller
  - 大量のラズパイを効率的にセットアップする為の AWS IoT Greengrass インストーラー
- webapp
  - Minecraftに対して指示を出す Web UI のサンプル
