# VeriFlow AP — Demo and Test Guide

This guide is a rehearsal plan for the 5-minute walkthrough. It covers starting the app, navigating the UI, running every included scenario, and checking the expected result.

## 1. Start the application

Open two PowerShell terminals in the project folder.

**Terminal 1 — API and invoice pipeline**

```powershell
py -m pip install -r requirements.txt
py -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

**Terminal 2 — web UI**

```powershell
Set-Location .\frontend
npm install
npm run dev
```

Open the Vite URL printed in the second terminal, normally `http://localhost:5173`. The API is at `http://127.0.0.1:8000`; its interactive endpoint reference is at `http://127.0.0.1:8000/docs`.

The backend creates the SQLite ledger and sample invoice PDFs on startup. It seeds a historical Vanguard invoice (`INV-889`) for the duplicate test. **Starting the backend or using “Reset demo data” resets the ledger and PO balances.**

## 2. UI walkthrough

- **Left navigation:** Overview / Invoice runs shows the run dashboard. Purchase orders opens the ledger view.
- **Summary cards:** Total runs, approved, needs review, and rejected. Immediately after reset, the seeded historical invoice appears in the runs and contributes to the totals.
- **Load test scenario:** Opens the deterministic sample menu. Choose a scenario to run its sample invoice through the API; no file browsing is needed.
- **Upload invoice:** Select a PDF, or drag and drop a PDF into the upload area. Use one of the generated sample PDFs for repeatable results. The bundled scenarios use PDFs; raw image uploads are not supported in this build.
- **Recent runs:** Shows vendor, invoice number, amount, time, and decision. Select a row to inspect it.
- **Run detail:** Shows the run ID, four pipeline stages, decision explanation, extracted fields, PO match type and confidence, and individual rule results. Read the failed/warning rule alongside the decision to explain why it happened.
- **Purchase orders:** Shows PO total, committed amount, remaining balance, and status. This is the best place to demonstrate the state change after a partial invoice is approved.
- **Reset demo data:** Re-seeds sample vendors, POs, and the historical duplicate baseline. Use it before rehearsing the partial-invoice sequence.

The process runs when you click a scenario or upload a file. After the run completes, its stage trace and rule results are available by selecting that run; the stage list is an audit view, not a frame-by-frame animation.

## 3. Five-minute recording run of show

### 0:00–0:35 — Set the context

Say: “VeriFlow takes an invoice PDF, extracts the important fields, matches it to a purchase order, runs deterministic financial checks, and records an explainable decision. OCR helps read the document, but the rule engine—not OCR—makes the financial decision.”

Point out the dashboard, decision counts, scenario menu, and the distinction between **APPROVE**, **FLAG FOR REVIEW**, and **REJECT**.

### 0:35–1:05 — Happy path

1. Choose **Clean Digital Invoice (Exact Match)** from **Load test scenario**.
2. Select the new Apex Cloud run in Recent runs.
3. Show the extracted invoice number, amount, exact PO match, and passed rules.

**Input:** Apex Cloud Systems invoice `INV-2026-4401`, `$12,960`, PO `PO-2026-101`.

**Expected output:** **APPROVE**. The invoice total reconciles to the PO total and the line items plus tax. The approved amount is committed to that PO.

### 1:05–2:00 — Edge case 1: partial invoicing and PO balance

1. Click **Reset demo data** first so the NorthStar PO starts at `$10,000` remaining.
2. Run **Split Shipment #1 (Partial PO Draw)**.
3. Select Purchase orders and show PO-2026-1042 now has `$6,000` committed and `$4,000` remaining.
4. Return to Overview and run **Split Shipment #2 (PO Overdraw)**.
5. Select the second run and show the remaining-balance failure; revisit Purchase orders to show the rejected run did not consume the balance.

**Inputs:** First invoice is `$6,000` for PO-2026-1042; second is `$5,000` for the same PO.

**Expected outputs:** First **APPROVE**, leaving `$4,000`. Second **REJECT**, because `$5,000` exceeds the remaining `$4,000`. The second invoice does not change the ledger.

**Important:** Run these in order, without resetting between them. The second case is specifically stateful.

### 2:00–2:40 — Edge case 2: near-duplicate scan

1. Click **Reset demo data**. This restores the original historical `INV-889` record.
2. Run **Skewed Scan Near-Duplicate (INV-BB9-REV)**.
3. Select the run and point out the duplicate rule and its matched historical invoice.

**Input:** Vanguard scanned invoice `INV-BB9-REV`, `$4,620`, with matching vendor, PO, date proximity, and line items to historical `INV-889`.

