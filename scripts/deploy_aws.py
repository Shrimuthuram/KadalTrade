"""Deploy KadalTrade serverless backend to AWS (Cloud Lab compatible)."""

from __future__ import annotations

import io
import json
import os
import secrets
import sys
import time
import zipfile
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

ROOT = Path(__file__).resolve().parents[1]
BACKEND_SRC = ROOT / "backend" / "src"
TEMPLATE_LAB = ROOT / "template-lab.yaml"
REGION = os.environ.get("AWS_REGION", "us-east-1")
STACK_NAME = "kadaltrade-infra"
LAMBDA_NAME = "kadaltrade-api"
EVENT_RULE_NAME = "kadaltrade-eod-reconciliation"


def zip_backend() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for file_path in sorted(BACKEND_SRC.glob("*.py")):
            zf.write(file_path, arcname=file_path.name)
    return buf.getvalue()


def deploy_cloudformation_infra(cfn, template_body: str) -> dict:
    try:
        cfn.describe_stacks(StackName=STACK_NAME)
        exists = True
    except ClientError:
        exists = False

    if not exists:
        print(f"Creating CloudFormation stack '{STACK_NAME}'...")
        cfn.create_stack(StackName=STACK_NAME, TemplateBody=template_body)
        waiter = cfn.get_waiter("stack_create_complete")
        waiter.wait(StackName=STACK_NAME)
    else:
        print(f"Updating CloudFormation stack '{STACK_NAME}'...")
        try:
            cfn.update_stack(StackName=STACK_NAME, TemplateBody=template_body)
            waiter = cfn.get_waiter("stack_update_complete")
            waiter.wait(StackName=STACK_NAME)
        except ClientError as exc:
            if "No updates are to be performed" in str(exc):
                print("CloudFormation stack already up to date.")
            else:
                raise

    stack = cfn.describe_stacks(StackName=STACK_NAME)["Stacks"][0]
    return {o["OutputKey"]: o["OutputValue"] for o in stack.get("Outputs", [])}


def attach_resource_policies(account_id: str, table_arn: str, challan_bucket: str) -> None:
    role_arn = f"arn:aws:iam::{account_id}:role/lambda-run-role"

    # 1. DynamoDB Resource Policy granting least-privilege table & GSI access to lambda-run-role
    ddb = boto3.client("dynamodb", region_name=REGION)
    ddb_policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "AllowKadalTradeLambdaCRUD",
                "Effect": "Allow",
                "Principal": {"AWS": role_arn},
                "Action": [
                    "dynamodb:GetItem",
                    "dynamodb:PutItem",
                    "dynamodb:UpdateItem",
                    "dynamodb:DeleteItem",
                    "dynamodb:Query",
                ],
                "Resource": [table_arn, f"{table_arn}/index/*"],
            }
        ],
    }
    ddb.put_resource_policy(ResourceArn=table_arn, Policy=json.dumps(ddb_policy))
    print("Attached DynamoDB Resource Policy for lambda-run-role.")

    # 2. Private S3 Challan Bucket Policy
    s3 = boto3.client("s3", region_name=REGION)
    s3_policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "AllowKadalTradeLambdaObjects",
                "Effect": "Allow",
                "Principal": {"AWS": role_arn},
                "Action": ["s3:GetObject", "s3:PutObject"],
                "Resource": f"arn:aws:s3:::{challan_bucket}/*",
            }
        ],
    }
    s3.put_bucket_policy(Bucket=challan_bucket, Policy=json.dumps(s3_policy))
    print("Attached S3 Bucket Policy on challan bucket.")


