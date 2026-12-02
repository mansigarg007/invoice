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

See [RENDER_DEPLOY.md](./RENDER_DEPLOY.md) for deploying the frontend and backend together as one Docker-based Render web service.

## Included scenarios

- Clean digital invoice with exact PO match
- Partial PO draw that remains within balance
- Partial PO overdraw that rejects
- Near-duplicate scanned invoice
- Exact duplicate resubmission without a second PO ledger commit
- Within-tolerance PO variance
- Internal tax and line-item math error
- Typo PO reference with semantic PO suggestion
- Missing invoice number, date, and total routed to review without guessing
- Unknown or pending-approval vendors are flagged and never committed to a PO
- Bundled line item with tax embedded in the gross price
- Missing PO reference with a human-confirmed PO suggestion
- Raster-only PNG invoice processed through OCR

Invoice runs expose live status for each processing stage. PDF, PNG, and JPG uploads are accepted; OCR uses Windows OCR locally and Tesseract in the Render Docker deployment.
