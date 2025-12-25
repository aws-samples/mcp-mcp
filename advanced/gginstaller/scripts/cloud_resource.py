# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0

import os
import time
import boto3
from botocore.exceptions import ClientError
import json


iam_client = boto3.client("iam")
iot_client = boto3.client("iot")
s3_client = boto3.client("s3")

account_id = boto3.client("sts").get_caller_identity().get("Account")
region = os.environ.get("AWS_DEFAULT_REGION")

root_path = os.getcwd()

# 各種リソースの名前
apptag = [{"Key": "Buildersflash", "Value": "RpiMcp"}]
tes_role_name = "GreengrassRpiTesRole"
tes_role_default_policy_name = f"{tes_role_name}Default"
tes_role_component_policy_name = f"{tes_role_name}Component"
tes_alias_name = "GreengrassRpiTesAlias"
gg_group_name = "RpiMCP"
gg_iot_policy = "RpiMcpPolicy"
fp_role_name = "RpiMcpFleetProvisioningRole"
fp_template_name = "RpiMcpFP"
fp_cert_policy = "RpiMcpFPIoTPolicy"
gg_component_bucket_name = f"ggmcp-{account_id}-{region}"

# Greengrassのコンポーネントを保存するS3バケット
s3_bucket_arn = None
try:
    response = s3_client.head_bucket(Bucket=gg_component_bucket_name)
    print(f"Skip S3 Bucket create: {gg_component_bucket_name}")
except ClientError as e:
    if e.response["Error"]["Code"] == "404":
        print(f"Create S3 Bucket: {gg_component_bucket_name}")
        response = s3_client.create_bucket(
            Bucket=gg_component_bucket_name,
            CreateBucketConfiguration={"LocationConstraint": region},
        )

s3_bucket_arn = f"arn:aws:s3:::{gg_component_bucket_name}"

# Greengrassが利用するTESのRoleを作成
try:
    response = iam_client.get_role(RoleName=tes_role_name)
    tes_role_arn = response["Role"]["Arn"]
    print(f"Skip Role create: {tes_role_name}")
except ClientError as e:
    if e.response["Error"]["Code"] == "NoSuchEntity":
        print(f"Create TES Role: {tes_role_name}")
        response = iam_client.create_role(
            Path="/service-role/",
            RoleName=tes_role_name,
            Description="Used by Greengrass TES alias",
            MaxSessionDuration=3600,
            AssumeRolePolicyDocument=json.dumps(
                {
                    "Version": "2012-10-17",
                    "Statement": [
                        {
                            "Effect": "Allow",
                            "Principal": {
                                "Service": [
                                    "iot.amazonaws.com",
                                    "credentials.iot.amazonaws.com",
                                ]
                            },
                            "Action": "sts:AssumeRole",
                            "Condition": {
                                "StringEquals": {"aws:SourceAccount": account_id},
                                "ArnLike": {
                                    "aws:SourceArn": f"arn:aws:iot:{region}:{account_id}:rolealias/{tes_alias_name}"
                                },
                            },
                        }
                    ],
                }
            ),
            Tags=apptag,
        )
        tes_role_arn = response["Role"]["Arn"]
        response = iam_client.create_policy(
            PolicyName=tes_role_default_policy_name,
            PolicyDocument=json.dumps(
                {
                    "Version": "2012-10-17",
                    "Statement": [
                        {
                            "Effect": "Allow",
                            "Action": [
                                "iot:DescribeCertificate",
                                "logs:CreateLogGroup",
                                "logs:CreateLogStream",
                                "logs:PutLogEvents",
                                "logs:DescribeLogStreams",
                                "s3:GetBucketLocation",
                            ],
                            "Resource": "*",
                        },
                    ],
                }
            ),
            Tags=apptag,
        )
        iam_client.attach_role_policy(
            RoleName=tes_role_name, PolicyArn=response["Policy"]["Arn"]
        )
        response = iam_client.create_policy(
            PolicyName=tes_role_component_policy_name,
            PolicyDocument=json.dumps(
                {
                    "Version": "2012-10-17",
                    "Statement": [
                        {
                            "Effect": "Allow",
                            "Action": ["s3:GetObject"],
                            "Resource": f"{s3_bucket_arn}/*",
                        },
                        {
                            "Effect": "Allow",
                            "Action": ["s3:GetBucketLocation"],
                            "Resource": f"{s3_bucket_arn}",
                        },
                    ],
                }
            ),
            Tags=apptag,
        )
        iam_client.attach_role_policy(
            RoleName=tes_role_name, PolicyArn=response["Policy"]["Arn"]
        )

