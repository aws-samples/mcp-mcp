#!/usr/bin/env node
import * as cdk from 'aws-cdk-lib';
import { MCPMCPStack } from '../lib/mcpmcp-stack';

const app = new cdk.App();
new MCPMCPStack(app, 'MCPMCP', {});
