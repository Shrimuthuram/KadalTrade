"""Deploy KadalTrade built React frontend to Amazon S3 static website (+ optional CloudFront)."""

from __future__ import annotations

import json
import mimetypes
import os
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

ROOT = Path(__file__).resolve().parents[1]
DIST_DIR = ROOT / "frontend" / "dist"
REGION = os.environ.get("AWS_REGION", "us-east-1")


def content_type_for(path: Path) -> str:
    if path.suffix == ".js":
        return "application/javascript; charset=utf-8"
    if path.suffix == ".css":
        return "text/css; charset=utf-8"
    if path.suffix == ".html":
        return "text/html; charset=utf-8"
    guess, _ = mimetypes.guess_type(str(path))
    return guess or "application/octet-stream"


def main() -> None:
    if not DIST_DIR.exists():
        raise SystemExit(f"Build directory not found: {DIST_DIR}. Run npm run build first.")

    sts = boto3.client("sts", region_name=REGION)
    account_id = sts.get_caller_identity()["Account"]
    bucket = f"kadaltrade-frontend-{account_id}-{REGION}"
    s3 = boto3.client("s3", region_name=REGION)

    try:
        s3.head_bucket(Bucket=bucket)
        print(f"Frontend bucket '{bucket}' already exists.")
    except ClientError:
        print(f"Creating frontend S3 bucket '{bucket}'...")
        if REGION == "us-east-1":
            s3.create_bucket(Bucket=bucket)
        else:
            s3.create_bucket(Bucket=bucket, CreateBucketConfiguration={"LocationConstraint": REGION})

    s3.put_public_access_block(
        Bucket=bucket,
        PublicAccessBlockConfiguration={
            "BlockPublicAcls": False,
            "IgnorePublicAcls": False,
            "BlockPublicPolicy": False,
            "RestrictPublicBuckets": False,
        },
    )
    s3.put_bucket_website(
        Bucket=bucket,
        WebsiteConfiguration={
            "IndexDocument": {"Suffix": "index.html"},
            "ErrorDocument": {"Key": "index.html"},
        },
    )
    policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Sid": "PublicReadFrontend",
                "Effect": "Allow",
                "Principal": "*",
                "Action": "s3:GetObject",
                "Resource": f"arn:aws:s3:::{bucket}/*",
            }
        ],
    }
    s3.put_bucket_policy(Bucket=bucket, Policy=json.dumps(policy))

    uploaded = 0
    for file_path in DIST_DIR.rglob("*"):
        if file_path.is_file():
            key = file_path.relative_to(DIST_DIR).as_posix()
            s3.put_object(
                Bucket=bucket,
                Key=key,
                Body=file_path.read_bytes(),
                ContentType=content_type_for(file_path),
            )
            uploaded += 1

    website_url = f"http://{bucket}.s3-website-{REGION}.amazonaws.com"
    print(f"Uploaded {uploaded} frontend assets to {website_url}")

    # Attempt CloudFront distribution (optional CDN layer)
    cf_domain = None
    try:
        cf = boto3.client("cloudfront", region_name="us-east-1")
        existing = cf.list_distributions().get("DistributionList", {}).get("Items", [])
        origin_domain = f"{bucket}.s3-website-{REGION}.amazonaws.com"
        for dist in existing:
            origins = dist.get("Origins", {}).get("Items", [])
            if any(o.get("DomainName") == origin_domain for o in origins):
                cf_domain = f"https://{dist['DomainName']}"
                break
        if not cf_domain:
            resp = cf.create_distribution(
                DistributionConfig={
                    "CallerReference": f"kadaltrade-{account_id}",
                    "Comment": "KadalTrade Frontend CDN",
                    "Enabled": True,
                    "DefaultRootObject": "index.html",
                    "Origins": {
                        "Quantity": 1,
                        "Items": [
                            {
                                "Id": "S3WebsiteOrigin",
                                "DomainName": origin_domain,
                                "CustomOriginConfig": {
                                    "HTTPPort": 80,
                                    "HTTPSPort": 443,
                                    "OriginProtocolPolicy": "http-only",
                                },
                            }
                        ],
                    },
                    "DefaultCacheBehavior": {
                        "TargetOriginId": "S3WebsiteOrigin",
                        "ViewerProtocolPolicy": "redirect-to-https",
                        "AllowedMethods": {
                            "Quantity": 2,
                            "Items": ["GET", "HEAD"],
                            "CachedMethods": {"Quantity": 2, "Items": ["GET", "HEAD"]},
                        },
                        "ForwardedValues": {"QueryString": False, "Cookies": {"Forward": "none"}},
                        "MinTTL": 0,
                        "DefaultTTL": 300,
                        "MaxTTL": 3600,
                    },
                }
            )
            cf_domain = f"https://{resp['Distribution']['DomainName']}"
    except Exception as exc:
        print(f"CloudFront skipped ({type(exc).__name__}): {exc}")

    print("FRONTEND_DEPLOY_JSON=" + json.dumps({
        "frontend_bucket": bucket,
        "s3_website_url": website_url,
        "cloudfront_url": cf_domain,
        "uploaded_files": uploaded,
    }))


if __name__ == "__main__":
    main()
