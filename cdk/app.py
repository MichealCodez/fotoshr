#!/usr/bin/env python3
"""
AWS CDK app for FotoShr deployment
"""

import os
import aws_cdk as cdk
from fotoshr_stack import FotoShrStack

app = cdk.App()

# Get environment from context or default to dev
environment = app.node.try_get_context("environment") or "dev"

# Set up environment-specific configuration
env_config = {
    "dev": {
        "account": os.environ.get("CDK_DEFAULT_ACCOUNT"),
        "region": "us-east-1"
    },
    "prod": {
        "account": os.environ.get("CDK_DEFAULT_ACCOUNT"),
        "region": "us-east-1"
    }
}

# Create the stack
FotoShrStack(
    app, 
    f"FotoShr-{environment}",
    env=cdk.Environment(
        account=env_config[environment]["account"],
        region=env_config[environment]["region"]
    ),
    environment=environment
)

app.synth()