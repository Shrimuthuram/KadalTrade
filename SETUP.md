# KadalTrade setup and daily workflow

## What this project needs

| Component | Requirement | Use |
|---|---|---|
| Python | 3.11-3.14; Python 3.11 matches the Lambda runtime | Local API, AWS scripts, and tests |
| Node.js | 20.x or 22+ | Vite development server and frontend build |
| npm | 10 or later | Install the exact frontend dependency tree from `frontend/package-lock.json` |
| Database | None for local mode | Local API uses an in-memory DynamoDB-compatible store |
| AWS | Optional | Live mode uses deployed DynamoDB, S3, Lambda, and other resources |

Java/JDK, Spring Boot, Maven/Gradle, MySQL, and Docker are not required by this repository.

Use an x64 Python 3.11-3.14 installation available to the Windows Python launcher (`py`). Use a supported Node.js LTS release; the locked Vite 6.4.6 release supports Node 20.x and 22+. The dependency pins were verified in this workspace with Python 3.14.2, Node 26.15.0, and npm 11.21.3; other supported versions are setup targets, not a claim that every version was exercised here.

## First-time setup

Open PowerShell in VS Code or Windows Terminal. The execution-policy option below applies only to the launched PowerShell process; it does not change your machine's policy.

```powershell
Get-Location
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
```

In VS Code, create the terminal while the project folder is open; `Get-Location` should show the folder containing `README.md`.

The setup script:

1. Selects Python 3.11-3.14 and creates `.venv` if it is missing.
2. Installs the pinned Python dependencies from `backend/requirements.txt`.
3. Runs `npm ci` in `frontend/` using the committed lockfile.
4. Copies `.env.example` to `frontend/.env` only if that local file does not exist. Existing configuration is not overwritten.

Run setup again after cloning the project or if dependencies need restoring. It does not erase the local environment or any application data.

## Start the entire local app

From the project root:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start-project.ps1
```

The script checks runtimes, dependencies, local API configuration, and port availability; starts the API; checks `/health` and seeded `/catches`; then starts Vite. It opens separate backend and frontend process windows and keeps the launch terminal open as a supervisor. Visit <http://127.0.0.1:5173/>.

To stop only the processes started by the script:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\stop-project.ps1
```

The stop script validates saved process IDs and command lines before stopping anything. It does not delete application data. Pressing **Ctrl+C** in the launch terminal also stops the services.

## Manual start (two terminals)

Use this if you prefer to see and control each service directly.

**Terminal 1 — backend, from the project root:**

```powershell
.\.venv\Scripts\python.exe backend\local_server.py
```

Expected API URL: <http://127.0.0.1:8000/>. A successful health check is <http://127.0.0.1:8000/health>.

**Terminal 2 — frontend:**

```powershell
Set-Location "D:\path\to\AWS_ cloud project\frontend"
npm.cmd run dev
```

Open <http://127.0.0.1:5173/>. `npm.cmd` avoids the PowerShell `npm.ps1` execution-policy error.

## Configure local mode

`frontend/.env` is local-only and ignored by Git. Its local API value must be:

```dotenv
VITE_API_BASE_URL=http://127.0.0.1:8000
VITE_AUTH_MODE=local
VITE_AWS_REGION=us-east-1
```

Vite reads these variables when it starts; restart Vite after changing them. Do not put credentials, JWT secrets, or other private values in `VITE_` variables because frontend values are included in browser code.

The local server sets `DB_BACKEND=memory` and `AUTH_MODE=local` itself. It seeds the demo merchant, buyer, catch lots, and sample order. The in-memory data resets when the backend stops; there is no local database service to start or migrate.

## Tests and production build

Run backend tests from the project root:

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests -v
```

Build the frontend:

```powershell
Push-Location .\frontend
npm.cmd run build
Pop-Location
```

Check the running local API:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/catches
```

## Restart after a long break

1. Open the project folder in VS Code.
2. Confirm Python 3.11-3.14 and Node.js 20.x or 22+ are installed.
3. In the project root, run setup to restore dependencies:
   `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1`
4. Start the app:
   `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start-project.ps1`
5. If Vite or Python packages no longer install, check [TROUBLESHOOTING.md](./TROUBLESHOOTING.md) and share the first complete error message rather than deleting the environment.

The Python dependency versions and the npm dependency tree are pinned. Keep both `backend/requirements.txt` and `frontend/package-lock.json` when copying or backing up the project.

## AWS mode

AWS mode is optional and is not needed to run locally. It uses DynamoDB, Lambda, S3, SNS, EventBridge, and AWS credentials resolved by boto3. There is no MySQL or local database migration.

1. Install the AWS CLI only if you want to configure credentials with `aws configure`; the deployment scripts themselves use boto3.
2. Configure a named AWS profile with the least privileges needed for your deployment. Do not paste credentials into source or `.env` files.
3. Set the profile and region in the current PowerShell session, for example:

   ```powershell
   $env:AWS_PROFILE = "your-profile"
   $env:AWS_REGION = "us-east-1"
   ```

4. Review the infrastructure templates and deployment script before running:

   ```powershell
   .\.venv\Scripts\python.exe scripts\deploy_aws.py
   ```

   This creates or updates AWS resources and seeds DynamoDB. The deployment writes the public API URL to `frontend/.env.production.local` for production builds and preserves `frontend/.env` for local development.
5. Build and deploy the frontend only when intended:

   ```powershell
   Push-Location .\frontend
   npm.cmd run build
   Pop-Location
   .\.venv\Scripts\python.exe scripts\deploy_frontend.py
   ```

Live AWS verification (`scripts/verify_live_aws.py`) sends requests and creates test records, so use it only against a deployment where those test writes are acceptable. AWS deployment and live verification were not run as part of local setup validation.
