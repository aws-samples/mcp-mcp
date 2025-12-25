#!/bin/bash

# Copyright Amazon.com, Inc. or its affiliates. All Rights Reserved.
# SPDX-License-Identifier: MIT-0

set -e

# プロビジョニング済みチェック
FLAG_FILE="/opt/greengrass-setup/provisioned"

if [ -f "$FLAG_FILE" ]; then
    echo "Already executed setup script"
    exit 0
fi

echo "Running Greengrass setup..."

cd /opt/greengrass-setup

java -Droot="/greengrass/v2" -Dlog.store=FILE -jar ./GreengrassInstaller/lib/Greengrass.jar --trusted-plugin ./GreengrassInstaller/aws.greengrass.FleetProvisioningByClaim.jar --init-config /greengrass/v2/default-config.yaml --component-default-user ggc_user:ggc_group --setup-system-service true

echo "Fleet Provisioning finished"

sleep 5
systemctl stop greengrass

echo "Restart greengrass"

sleep 5
systemctl start greengrass

echo "Created by setup service" > $FLAG_FILE
systemctl disable ggsetup.service

echo "Setup finished..."
