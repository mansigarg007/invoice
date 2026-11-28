# Deploy VeriFlow AP to Render

This project deploys as two Render services: a Python API web service and a React static site. The API stores its SQLite database, uploads, rendered page images, and policy file in `VERIFLOW_DATA_DIR`.

## Before deploying

1. Create a GitHub repository and push this project to it. Render deploys from a connected Git repository; this workspace currently has no Git remote.
2. Keep `backend/data/`, `backend/sample_invoices/`, `frontend/node_modules/`, and `frontend/dist/` out of Git (the included `.gitignore` does this). Do not put API keys or secrets in source code.
3. In Render, connect the repository through **New > Web Service** and **New > Static Site**.

## 1. Deploy the backend API

Create a **Web Service** for the repository with:

| Setting | Value |
|---|---|
| Root Directory | Leave blank (repository root) |
| Runtime | Python |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `uvicorn backend.main:app --host 0.0.0.0 --port $PORT` |
| Health Check Path | `/api/health` |

Set these environment variables in the service's **Environment** settings:

| Key | Value |
|---|---|
| `VERIFLOW_DATA_DIR` | `/var/data` |
| `FRONTEND_ORIGINS` | Set this after creating the frontend, to its full HTTPS origin, e.g. `https://veriflow-ap-ui.onrender.com` |

### Persisting SQLite data

Attach a Render **persistent disk** to the backend service:

- Mount path: `/var/data`
- Size: 1 GB is sufficient for this demo

The app writes the SQLite database and working files under the configured data directory. On startup it only seeds the database when it is empty; it no longer wipes existing ledger data on each restart. The UI's **Reset demo data** button intentionally re-seeds it.

Render persistent disks are available for paid web services; Render services without a disk use an ephemeral filesystem. If you choose a free service without a disk, data can disappear after a restart or redeploy. SQLite is intended for this single-instance demo; don't scale the API to multiple instances.

Deploy the backend and wait for it to become **Live**. Open:

```text
https://YOUR-API-SERVICE.onrender.com/api/health
```

Expect JSON with `"status":"ok"`. Keep this API URL for the frontend setup.

## 2. Deploy the frontend

Create a **Static Site** using the same GitHub repository:

| Setting | Value |
|---|---|
| Root Directory | `frontend` |
| Build Command | `npm ci && npm run build` |
| Publish Directory | `dist` |

Add this environment variable to the static site:

| Key | Value |
|---|---|
| `VITE_API_BASE_URL` | Full backend URL, e.g. `https://YOUR-API-SERVICE.onrender.com` (no trailing slash) |

`VITE_API_BASE_URL` is used at build time. Save the setting and trigger a new deploy after adding or changing it.

When the static site is live, copy its full HTTPS origin and set it as `FRONTEND_ORIGINS` on the backend, without a trailing slash. Save and redeploy the backend so its CORS policy allows the UI origin.

## 3. Smoke-test the live app

1. Open the frontend's `onrender.com` URL.
2. Confirm the dashboard loads and the initial seeded `INV-889` record appears.
3. Run **Clean Digital Invoice (Exact Match)**. Expect **APPROVE**.
4. Click **Purchase orders** and confirm the ledger is populated.
5. Click **Reset demo data**, then run **Split Shipment #1** followed by **Split Shipment #2** without resetting between those two runs. Expect **APPROVE** then **REJECT**.
6. Reset again and run the duplicate and fuzzy-PO scenarios. Expect **REJECT** for the duplicate and **FLAG FOR REVIEW** for the fuzzy match.
7. Check `https://YOUR-API-SERVICE.onrender.com/docs` if you need to inspect or test API endpoints.

The first request to a free web service can take longer if the service has been idle. Wait for the API health check to respond before testing the UI.

## OCR note for Render

Render runs the API on Linux, while the current local OCR fallback invokes Windows PowerShell. Use the built-in scenario menu for the bundled scanned-invoice demos; those prepared scenarios remain repeatable. Clean, text-based PDFs can be uploaded directly. General scanned PDFs uploaded by a user do not yet have a Linux OCR engine configured, so do not present arbitrary scanned uploads as supported on the deployed version.

## Updating the deployment

Push changes to the connected branch in GitHub. Render will rebuild the static site and redeploy the API based on each service's auto-deploy setting. If you change a Render environment variable, redeploy the relevant service; frontend variables such as `VITE_API_BASE_URL` require a frontend rebuild.
