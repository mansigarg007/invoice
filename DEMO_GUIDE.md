# VeriFlow AP — Demo and Test Guide

This guide explains what is on screen, how to run every sample case, and what to point out in a recorded demo. It includes a complete walkthrough of the decisions and ledger changes—not just the buttons to click.

## 1. Start the application

Open two PowerShell terminals in the project folder.

**Terminal 1 — backend API**

```powershell
Set-Location 'C:\Users\Mansi Garg\Downloads\ZAMP'
py -m pip install -r requirements.txt
py -m uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 — web UI**

```powershell
Set-Location 'C:\Users\Mansi Garg\Downloads\ZAMP\frontend'
npm install
npm run dev
```

Open the Vite URL printed in Terminal 2, normally `http://localhost:5173`. The API health check is `http://127.0.0.1:8000/api/health`; the interactive API reference is at `http://127.0.0.1:8000/docs`.

On its first launch, the backend initializes the database and seeds sample vendors, purchase orders, and the historical Vanguard invoice `INV-889`. Later backend restarts keep the existing ledger. **Reset demo data** deliberately clears run history and re-seeds the baseline, vendors, and PO balances.

## 2. Understand the UI before recording

The app has two main views. You can describe the screen from left to right:

### Overview / Invoice runs

- **Left navigation:** Overview and Invoice runs show the dashboard; Purchase orders opens the ledger. The number beside Invoice runs is the number of records currently in Recent runs.
- **Summary cards:** Total runs, Approved, Needs review, and Rejected. After a reset, the seeded historical `INV-889` is included in these counts.
- **Load test scenario:** Opens the deterministic sample menu. Selecting a scenario starts a run; it does not just open the PDF.
- **Upload invoice:** Select or drop a PDF, PNG, or JPG/JPEG. OCR uses Windows PowerShell locally and Tesseract in the Render Docker deployment. If OCR cannot read a scan, missing values remain marked as missing and the invoice is sent for review rather than guessed.
- **Recent runs:** Each row shows vendor, invoice number (or filename when missing), amount, time, and decision. Use the search field to find a vendor or invoice number. Select a row to inspect its saved result.
- **Run detail panel:** Appears immediately when a run starts. Its four stages update live:
  1. Ingest & Extraction
  2. PO Matching
  3. Rule Engine
  4. Decision & Ledger

  Gray means pending, blue means running, green means completed, amber means warning, and red means a validation stage failed. A red Rule Engine stage is an invoice validation outcome, not a backend crash. After completion, the same panel shows the decision, extracted fields, PO match reasoning, and rule-by-rule results.
- **Extracted fields:** Call attention to vendor, invoice number, invoice date, invoice total, PO reference, and confidence. Missing critical values are explicitly labeled **Missing**.
- **Stage 1 — Ingest & Extraction:** The document type, extraction method, OCR status, extracted fields, confidence, and itemized lines show what the system read from the upload. Distinguish **Missing** (a required field was not found) from **Not stated** (an optional field, such as a PO reference, was absent).
- **Stage 2 — PO Matching:** Each candidate shows its PO total and remaining balance, match type, confidence, and component scores. For fuzzy matches, the confidence calculation shows how PO-reference similarity, description similarity, and amount match are weighted. Text similarity uses normalized character-sequence matching; amount match is a threshold check, not a graduated score. A fuzzy suggestion still requires human confirmation.
- **Stage 3 — Rule Engine:** Expand a rule to show its formula, expected value, actual value, and supporting details. **Tax and Line-Item Integrity** is expanded automatically and shows the line-item sum + tax = calculated total alongside the invoice's stated total.
- **Stage 4 — Decision & Ledger:** Read the decision reason to explain why the system approved, flagged, or rejected the invoice. An approved run shows the PO commitment before and after plus the new remaining balance; a review or rejection shows that the PO ledger was not changed.
- **Validation rules:** Each row shows PASS, WARN, or FAIL, along with a short explanation and the actual value. Point to the named rule that caused the decision. **Approved Vendor** checks whether the supplier is registered with ACTIVE status; unknown or pending vendors must be reviewed.