def deploy_lambda(account_id: str, table_name: str, challan_bucket: str, sns_arn: str) -> dict:
    lam = boto3.client("lambda", region_name=REGION)
    role_arn = f"arn:aws:iam::{account_id}:role/lambda-run-role"
    code_zip = zip_backend()

    # Keep existing JWT_SECRET on updates so active sessions remain valid
    jwt_secret = secrets.token_urlsafe(32)
    exists = False
    try:
        cfg = lam.get_function_configuration(FunctionName=LAMBDA_NAME)
        exists = True
        existing_secret = (cfg.get("Environment") or {}).get("Variables", {}).get("JWT_SECRET")
        if existing_secret:
            jwt_secret = existing_secret
    except ClientError:
        exists = False

    env_vars = {
        "TABLE_NAME": table_name,
        "CHALLAN_BUCKET": challan_bucket,
        "SNS_TOPIC_ARN": sns_arn,
        "DB_BACKEND": "dynamodb",
        "AUTH_MODE": "jwt",
        "JWT_SECRET": jwt_secret,
    }

    if not exists:
        print(f"Creating Lambda function '{LAMBDA_NAME}'...")
        fn = lam.create_function(
            FunctionName=LAMBDA_NAME,
            Runtime="python3.11",
            Role=role_arn,
            Handler="lambda_function.lambda_handler",
            Code={"ZipFile": code_zip},
            Description="KadalTrade Serverless Fish Auction & B2B Order Portal API",
            Timeout=20,
            MemorySize=256,
            Environment={"Variables": env_vars},
        )
    else:
        print(f"Updating Lambda function '{LAMBDA_NAME}'...")
        lam.update_function_code(FunctionName=LAMBDA_NAME, ZipFile=code_zip)
        waiter = lam.get_waiter("function_updated_v2")
        waiter.wait(FunctionName=LAMBDA_NAME)
        fn = lam.update_function_configuration(
            FunctionName=LAMBDA_NAME,
            Runtime="python3.11",
            Role=role_arn,
            Handler="lambda_function.lambda_handler",
            Timeout=20,
            MemorySize=256,
            Environment={"Variables": env_vars},
        )

    waiter = lam.get_waiter("function_active_v2")
    waiter.wait(FunctionName=LAMBDA_NAME)

    # Configure Function URL CORS as well as API response headers so browser preflights pass.
    function_url_cors = {
        "AllowOrigins": ["*"],
        "AllowMethods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        "AllowHeaders": ["Content-Type", "Authorization"],
    }
    try:
        lam.get_function_url_config(FunctionName=LAMBDA_NAME)
        url_cfg = lam.update_function_url_config(
            FunctionName=LAMBDA_NAME, AuthType="NONE", Cors=function_url_cors
        )
    except ClientError:
        url_cfg = lam.create_function_url_config(
            FunctionName=LAMBDA_NAME, AuthType="NONE", Cors=function_url_cors
        )

    for sid, action, extra in [
        ("PublicFunctionUrlInvoke", "lambda:InvokeFunctionUrl", {"FunctionUrlAuthType": "NONE"}),
        ("PublicFunctionInvoke", "lambda:InvokeFunction", {}),
    ]:
        try:
            lam.add_permission(
                FunctionName=LAMBDA_NAME,
                StatementId=sid,
                Action=action,
                Principal="*",
                **extra,
            )
        except ClientError as exc:
            if "ResourceConflictException" not in str(exc):
                raise

    return {
        "function_name": LAMBDA_NAME,
        "function_arn": fn["FunctionArn"],
        "function_url": url_cfg["FunctionUrl"].rstrip("/"),
    }


def deploy_eventbridge(account_id: str, lambda_arn: str) -> str:
    events = boto3.client("events", region_name=REGION)
    lam = boto3.client("lambda", region_name=REGION)

    rule = events.put_rule(
        Name=EVENT_RULE_NAME,
        ScheduleExpression="cron(30 8 * * ? *)",
        State="ENABLED",
        Description="KadalTrade 14:00 IST end-of-day catch reconciliation",
    )
    rule_arn = rule["RuleArn"]
    events.put_targets(
        Rule=EVENT_RULE_NAME,
        Targets=[{"Id": "KadalReconcileLambda", "Arn": lambda_arn}],
    )
    try:
        lam.add_permission(
            FunctionName=LAMBDA_NAME,
            StatementId="EventBridgeReconcileInvoke",
            Action="lambda:InvokeFunction",
            Principal="events.amazonaws.com",
            SourceArn=rule_arn,
        )
    except ClientError as exc:
        if "ResourceConflictException" not in str(exc):
            raise
    print(f"Configured EventBridge rule '{EVENT_RULE_NAME}'.")
    return rule_arn


def seed_live_dynamodb(table_name: str) -> dict:
    sys.path.insert(0, str(BACKEND_SRC))
    os.environ["DB_BACKEND"] = "dynamodb"
    os.environ["TABLE_NAME"] = table_name
    os.environ["AWS_REGION"] = REGION
    from db import DynamoKadalStore
    from seed import seed_initial_data

    store = DynamoKadalStore(table_name=table_name, region_name=REGION)
    return seed_initial_data(store)


def main() -> None:
    sts = boto3.client("sts", region_name=REGION)
    account_id = sts.get_caller_identity()["Account"]
    print(f"Deploying KadalTrade to Account {account_id} in {REGION}...")

    cfn = boto3.client("cloudformation", region_name=REGION)
    outputs = deploy_cloudformation_infra(cfn, TEMPLATE_LAB.read_text(encoding="utf-8"))

    attach_resource_policies(account_id, outputs["DynamoTableArn"], outputs["ChallansBucketName"])
    lam_info = deploy_lambda(
        account_id,
        outputs["DynamoTableName"],
        outputs["ChallansBucketName"],
        outputs["AlertsTopicArn"],
    )
    rule_arn = deploy_eventbridge(account_id, lam_info["function_arn"])

    # Wait briefly for DynamoDB Resource Policy propagation, then seed
    time.sleep(2)
    seed_res = seed_live_dynamodb(outputs["DynamoTableName"])

    # Keep local development settings intact; Vite reads this file in production builds.
    frontend_env = ROOT / "frontend" / ".env.production.local"
    frontend_env.parent.mkdir(parents=True, exist_ok=True)
    frontend_env.write_text(
        f"VITE_API_BASE_URL={lam_info['function_url']}\n"
        f"VITE_AUTH_MODE=jwt\n"
        f"VITE_AWS_REGION={REGION}\n",
        encoding="utf-8",
    )

    summary = {
        "account_id": account_id,
        "region": REGION,
        "stack_name": STACK_NAME,
        **outputs,
        **lam_info,
        "eventbridge_rule_arn": rule_arn,
        "seed": seed_res,
    }
    print("DEPLOYMENT_SUMMARY_JSON=" + json.dumps(summary))


if __name__ == "__main__":
    main()
