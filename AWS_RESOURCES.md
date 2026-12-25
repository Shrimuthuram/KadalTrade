# AWS Resources Inventory — KadalTrade

**AWS Account ID:** `313100315956`  
**Primary Deployment Region:** `us-east-1`  
**CloudFormation Stack:** `kadaltrade-infra` (`CREATE_COMPLETE`)

## Deployed Resources

| Resource | Name / ID | ARN / URL | Purpose | Status |
| :--- | :--- | :--- | :--- | :--- |
| **CloudFormation Stack** | `kadaltrade-infra` | `us-east-1` | Provisions DynamoDB, Private Challans S3 Bucket, SNS Topic | Deployed |
| **DynamoDB Table** | `KadalTradeData` | `arn:aws:dynamodb:us-east-1:313100315956:table/KadalTradeData` | Single-table store (`PK`, `SK`, `GSI1`, `GSI2`) with Resource Policy for `lambda-run-role` | Deployed & Seeded |
| **AWS Lambda Function** | `kadaltrade-api` | `arn:aws:lambda:us-east-1:313100315956:function:kadaltrade-api` | Python 3.11 REST API & EventBridge reconciliation handler | Deployed |
| **Lambda Function URL** | `kadaltrade-api` HTTPS Endpoint | `https://54u5ytgtk4rj4anzvskcgkbehe0ovycn.lambda-url.us-east-1.on.aws` | Public HTTPS + CORS REST API endpoint | Active & Verified |
| **Private S3 Bucket** | `kadaltrade-challans-313100315956-us-east-1` | `arn:aws:s3:::kadaltrade-challans-313100315956-us-east-1` | Block All Public Access + SSE-S3; stores PDF Delivery Challans & CSV ledgers served via 15-min Presigned URLs | Active & Verified |
| **Frontend S3 Bucket** | `kadaltrade-frontend-313100315956-us-east-1` | `http://kadaltrade-frontend-313100315956-us-east-1.s3-website-us-east-1.amazonaws.com` | Hosts built React + Vite SPA static assets | Active & Verified |
| **CloudFront CDN** | Distribution for Frontend S3 | `https://d1a2xccgfotmcg.cloudfront.net` | HTTPS CDN layer over frontend S3 website origin | Created |
| **EventBridge Rule** | `kadaltrade-eod-reconciliation` | `arn:aws:events:us-east-1:313100315956:rule/kadaltrade-eod-reconciliation` | Daily 14:00 IST (`cron(30 8 * * ? *)`) end-of-day catch reconciliation trigger | Enabled |
| **SNS Topic** | `kadaltrade-alerts` | `arn:aws:sns:us-east-1:313100315956:kadaltrade-alerts` | Price-drop and sold-out wholesale alert notifications | Active |
| **IAM Execution Role** | `lambda-run-role` (Pre-existing) | `arn:aws:iam::313100315956:role/lambda-run-role` | Lambda execution role scoped via DynamoDB Resource Policy & S3 Bucket Policy | Active |

## Cloud Lab IAM Boundary Notes & Fallbacks

During pre-flight discovery on the `voclabs` role, the following Cloud Lab SCP/IAM restrictions were detected and cleanly handled using documented fallbacks:

1. **`ap-south-1` Region Blocked by SCP:** `AccessDeniedException` on `ap-south-1`. **Fallback:** Deployed all resources in the active lab region **`us-east-1`**.
2. **`iam:CreateRole` / `iam:PutRolePolicy` (`implicitDeny`):** Lab policy restricts creating custom IAM roles. **Fallback:** Passed pre-existing `lambda-run-role` and attached a least-privilege **DynamoDB Resource-Based Policy** on `KadalTradeData` (`GetItem`, `PutItem`, `UpdateItem`, `DeleteItem`, `Query`) and an **S3 Bucket Policy** on `kadaltrade-challans-313100315956-us-east-1`.
3. **`apigateway:POST` / `apigateway:CreateApi` (`implicitDeny`):** Creating API Gateway REST/HTTP APIs is restricted in the lab. **Fallback:** Exposed `kadaltrade-api` over an **AWS Lambda Function URL** with CORS enabled; full API Gateway definition is preserved in `template.yaml` for standard AWS accounts.
4. **`cognito-idp:CreateUserPool` (`implicitDeny`):** Creating Cognito User Pools is restricted in the lab. **Fallback:** Implemented server-side **PBKDF2-HMAC-SHA256 + HS256 signed JWT** authentication in Lambda extracting `sub` and `role` (`MERCHANT_ADMIN` / `B2B_BUYER`) strictly from verified token signatures; full Cognito UserPool definition is preserved in `template.yaml`.
5. **`bedrock:InvokeModel` (`implicitDeny`):** Bedrock model invocation is restricted. **Fallback:** Implemented deterministic Python analytics in `assistant.py` querying live DynamoDB data for **"Kadal Market Assistant"**.