# Greengrassが利用するTESのRole aliasを作成
try:
    response = iot_client.describe_role_alias(roleAlias=tes_alias_name)
    print(f"Skip Role Alias create: {tes_alias_name}")
except ClientError as e:
    if e.response["Error"]["Code"] == "ResourceNotFoundException":
        print(f"Create TES Alias: {tes_alias_name}")
        iot_client.create_role_alias(
            roleAlias=tes_alias_name,
            roleArn=tes_role_arn,
            credentialDurationSeconds=3600,
            tags=apptag,
        )
        time.sleep(1)  # wait a little bit

response = iot_client.describe_role_alias(roleAlias=tes_alias_name)
tes_role_alias_arn = response["roleAliasDescription"]["roleAliasArn"]

# Greengrass coreが所属する Thing Groupを作成
try:
    response = iot_client.describe_thing_group(thingGroupName=gg_group_name)
    print(f"Skip Thing Group create: {gg_group_name}")
except ClientError as e:
    if e.response["Error"]["Code"] == "ResourceNotFoundException":
        print(f"Create Thing group: {gg_group_name}")
        iot_client.create_thing_group(
            thingGroupName=gg_group_name,
            tags=apptag,
        )

# Fleet Provisioning で利用する Greengrass Coreの IoT Policy を作成
try:
    response = iot_client.get_policy(policyName=gg_iot_policy)
    print(f"Skip IoT Policy create: {gg_iot_policy}")
except ClientError as e:
    if e.response["Error"]["Code"] == "ResourceNotFoundException":
        print(f"Create IoT Policy: {gg_iot_policy}")
        response = iot_client.create_policy(
            policyName=gg_iot_policy,
            policyDocument=json.dumps(
                {
                    "Version": "2012-10-17",
                    "Statement": [
                        {
                            "Effect": "Allow",
                            "Action": [
                                "iot:Publish",
                                "iot:Subscribe",
                                "iot:Receive",
                                "iot:Connect",
                                "iot:GetThingShadow",
                                "iot:UpdateThingShadow",
                                "iot:DeleteThingShadow",
                                "greengrass:*",
                            ],
                            "Resource": "*",
                        },
                        {
                            "Effect": "Allow",
                            "Action": "iot:AssumeRoleWithCertificate",
                            "Resource": tes_role_alias_arn,
                        },
                    ],
                }
            ),
            tags=apptag,
        )

# Fleet Provisioning が利用する Role を作成
fp_role_arn = None
try:
    response = iam_client.get_role(RoleName=fp_role_name)
    fp_role_arn = response["Role"]["Arn"]
    print(f"Skip Role create: {fp_role_name}")
except ClientError as e:
    if e.response["Error"]["Code"] == "NoSuchEntity":
        print(f"Create Fleet Provisioning Role: {fp_role_name} ")
        response = iam_client.create_role(
            Path="/",
            RoleName=fp_role_name,
            Description="Used by Rpi Mcp Fleet Provisioning",
            MaxSessionDuration=3600,
            AssumeRolePolicyDocument=json.dumps(
                {
                    "Version": "2012-10-17",
                    "Statement": [
                        {
                            "Effect": "Allow",
                            "Principal": {"Service": "iot.amazonaws.com"},
                            "Action": "sts:AssumeRole",
                        }
                    ],
                }
            ),
            Tags=apptag,
        )
        fp_role_arn = response["Role"]["Arn"]
        response = iam_client.attach_role_policy(
            RoleName=fp_role_name,
            PolicyArn="arn:aws:iam::aws:policy/service-role/AWSIoTThingsRegistration",
        )
        time.sleep(1)

# Fleet Provisioning 用のテンプレートを作成
try:
    response = iot_client.describe_provisioning_template(templateName=fp_template_name)
    print(f"Skip Provisioning Template create: {fp_template_name}")
except ClientError as e:
    if e.response["Error"]["Code"] == "ResourceNotFoundException":
        print(f"Create Provisioning Template: {fp_template_name}")
        time.sleep(1)

        response = iot_client.create_provisioning_template(
            templateName=fp_template_name,
            description="Used for Rpi Mcp",
            templateBody=json.dumps(
                {
                    "Parameters": {
                        "ThingName": {"Type": "String"},
                    },
                    "Resources": {
                        "thing": {
                            "Type": "AWS::IoT::Thing",
                            "Properties": {
                                "ThingName": {"Ref": "ThingName"},
                                "ThingGroups": [gg_group_name],
                            },
                            "OverrideSettings": {
                                "AttributePayload": "REPLACE",
                                "ThingTypeName": "REPLACE",
                                "ThingGroups": "REPLACE",
                            },
                        },
                        "certificate": {
                            "Type": "AWS::IoT::Certificate",
                            "Properties": {
                                "CertificateId": {"Ref": "AWS::IoT::Certificate::Id"},
                                "Status": "Active",
                            },
                        },
                        "policy": {
                            "Type": "AWS::IoT::Policy",
                            "Properties": {"PolicyName": gg_iot_policy},
                        },
                    },
                }
            ),
            enabled=True,
            provisioningRoleArn=fp_role_arn,
            tags=apptag,
            type="FLEET_PROVISIONING",
        )

