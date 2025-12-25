#!/bin/bash

# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0

set -e

echo "Install required library"

apt-get update
apt install -y default-jdk

THING_NAME=$(uname -n)
echo "Use ${THING_NAME} for Greengrass core name"

echo "Create Greengrass resources.."

mkdir -p /greengrass/v2
cp AmazonRootCA1.pem /greengrass/v2/
cp -R GreengrassInstaller/claimcerts /greengrass/v2/

sed -e "s/%THING_NAME%/${THING_NAME}/g" "GreengrassInstaller/config.yaml.template" > "/greengrass/v2/default-config.yaml"

echo "Setup service for install"

mkdir -p /opt/greengrass-setup

echo "Created by imagebuild" > /opt/greengrass-setup/provisioned

echo "Copy Greengrass installer"
cp -R GreengrassInstaller /opt/greengrass-setup/

echo "Copy setup service assets"
cp -R setup-service /opt/greengrass-setup/

echo "register Greengrass provision service"

cp /opt/greengrass-setup/setup-service/ggsetup.service /usr/lib/systemd/system/

systemctl enable ggsetup.service