**Expected output:** **REJECT** as a potential duplicate, even though its invoice ID differs. The seeded original makes this test repeatable.

### 2:40–3:25 — Edge case 3: tolerance versus arithmetic error

Run these two independently; either order works.

**Within tolerance**
1. Choose **Minor Variance Within 2% Tolerance**.
2. Show the PO variance rule and approved decision.

**Input:** Meridian invoice `INV-MDS-312`, `$5,040`, against a `$5,000` PO.

**Expected output:** **APPROVE**. The `$40` variance is within the configured tolerance, and the PO balance check marks the small overage as a warning rather than rejecting it.

**Internal math error**
1. Choose **Internal Math / Tax Discrepancy**.
2. Show the math rule’s calculated value against the invoice’s stated total.

**Input:** Meridian invoice `INV-MDS-319`; line items total `$4,000`, tax is `$400`, but stated total is `$4,650`.

**Expected output:** **REJECT**. The calculated `$4,400` does not match the stated total.

### 3:25–4:10 — Edge case 4: fuzzy PO suggestion

1. Choose **Scanned PDF with Typo PO & Semantic Match**.
2. Select the run and show the suggested PO, match type, confidence, and explanation in the PO match card.

**Input:** Nimbus invoice `INV-NCC-904`, `$7,500`, with typo `PO-2026-89` and a migration description.

**Expected output:** **FLAG FOR REVIEW**, suggesting `PO-2026-98` at 87% confidence. It is not auto-approved: a human should confirm a fuzzy match.

### 4:10–5:00 — Close on auditability

Select one approved and one rejected/flagged run. Summarize that each run records the extracted values, match reasoning, rule-by-rule outcome, and final decision. Optionally open Purchase orders to show committed balance. End with the human review boundary: a fuzzy match is surfaced for a person rather than silently treated as exact.

## 4. Scenario reference

| UI scenario | Sample invoice | Expected decision | Key proof point |
|---|---|---|---|
| Clean Digital Invoice (Exact Match) | `01_happy_path_apex_cloud.pdf` | APPROVE | Exact PO, line-item and tax math |
| Split Shipment #1 (Partial PO Draw) | `02a_partial_inv_shipment1.pdf` | APPROVE | Commits `$6,000`; leaves `$4,000` |
| Split Shipment #2 (PO Overdraw) | `02b_partial_inv_overdraw.pdf` | REJECT | `$5,000` exceeds remaining `$4,000` |
| Skewed Scan Near-Duplicate | `03b_vanguard_resubmitted_scan.pdf` | REJECT | Detects seeded historical `INV-889` |
| Minor Variance Within 2% Tolerance | `04a_meridian_within_tolerance.pdf` | APPROVE | `$40` variance within policy |
| Internal Math / Tax Discrepancy | `04b_meridian_math_error.pdf` | REJECT | `$4,400` calculated versus `$4,650` stated |
| Scanned PDF with Typo PO | `05_nimbus_fuzzy_po_scan.pdf` | FLAG_FOR_REVIEW | Suggests `PO-2026-98` at 87% |

Sample PDFs are generated into `backend/sample_invoices/` when the backend starts. For a manual upload test, use a PDF from that folder through **Upload invoice**. The bundled scenarios are the recommended repeatable video inputs.

## 5. Optional API checks

The same scenarios are callable without the UI. For example:

```powershell
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/reset
Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/scenarios/happy_path/run
Invoke-RestMethod http://127.0.0.1:8000/api/runs
Invoke-RestMethod http://127.0.0.1:8000/api/purchase-orders
```

Use the scenario IDs `happy_path`, `ec1a_partial_ok`, `ec1b_partial_overdraw`, `ec2_duplicate_scan`, `ec3a_tolerance_ok`, `ec3b_math_error`, and `ec4_fuzzy_po_scan`. The OpenAPI page at `/docs` also lets you exercise the endpoints.

## 6. Rehearsal checklist and troubleshooting

- Start both terminals and wait for the UI and API before recording.
- Click **Reset demo data** before a clean rehearsal; confirm it before the stateful split-shipment test.
- Run the partial shipment invoices in sequence without a reset between them.
- Reset before the duplicate case so the historical baseline is present.
- Select each run after it completes; the decision and rule explanation appear in its detail panel.
- If the UI cannot reach the API, confirm the backend is listening on port `8000`.
- If a sample scenario is missing, restart the backend to regenerate the sample PDFs.
- Keep both terminal windows available during troubleshooting; Python/API errors appear in the backend terminal and frontend build errors in the UI terminal.