The app shows extracted data and decision evidence; it does not display the original PDF as a document preview. The sample PDFs are in `backend\sample_invoices\` if you want to open one separately.

### Show that a PDF is an input from the browser

For the video, demonstrate **Upload invoice** rather than using only **Load test scenario**. The scenario menu runs a bundled case directly; using Upload invoice visibly proves that a user can choose a local document in the browser.

1. Click **Upload invoice** in the top-right toolbar (or **Choose file** in the upload strip). The browser opens its file picker.
2. In the picker, navigate to `C:\Users\Mansi Garg\Downloads\ZAMP\backend\sample_invoices\` and choose `07_browser_upload_demo.pdf`. This upload-only PDF is not in the scenario menu.
3. Click **Open**. Point out the upload strip changes to **Processing invoice pipeline…** and the Run detail panel appears with the selected filename and four live stages.
4. Narrate the stages as they move. When finished, point to the Nimbus Cloud run in Recent runs and show the extracted invoice fields and **APPROVE** result.

**Say:** “I’m uploading a local invoice PDF through the browser—not selecting a preset scenario. The app receives the file, extracts its fields, matches its PO, and shows each processing stage.”

If you prefer, drag the same PDF from File Explorer into the dashed upload strip. Use the file picker for the recording if you want the file-selection step itself to be visible. Reset demo data before repeating this upload: it commits `$7,000` to PO-2026-74, and a second identical upload is correctly detected as a duplicate.

### Show different invoice formats and vendor approval

The **Load test scenario** menu includes focused examples; for a browser-input demonstration, use **Upload invoice** and choose the matching file from `backend\sample_invoices\`.

- **Unknown/pending vendor — `08_unapproved_vendor.pdf`:** Show the `BluePeak Analytics` vendor and the **Approved Vendor: WARN** rule. The decision is **FLAG FOR REVIEW**; no PO is matched and nothing is committed. A fresh reset seeds it as `PENDING_APPROVAL`; an older database without that vendor reports it as unregistered. Reset clears existing demo runs and ledger changes.
- **Bundled item, tax included — `09_bundled_tax_inclusive.pdf`:** Show the single gross bundle line, the note that tax is embedded, and the absence of a separate tax row. The line and total reconcile, so the decision is **APPROVE** against PO-2026-74.
- **PO implied by scope — `10_implicit_po.pdf`:** The invoice has no PO reference. Show the PO-2026-74 suggestion based on vendor, scope, and amount; it is **FLAG FOR REVIEW** until a person confirms it, and does not commit.
- **Scanned image — `11_scanned_image.png`:** Select the PNG in the browser file picker. It is an image-only document, so the backend uses OCR; point out the extracted fields and approved result. The local app uses Windows OCR, while Render uses Tesseract. If OCR cannot read a field on another scan, the app should flag it rather than guess.

Reset demo data before the bundle or image test if another run has already consumed PO-2026-74's balance. The bundle commits `$14,000`; the image commits `$6,000`.

### Purchase orders

The ledger table shows each PO’s total, committed amount, remaining balance, and status. Use it to prove that an approved invoice changed the ledger and a rejected or review-only invoice did not.

## 3. Recording tips

- Maximize the browser and keep the Recent runs and Run detail panels visible.
- For the PDF-input proof, use **Upload invoice** and choose `07_browser_upload_demo.pdf` with the file picker; do not substitute the scenario menu for this part.
- To show input diversity, use the file picker for `11_scanned_image.png`, then compare its OCR result with the clean text PDFs and the bundled/tax-inclusive example.
- Choose a scenario, then immediately point to the four stage indicators while they change. They move quickly for digital samples; narrate the stage names as they progress.
- After the run finishes, keep the selected run open while explaining its decision and the relevant rule.
- Switch to Purchase orders only when the scenario needs a ledger proof. Return to Overview to continue.
- Reset before a test when noted below. Do not reset between the two split-shipment tests.
- Say **APPROVE**, **FLAG FOR REVIEW**, or **REJECT** as shown by the decision badge. Explain that review means the system is asking a person to resolve uncertainty; it is not an approval.

## 4. Full walkthrough: what to show for every test case

This run of show takes about six minutes. The exact timing can vary while the browser loads each result.

### 0:00–0:30 — Introduce the app

**Show:** Overview, the four summary cards, the Load test scenario control, and the Recent runs list.

**Say:** “VeriFlow extracts invoice information, matches it to a purchase order, checks the financial rules, and records an explainable decision. The pipeline stages are visible while a run is processing. The final decision is backed by the extracted fields, match reasoning, and individual rules.”

Point out the three decision types: **APPROVE** means the checks support processing; **FLAG FOR REVIEW** means a person needs to resolve uncertainty or missing information; **REJECT** means a blocking validation failed.

### 0:30–1:00 — Upload a fresh PDF from the browser: exact-match approval

1. Click **Upload invoice** (top right) or **Choose file** (upload strip).
2. In the browser’s file picker, navigate to `backend\sample_invoices\` and select `07_browser_upload_demo.pdf`; click **Open**. This fresh upload-only sample is not a preset in Load test scenario.
3. Point out the selected filename, **Processing invoice pipeline…**, and the live stage indicators.
4. After processing, keep the Nimbus Cloud run selected in Recent runs.

**Highlight in Run detail:**
- Decision badge: **APPROVE**.
- Extracted fields: `INV-NCC-912`, `$7,000.00`, and PO `PO-2026-74`.
- PO match: **EXACT**, 100% confidence.
- Validation rules: Required Fields, Tax and Line-Item Integrity, duplicate check, PO balance, and tolerance should pass.
- If showing the ledger, PO-2026-74’s committed amount increases by `$7,000`, leaving `$7,000` remaining.

**Say:** “I selected a fresh local invoice PDF in the browser, not a preset scenario. It extracted invoice INV-NCC-912 for $7,000, matched PO-2026-74 exactly, and approved it. The PO ledger now shows the committed amount.”

Reset demo data before repeating this upload. The first upload commits `$7,000`; submitting the identical invoice again should be caught as a duplicate.

### 1:00–2:05 — Split shipment: approve within balance, then reject overdraw

1. Click **Reset demo data**. In Purchase orders, point out that PO-2026-1042 starts with `$0` committed and `$10,000` remaining.
2. Run **Split Shipment #1 (Partial PO Draw)**.
3. Show **APPROVE**, invoice `INV-NS-701`, the `$6,000` total, exact PO match, and passing balance check.
4. Open Purchase orders and show PO-2026-1042 now has `$6,000` committed and `$4,000` remaining.
5. Return to Overview and run **Split Shipment #2 (PO Overdraw)**, invoice `INV-NS-718`, without resetting.
6. Show **REJECT**, then open the run’s validation rules and point to **Remaining PO Balance**. It compares the `$5,000` invoice with `$4,000` remaining.
7. Reopen Purchase orders and prove the rejected run left the committed amount at `$6,000` and the remaining balance at `$4,000`.

**Say:** “The first shipment is a valid partial draw. The second is checked against the live remaining balance—not the original PO total—and cannot overdraw it. A rejected invoice does not consume PO balance.”

**Important:** These two tests are stateful. Run them in this order without resetting between them.

### 2:05–3:00 — Near-duplicate scan and exact duplicate

1. Click **Reset demo data** to restore the historical `INV-889` baseline. Point it out in Recent runs before running the duplicates.
2. Run **Skewed Scan Near-Duplicate (INV-BB9-REV)** for `$4,620`.
3. Show **REJECT** and the **Semantic Duplicate Detection** rule. Point to its matched historical invoice `INV-889`; the submitted invoice number differs, but the vendor, date proximity, amount, and line items are similar.
4. Run **Exact Duplicate Resubmission (INV-889)**, the same invoice number and business details as the seeded record.
5. Show that the same duplicate rule catches the identical invoice as well. If you open Purchase orders, PO-2026-889 remains at its seeded committed amount of `$4,620`; the repeat does not double-commit it.

**Say:** “The duplicate check catches both a resubmission with a changed invoice ID and an identical invoice resubmitted with its original ID. In both cases the seeded historical invoice is the comparison point, and neither repeat is committed.”

**Expected decisions:** both runs **REJECT**. Reset again before testing these if you want the historical baseline restored.

### 3:00–3:55 — Small variance versus internal arithmetic error

Run **Minor Variance Within 2% Tolerance**:

1. Show Meridian invoice `INV-MDS-312`, `$5,040`, against PO-2026-505 at `$5,000`.
2. Point to the **Remaining PO Balance** warning for the `$40` overage and the passing **PO Amount Tolerance** rule.
3. Show **APPROVE** and, if useful, the PO ledger after the approved amount is committed.
4. In Stage 4, show the committed amount before and after and the remaining balance.

**Say:** “The amount is slightly over the PO, but the variance is within the configured approval tolerance, so it is allowed under policy.”

Run **Internal Math / Tax Discrepancy**:

1. Show invoice `INV-MDS-319` and its stated total of `$4,650`.
2. Point to **Tax and Line-Item Integrity**: `$4,000` in line items plus `$400` tax calculates to `$4,400`, which does not equal the stated total.
3. Expand **Tax and Line-Item Integrity** if needed; show its formula, `$4,400` calculated expected versus `$4,650` invoice-stated actual, and the `$250` difference.
4. Show **REJECT** and the failed math rule. Stage 4 should confirm the rejected invoice did not increase the PO commitment.

**Say:** “This is different from a small PO variance: the invoice contradicts its own arithmetic, so tolerance cannot make the math consistent.”

Reset before the tolerance test if PO-2026-505 has already been used; an earlier approved run changes its remaining balance.

### 3:55–4:30 — Scanned invoice with a fuzzy PO suggestion

1. Choose **Scanned PDF with Typo PO & Semantic Match**.
2. Show `INV-NCC-904`, stated total `$7,500`, and the OCR-read PO reference `PO-2026-89`.
3. In Stage 2, point to suggested PO `PO-2026-98`, **FUZZY SEMANTIC**, and **86%** confidence. The breakdown is 72% PO-reference similarity, 100% vendor match, 91% description similarity, and 100% amount-threshold match.
4. Read the confidence equation: `0.35 * 72% + 0.45 * 91% + 0.20 * 100% = 86.15%`. The badge rounds this to **86%**. Explain that the vendor is a gate, while the PO reference, description, and amount contribute to this explicit weighted score.
5. Show **FLAG FOR REVIEW** in Stage 4 and the decision reason. The suggestion is not silently treated as an exact match, and the ledger remains unchanged until a person confirms it.

If a previously saved run shows a different confidence score or does not show the equation, restart the backend to load the latest code and run the scenario again. Older saved results are not recalculated.

**Say:** “The system can make a useful suggestion, but a fuzzy PO match crosses the human-review boundary.”

### 4:30–5:10 — Missing critical fields: do not guess

1. Choose **Missing Invoice Number, Date & Total**.
2. In Extracted fields, point out **Missing** for invoice number, invoice date, and invoice total.
3. In Validation rules, show **Required Fields** listing exactly those missing fields and the message that no values were inferred.
4. Show **FLAG FOR REVIEW**. If you show Purchase orders, note the PO-2026-101 committed value before the run and confirm it is unchanged afterward.

**Say:** “The system does not invent an invoice number, date, or total. It identifies exactly what is missing and asks for a person to provide it.”

### 5:10–5:40 — Close on evidence and auditability

Select one approved run and one rejected or review run. Summarize that each run keeps its stage trace, extracted fields, PO match explanation, rule outcomes, and final decision. End with: “Automation handles deterministic checks; uncertain matches and incomplete invoices stay visible for human review.”

## 5. Scenario quick reference

| Scenario in menu | Sample input | Expected decision | Point to this evidence |
|---|---|---|---|
| Clean Digital Invoice (Exact Match) | `01_happy_path_apex_cloud.pdf` | APPROVE | Exact PO match; line items plus tax equal `$12,960` |
| Split Shipment #1 (Partial PO Draw) | `02a_partial_inv_shipment1.pdf` | APPROVE | `$6,000` committed; `$4,000` remains |
| Split Shipment #2 (PO Overdraw) | `02b_partial_inv_overdraw.pdf` | REJECT | Remaining PO Balance fails: `$5,000` exceeds `$4,000` |
| Skewed Scan Near-Duplicate | `03b_vanguard_resubmitted_scan.pdf` | REJECT | Semantic Duplicate Detection matches historical `INV-889` |
| Exact Duplicate Resubmission | `03a_vanguard_original_digital.pdf` | REJECT | Exact repeat is detected; PO is not double-committed |
| Minor Variance Within 2% Tolerance | `04a_meridian_within_tolerance.pdf` | APPROVE | `$40` balance warning; PO Amount Tolerance passes |
| Internal Math / Tax Discrepancy | `04b_meridian_math_error.pdf` | REJECT | `$4,400` calculated versus `$4,650` stated |
| Scanned PDF with Typo PO | `05_nimbus_fuzzy_po_scan.pdf` | FLAG FOR REVIEW | `PO-2026-98` suggested at 86%; requires confirmation |
| Missing Invoice Number, Date & Total | `06_missing_critical_fields.pdf` | FLAG FOR REVIEW | Exact missing fields listed; no inferred values or PO commit |
| Unknown / Pending Vendor | `08_unapproved_vendor.pdf` | FLAG FOR REVIEW | **Approved Vendor** warns; no PO match or ledger commit |
| Bundled Line Item with Tax Included | `09_bundled_tax_inclusive.pdf` | APPROVE | One gross line matches `$14,000`; no separate tax row |
| Invoice without an Explicit PO | `10_implicit_po.pdf` | FLAG FOR REVIEW | PO-2026-74 suggested from vendor, scope, and amount; confirmation required |
| Scanned Invoice Image | `11_scanned_image.png` | APPROVE | PNG goes through OCR; extracted fields reconcile to `$6,000` |

Sample files are generated into `backend\sample_invoices\` by the backend. The scenario menu is the easiest repeatable way to run them. For a manual upload, use **Upload invoice** and choose a PDF, PNG, or JPG/JPEG. Image OCR uses Windows OCR locally and Tesseract on Render; if the OCR engine is unavailable or cannot read the scan, missing fields should remain missing and the invoice should be reviewed.

## 6. Optional API checks

Run a scenario and poll its progress from PowerShell:

```powershell
$run = Invoke-RestMethod -Method Post http://127.0.0.1:8000/api/scenarios/happy_path/run
do {
  Start-Sleep -Milliseconds 100
  $progress = Invoke-RestMethod "http://127.0.0.1:8000/api/runs/$($run.run_id)/progress"
} while ($progress.status -eq "RUNNING")
$progress.result
```

Scenario IDs: `happy_path`, `ec1a_partial_ok`, `ec1b_partial_overdraw`, `ec2_duplicate_scan`, `ec2b_exact_duplicate`, `ec3a_tolerance_ok`, `ec3b_math_error`, `ec4_fuzzy_po_scan`, `ec5_missing_fields`, `ec6_unapproved_vendor`, `format_bundled_tax_inclusive`, `format_implicit_po`, and `format_scanned_image`.

## 7. Rehearsal checklist and troubleshooting

- Start the backend and frontend in separate terminals; check `/api/health` if the UI cannot reach the API.
- Use **Reset demo data** before the split-shipment sequence and before the duplicate sequence.
- Do not reset between Split Shipment #1 and #2.
- Watch the four live stage indicators, then select completed runs to revisit their evidence.
- Open Purchase orders to prove committed amounts and remaining balances; rejected and review-only runs must not commit.
- If a scenario is missing, restart the backend to generate its sample PDF.
- If port `8000` is already in use, another backend process may be running. Reuse it or stop that specific VeriFlow process before starting a replacement.
- Keep both terminal windows available during recording; backend errors appear in the API terminal and frontend build errors appear in the UI terminal.
