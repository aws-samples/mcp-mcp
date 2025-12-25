#!/bin/bash

# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0

set -e

INSTALLER_ROOT=installer

if [ -d "${INSTALLER_ROOT}" ]; then
    rm -rf "${INSTALLER_ROOT}"
fi
mkdir -p ${INSTALLER_ROOT}/GreengrassInstaller

echo "create cloud resources.."

python3 scripts/cloud_resource.py

echo "download greengrass installer.."

curl -s https://d2s8p88vqu9w66.cloudfront.net/releases/greengrass-nucleus-latest.zip > greengrass-nucleus-latest.zip

unzip greengrass-nucleus-latest.zip -d ${INSTALLER_ROOT}/GreengrassInstaller && rm greengrass-nucleus-latest.zip

echo "download Fleet Provisioning plugin.."

curl -s https://d2s8p88vqu9w66.cloudfront.net/releases/aws-greengrass-FleetProvisioningByClaim/fleetprovisioningbyclaim-latest.jar > ${INSTALLER_ROOT}/GreengrassInstaller/aws.greengrass.FleetProvisioningByClaim.jar

echo "download IoT Core CA cert.."

curl -s https://www.amazontrust.com/repository/AmazonRootCA1.pem > ${INSTALLER_ROOT}/AmazonRootCA1.pem

cp scripts/device-setup.sh ${INSTALLER_ROOT}/

cp -R scripts/setup-service ${INSTALLER_ROOT}/

zip greengrass-assets.zip -r installer

echo "Installer assets created"