# Fleet Provisioning 用のクライアント証明書を作成
print("Create claim certificate for Fleet Provisioning")
response = iot_client.create_keys_and_certificate(setAsActive=True)
fp_cert_arn = response["certificateArn"]
fp_cert = response["certificatePem"]
fp_private_key = response["keyPair"]["PrivateKey"]
print("Certificate id: {}".format(response["certificateId"]))

# 証明書をファイルに出力
claim_certs_path = f"{root_path}/installer/GreengrassInstaller/claimcerts"
if not os.path.exists(claim_certs_path):
    os.mkdir(claim_certs_path)
with open(f"{claim_certs_path}/claim_certificate.crt", "w") as f:
    f.write(fp_cert)
with open(f"{claim_certs_path}/claim_private.key", "w") as f:
    f.write(fp_private_key)
print(f"Certs saved in {claim_certs_path}")

# Fleet Provisioning のclaim証明書に紐づくIoT Policyを作成
try:
    response = iot_client.get_policy(policyName=fp_cert_policy)
    print(f"Skip IoT Policy create: {fp_cert_policy}")
except ClientError as e:
    if e.response["Error"]["Code"] == "ResourceNotFoundException":
        print(f"Create IoT Policy: {fp_cert_policy}")
        response = iot_client.create_policy(
            policyName=fp_cert_policy,
            policyDocument=json.dumps(
                {
                    "Version": "2012-10-17",
                    "Statement": [
                        {
                            "Effect": "Allow",
                            "Action": [
                                "iot:Connect",
                            ],
                            "Resource": "*",
                        },
                        {
                            "Effect": "Allow",
                            "Action": ["iot:Publish", "iot:Receive"],
                            "Resource": [
                                f"arn:aws:iot:{region}:{account_id}:topic/$aws/certificates/create/*",
                                f"arn:aws:iot:{region}:{account_id}:topic/$aws/provisioning-templates/{fp_template_name}/provision/*",
                            ],
                        },
                        {
                            "Effect": "Allow",
                            "Action": "iot:Subscribe",
                            "Resource": [
                                f"arn:aws:iot:{region}:{account_id}:topicfilter/$aws/certificates/create/*",
                                f"arn:aws:iot:{region}:{account_id}:topicfilter/$aws/provisioning-templates/{fp_template_name}/provision/*",
                            ],
                        },
                    ],
                }
            ),
            tags=apptag,
        )

response = iot_client.attach_policy(policyName=fp_cert_policy, target=fp_cert_arn)

response = iot_client.describe_endpoint(endpointType="iot:Data-ATS")
iot_data_endpoint = response["endpointAddress"]
response = iot_client.describe_endpoint(endpointType="iot:CredentialProvider")
credential_endpoint = response["endpointAddress"]

# 作成したリソースの情報でconfig.yamlを作成する
gg_config_file = f"{root_path}/installer/GreengrassInstaller/config.yaml.template"

config_yaml = f"""
---
services:
  aws.greengrass.Nucleus:
    version: "2.15.0"
    configuration:
      awsRegion: "{region}"
  aws.greengrass.FleetProvisioningByClaim:
    configuration:
      rootPath: "/greengrass/v2"
      awsRegion: "{region}"
      iotDataEndpoint: "{iot_data_endpoint}"
      iotCredentialEndpoint: "{credential_endpoint}"
      iotRoleAlias: "{tes_alias_name}"
      provisioningTemplate: "{fp_template_name}"
      claimCertificatePath: "/greengrass/v2/claimcerts/claim_certificate.crt"
      claimCertificatePrivateKeyPath: "/greengrass/v2/claimcerts/claim_private.key"
      rootCaPath: "/greengrass/v2/AmazonRootCA1.pem"
      templateParameters:
        ThingName: "%THING_NAME%"
"""
# ファイルに書き込み
with open(gg_config_file, "w") as f:
    f.write(config_yaml)

print(f"Component bucket: {gg_component_bucket_name}")
