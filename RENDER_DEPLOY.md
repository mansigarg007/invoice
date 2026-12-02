# Deploy VeriFlow AP as one Render service

The Render Blueprint creates one Docker web service. Docker builds the React/Vite frontend and serves it from the FastAPI application, so the UI and API share one Render URL and no frontend CORS configuration is needed.

## Deploy

1. Push the project to a GitHub repository. Keep `backend/sample_invoices/`; the app uses those files to build its demo scenarios. Do not commit `backend/data/`, uploads, renders, `.env` files, or credentials.
2. In Render, choose **New > Blueprint**, connect the repository, and apply the `render.yaml` configuration.
3. Wait for the `veriflow-ap` web service to become **Live**.
4. Open `https://YOUR-SERVICE.onrender.com`. Check `https://YOUR-SERVICE.onrender.com/api/health` for the API health response and `/docs` for the API reference.

The Blueprint uses the root `Dockerfile`. Its first build stage runs `npm ci` and `npm run build`; the final image contains the built frontend, FastAPI backend, and Linux Tesseract OCR. FastAPI serves the frontend and API from the same origin.

## Data storage

SQLite, uploaded invoices, rendered page images, and policy settings are written under `VERIFLOW_DATA_DIR` (`/var/data` in the Blueprint). A free Render service has ephemeral storage, so this demo data can be lost when the service is replaced or redeployed. For persistent demo data, attach a persistent disk at `/var/data`; Render disks require a paid service. This SQLite setup is for a single service instance, not a horizontally scaled deployment.

The application has no authentication and is intended for a demo. Do not upload real invoices or other sensitive documents.

## Smoke test

1. Open the service URL and confirm the dashboard loads with the seeded historical `INV-889`.
2. Run **Clean Digital Invoice (Exact Match)** and check for **APPROVE**.
3. Open **Purchase orders** and confirm the ledger is populated.
4. Reset demo data, then run **Split Shipment #1** followed by **Split Shipment #2** without resetting between them. Expect **APPROVE**, then **REJECT**.
5. Reset again and run the duplicate and fuzzy-PO scenarios. Expect **REJECT** for the duplicate and **FLAG FOR REVIEW** for the fuzzy suggestion.
6. Upload a scanned image or PDF to verify Tesseract OCR works in the Linux deployment.

The first request to a free service may take longer after it has been idle. Wait for `/api/health` to respond before recording the demo.

## Run the production container locally

From the repository root:

```powershell
docker build -t veriflow-ap .
docker run --rm -p 10000:10000 -e PORT=10000 -e VERIFLOW_DATA_DIR=/tmp/veriflow-data veriflow-ap
```

Open `http://localhost:10000`.
