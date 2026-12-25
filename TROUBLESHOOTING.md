# KadalTrade troubleshooting

## `npm.ps1 cannot be loaded` or scripts are disabled

Use `npm.cmd`, not `npm`, from PowerShell:

```powershell
Set-Location .\frontend
npm.cmd ci
npm.cmd run dev
```

For project PowerShell scripts, use `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1` (or the relevant script). This is a one-process setting and does not permanently change Windows execution policy.

## `py -3.11` is unavailable or `.venv\Scripts\python.exe` is missing

The project setup script accepts Python 3.11-3.14 and creates `.venv`:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
```

Check installed versions with `py --list`. Install a supported Python version and enable the Python launcher if none is listed. Do not run `.venv\Scripts\python.exe` until setup has completed successfully.

## `No module named boto3` or `No module named pytest`

From the project root, restore pinned packages:

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

If `.venv` is missing, run `setup.ps1` first.

## Unsupported Node.js or npm version

Use Node.js 20.x or 22+ and npm 10+. Check with `node --version` and `npm.cmd --version`, then reopen PowerShell after installing Node.js.

## `Unable to reach KadalTrade API` / `Failed to fetch`

1. Confirm the backend terminal is still running and visit <http://127.0.0.1:8000/health>.
2. Confirm `frontend/.env` points to `http://127.0.0.1:8000`.
3. Restart Vite after editing `.env`.
4. If the browser still requests an old AWS URL, clear the app's saved API override in that browser's developer console:

   ```javascript
   localStorage.removeItem('kadaltrade_api_override');
   location.reload();
   ```

The development frontend uses local API defaults. AWS deployments now write their URL to `frontend/.env.production.local`, not the local `.env`.

## Port 8000 or 5173 is already in use

Stop the existing project using `stop-project.ps1`, or press Ctrl+C in the startup supervisor terminal. Do not kill unrelated processes. The startup script refuses to take over an occupied port.

## The API returns no lots

Use the local server (`backend/local_server.py`) rather than running the Lambda handler directly. On startup it seeds the in-memory store. Check that the API responds to:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/catches
```

The data is in memory and resets when the backend stops. Registering users and placing orders locally does not persist across backend restarts.

## Local frontend points to AWS or shows CORS errors

Do not use the live AWS Function URL in local `.env`. Set `VITE_API_BASE_URL=http://127.0.0.1:8000`, restart Vite, and clear the saved API override above if necessary. The AWS deploy script configures Lambda Function URL CORS and keeps its production endpoint in a separate ignored file.

## AWS DynamoDB / credentials errors

Local mode does not contact AWS. For AWS mode, confirm the selected AWS profile, region, account permissions, and deployed table/bucket names. Never add keys to the frontend or commit credential files. The live deployment scripts can create or update billable resources; review AWS costs and permissions before running them.

## Vite reports a large JavaScript chunk

The current production build succeeds but Vite reports a bundle-size advisory (the main JavaScript chunk exceeds 500 kB). It is not a startup failure. Consider route-level code splitting separately if bundle performance becomes a concern.
