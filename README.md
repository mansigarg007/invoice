# VeriFlow AP

VeriFlow is a runnable invoice-to-decision workspace built with FastAPI, SQLite, React, and Vite.

## Run locally

```powershell
py -m pip install -r requirements.txt
py -m uvicorn backend.main:app --reload --port 8000

cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

The startup sequence seeds realistic digital/scanned invoice PDFs, vendors, purchase orders, and a historical duplicate baseline.

See [DEMO_GUIDE.md](./DEMO_GUIDE.md) for a step-by-step UI tour, video run-of-show, test inputs, expected decisions, and rehearsal checklist.

See [RENDER_DEPLOY.md](./RENDER_DEPLOY.md) for Render service configuration, environment variables, SQLite persistence, and deployment smoke tests.

## Included scenarios

- Clean digital invoice with exact PO match
- Partial PO draw that remains within balance
- Partial PO overdraw that rejects
- Near-duplicate scanned invoice
- Within-tolerance PO variance
- Internal tax and line-item math error
- Typo PO reference with semantic PO suggestion
