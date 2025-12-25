# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0

import os
import boto3
from botocore.exceptions import ClientError


iam_client = boto3.client("iam")
iot_client = boto3.client("iot")

account_id = boto3.client("sts").get_caller_identity().get("Account")

root_path = os.getcwd()

# 各種リソースの名前
tes_role_name = "GreengrassRpiTesRole"
tes_alias_name = "GreengrassRpiTesAlias"
gg_group_name = "RpiMCP"
gg_iot_policy = "RpiMcpPolicy"
fp_role_name = "RpiMcpFleetProvisioningRole"
fp_template_name = "RpiMcpFP"
fp_cert_policy = "RpiMcpFPIoTPolicy"


try:
    response = iot_client.list_targets_for_policy(policyName=gg_iot_policy)
    for target in response["targets"]:
        cert_target = target.split("/")[1]
        iot_client.detach_policy(policyName=gg_iot_policy, target=cert_target)
        iot_client.delete_certificate(certificateId=target, forceDelete=True)
except ClientError as e:
    print(e)
    pass

try:
    iot_client.delete_policy(policyName=gg_iot_policy)
except ClientError as e:
    print(e)
    pass

try:
    iot_client.delete_provisioning_template(templateName=fp_template_name)
except ClientError as e:
    print(e)
    pass

try:
    response = iot_client.list_targets_for_policy(policyName=fp_cert_policy)
    for target in response["targets"]:
        iot_client.detach_policy(policyName=fp_cert_policy, target=target)
        cert_id = target.split("/")[1]
        iot_client.update_certificate(certificateId=cert_id, newStatus="INACTIVE")
        iot_client.delete_certificate(certificateId=cert_id, forceDelete=True)
except ClientError as e:
    print(e)
    pass

try:
    iot_client.delete_policy(policyName=fp_cert_policy)
except ClientError as e:
    print(e)
    pass

try:
    iam_client.delete_role(RoleName=fp_role_name)
except ClientError as e:
    print(e)
    pass

try:
    iot_client.delete_thing_group(thingGroupName=gg_group_name)
except ClientError as e:
    print(e)
    pass

try:
    iot_client.delete_role_alias(roleAlias=tes_alias_name)
except ClientError as e:
    print(e)
    pass

try:
    response = iam_client.list_attached_role_policies(RoleName=tes_role_name)
    for policy in response["AttachedPolicies"]:
        response = iam_client.detach_role_policy(
            RoleName=tes_role_name, PolicyArn=policy["PolicyArn"]
        )
        iam_client.delete_policy(
            PolicyArn=policy["PolicyArn"],
        )
except ClientError as e:
    print(e)
    pass

try:
    iam_client.delete_role(RoleName=tes_role_name)
except ClientError as e:
    print(e)
    pass
