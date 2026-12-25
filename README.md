# KadalTrade

KadalTrade is a React/Vite B2B seafood trading portal backed by a Python API. The AWS deployment uses Lambda, DynamoDB, S3, SNS, and EventBridge. Local development uses the same API handlers with seeded, in-memory storage and does not require AWS credentials or a separate database.

## Quick start (Windows 11 / PowerShell)

From the project root, run setup once:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
```

Then start both local services:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start-project.ps1
```

Open <http://127.0.0.1:5173/>. Setup and manual two-terminal instructions are in [SETUP.md](./SETUP.md); common failures are covered in [TROUBLESHOOTING.md](./TROUBLESHOOTING.md).

## Architecture

- `frontend/`: React 18 single-page app built with Vite 6.
- `backend/src/`: Python API handlers, auth/RBAC, pricing, PDF generation, and DynamoDB data access.
- `backend/local_server.py`: local HTTP adapter that seeds demo data into a thread-safe in-memory store.
- `template.yaml` and `template-lab.yaml`: AWS CloudFormation/SAM infrastructure templates.
- `scripts/`: AWS deployment and live verification utilities.

The local store is intentionally memory-only: stopping the API resets it and startup seeds fresh demo records. AWS mode uses DynamoDB and requires AWS credentials and deployed resources. No Java, Maven/Gradle, MySQL, or local database server is required.

## Runtime targets

- Windows 11 and PowerShell 5.1 or later.
- Python 3.11-3.14 for local setup (AWS Lambda target: Python 3.11).
- Node.js 20.x or 22+ and npm 10 or later; the committed frontend lockfile is installed with `npm ci`.

## Tests and builds

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests -v
Push-Location .\frontend
npm.cmd run build
Pop-Location
```

## AWS deployment

AWS deployment is optional and separate from local development. Read [SETUP.md](./SETUP.md#aws-mode) before deploying; the scripts create/update AWS resources and require correctly scoped credentials. Never commit AWS credentials or private secrets.
--------------
    is a seafood wholesale trading portal built with React 18, JavaScript/JSX, CSS, and Vite 6 for the frontend, and a Python REST-style API for the backend. The interface uses Recharts for analytics charts and Lucide React for icons. The backend handles authentication and roles, catch listings, orders, pricing, reports, and stock updates. In local development, it uses an in-memory data store, so no database server or AWS account is required; in AWS mode, it uses Amazon DynamoDB through boto3. The project’s AWS deployment options also include Lambda, S3 for PDF challans and CSV reports, SNS for alerts, and EventBridge for scheduled reconciliation. Its main features include merchant and buyer accounts, a live catch board, stock management, crate and ice charges, 5% GST calculations, order placement and status tracking, notifications, dashboards, market analytics, report exports, and digital delivery challans. Conditional stock updates are designed to prevent two buyers from ordering more catch than is available. The Market Assistant uses deterministic Python logic rather than an external AI model, and pytest is used to test backend behavior