import { useEffect, useMemo, useRef, useState } from 'react'
import {
  Activity, ArrowUpRight, CheckCircle2, ChevronDown, CircleDollarSign,
  Circle, Clock3, FileText, Gauge, Inbox, LayoutDashboard, LoaderCircle, RefreshCw,
  Search, Settings, ShieldCheck, Upload, XCircle, AlertTriangle,
} from 'lucide-react'

type Scenario = { id: string; badge: string; title: string; subtitle: string; filename: string; expected_decision: string; category: string }
type LineItem = { description: string; quantity: number; unit_price: number; line_total: number; confidence?: number }
type ExtractedInvoice = {
  invoice_number?: string | null; invoice_date?: string | null; due_date?: string | null; vendor_name?: string | null;
  vendor_tax_id?: string | null; po_number?: string | null; subtotal?: number | null; tax_amount?: number | null;
  total_amount?: number | null; line_items?: LineItem[]; document_type?: string; extraction_method?: string;
  ocr_applied?: boolean; overall_confidence?: number; raw_text?: string
}
type Rule = {
  rule_id: string; rule_name: string; category: string; status: 'PASS' | 'WARN' | 'FAIL';
  expected_value: string; actual_value: string; formula: string; message: string; details?: Record<string, unknown>
}
type PoCandidate = {
  po_number: string; vendor_name: string; description: string; total_amount: number; committed_amount: number;
  remaining_balance: number; status: string; match_type: string; confidence: number;
  breakdown?: Record<string, number>; score_calculation?: string
}
type PoMatch = { status: string; matched_po?: PoCandidate | null; candidates?: PoCandidate[]; reasoning: string }
type PipelineStage = {
  stage_num: number; stage_key: string; title: string; status: string; duration_ms: number; summary: string;
  payload?: Record<string, unknown>
}
type LedgerEvidence = {
  committed: boolean; po_number?: string | null; previous_committed?: number; new_committed?: number;
  remaining_balance?: number; new_status?: string; message?: string
}
type Run = {
  run_id: string; filename: string; created_at: string; decision: 'APPROVE' | 'FLAG_FOR_REVIEW' | 'REJECT';
  decision_reason: string; executive_summary: string; total_duration_ms: number; page_count: number;
  page_image_urls: string[]; extracted: ExtractedInvoice; po_match: PoMatch; validation_rules: Rule[];
  stages: PipelineStage[];
  hitl_resolved?: boolean
}
type RunProgress = {
  run_id: string; filename: string; status: 'RUNNING' | 'COMPLETED' | 'FAILED';
  stages: PipelineStage[]; error?: string; result?: Run
}
type Po = { po_number: string; vendor_name: string; description: string; total_amount: number; committed_amount: number; remaining_balance: number; status: string }

const API = import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, '') || ''

function decisionClass(decision: string) {
  if (decision === 'APPROVE') return 'approved'
  if (decision === 'REJECT') return 'rejected'
  return 'review'
}

function DecisionBadge({ decision }: { decision: string }) {
  const Icon = decision === 'APPROVE' ? CheckCircle2 : decision === 'REJECT' ? XCircle : AlertTriangle
  return <span className={`decision-badge ${decisionClass(decision)}`}><Icon size={13} />{decision.replace(/_/g, ' ')}</span>
}

function App() {
  const [runs, setRuns] = useState<Run[]>([])
  const [scenarios, setScenarios] = useState<Scenario[]>([])
  const [pos, setPos] = useState<Po[]>([])
  const [selected, setSelected] = useState<Run | null>(null)
  const [activeProgress, setActiveProgress] = useState<RunProgress | null>(null)
  const [activeTab, setActiveTab] = useState<'runs' | 'purchase-orders'>('runs')
  const [scenarioOpen, setScenarioOpen] = useState(false)
  const [running, setRunning] = useState(false)
  const [runError, setRunError] = useState<string | null>(null)
  const [search, setSearch] = useState('')
  const [dropActive, setDropActive] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)

  async function refresh() {
    const [runRes, scenarioRes, poRes] = await Promise.all([
      fetch(`${API}/api/runs`), fetch(`${API}/api/scenarios`), fetch(`${API}/api/purchase-orders`),
    ])
    if (!runRes.ok || !scenarioRes.ok || !poRes.ok) throw new Error('Unable to refresh invoice data.')
    const runData = await runRes.json()
    setRuns(runData)
    setScenarios(await scenarioRes.json())
    setPos(await poRes.json())
  }

  useEffect(() => { refresh() }, [])

  async function startRun(url: string, init?: RequestInit) {
    setRunning(true)
    setRunError(null)
    setActiveProgress(null)
    setSelected(null)
    try {
      const startRes = await fetch(url, init)
      if (!startRes.ok) throw new Error(await startRes.text())
      let progress: RunProgress = await startRes.json()
      setActiveProgress(progress)
      while (progress.status === 'RUNNING') {
        await new Promise(resolve => setTimeout(resolve, 100))
        const progressRes = await fetch(`${API}/api/runs/${progress.run_id}/progress`)
        if (!progressRes.ok) throw new Error(await progressRes.text())
        progress = await progressRes.json()
        setActiveProgress(progress)
      }
      if (progress.status === 'FAILED') throw new Error(progress.error || 'Invoice processing failed.')
      if (!progress.result) throw new Error('Processing completed without a run result.')
      await refresh()
      setSelected(progress.result)
      setActiveProgress(null)
    } catch (error) {
      setRunError(error instanceof Error ? error.message : 'Invoice processing failed.')
    } finally {
      setRunning(false)
    }
  }

  async function processFile(file: File) {
    setScenarioOpen(false)
    const form = new FormData()
    form.append('file', file)
    await startRun(`${API}/api/process`, { method: 'POST', body: form })
  }

  async function runScenario(scenario: Scenario) {
    setScenarioOpen(false)
    await startRun(`${API}/api/scenarios/${scenario.id}/run`, { method: 'POST' })
  }

  async function resetData() {
    try {
      const res = await fetch(`${API}/api/reset`, { method: 'POST' })
      if (!res.ok) throw new Error(await res.text())
      await refresh()
      setSelected(null)
      setActiveProgress(null)
      setRunError(null)
    } catch (error) {
      setRunError(error instanceof Error ? error.message : 'Unable to reset demo data.')
    }
  }

  const filteredRuns = useMemo(() => runs.filter(run =>
    `${run.filename} ${run.extracted?.vendor_name || ''} ${run.extracted?.invoice_number || ''}`.toLowerCase().includes(search.toLowerCase())
  ), [runs, search])

  const approved = runs.filter(r => r.decision === 'APPROVE').length
  const rejected = runs.filter(r => r.decision === 'REJECT').length
  const review = runs.filter(r => r.decision === 'FLAG_FOR_REVIEW').length

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><ShieldCheck size={20} /></div>
          <div><strong>VeriFlow</strong><span>AP Intelligence</span></div>
        </div>
        <nav>
          <button className={activeTab === 'runs' ? 'nav-active' : ''} onClick={() => setActiveTab('runs')}><LayoutDashboard size={17} />Overview</button>
          <button onClick={() => setActiveTab('runs')}><Inbox size={17} />Invoice runs<span className="nav-count">{runs.length}</span></button>
          <button className={activeTab === 'purchase-orders' ? 'nav-active' : ''} onClick={() => setActiveTab('purchase-orders')}><CircleDollarSign size={17} />Purchase orders</button>
        </nav>
        <div className="sidebar-footer">
          <div className="system-dot"><span />Systems operational</div>
          <button disabled={running} onClick={resetData}><RefreshCw size={15} />Reset demo data</button>
        </div>
      </aside>

      <main>
        <header className="topbar">
          <div>
            <p>Accounts Payable</p>
            <h1>Invoice processing</h1>
          </div>
          <div className="top-actions">
            <button className="icon-button" title="Refresh" onClick={refresh}><RefreshCw size={17} /></button>
            <div className="scenario-wrap">
              <button className="scenario-button" disabled={running} onClick={() => setScenarioOpen(!scenarioOpen)}>
                <Activity size={16} />Load test scenario<ChevronDown size={15} />
              </button>
              {scenarioOpen && <div className="scenario-menu">
                {scenarios.map(s => <button key={s.id} disabled={running} onClick={() => runScenario(s)}>
                  <span className="scenario-badge">{s.badge}</span>
                  <div><strong>{s.title}</strong><small>{s.subtitle}</small></div>
                  <ArrowUpRight size={15} />
                </button>)}
              </div>}
            </div>
            <button className="primary-button" disabled={running} onClick={() => fileRef.current?.click()}><Upload size={16} />Upload invoice</button>
            <input ref={fileRef} type="file" accept=".pdf,.png,.jpg,.jpeg" hidden onChange={e => { const file = e.target.files?.[0]; e.currentTarget.value = ''; if (file) processFile(file) }} />
          </div>
        </header>

        {activeTab === 'runs' ? (
          <div className="content">
            <section className="metrics">
              <Metric title="Total runs" value={String(runs.length)} icon={<Activity />} accent="blue" />
              <Metric title="Approved" value={String(approved)} icon={<CheckCircle2 />} accent="green" />
              <Metric title="Needs review" value={String(review)} icon={<AlertTriangle />} accent="amber" />
              <Metric title="Rejected" value={String(rejected)} icon={<XCircle />} accent="red" />
            </section>

            {runError && <div className="run-error" role="alert">{runError}</div>}
            <section
              className={`upload-strip ${dropActive ? 'drop-active' : ''}`}
              onDragOver={e => { e.preventDefault(); setDropActive(true) }}
              onDragLeave={() => setDropActive(false)}
              onDrop={e => { e.preventDefault(); setDropActive(false); const f = e.dataTransfer.files[0]; if (f && !running) processFile(f) }}
            >
              <div className="upload-icon"><FileText size={21} /></div>
              <div><strong>{running ? 'Processing invoice pipeline…' : 'Drop an invoice here or browse files'}</strong><span>PDF, PNG or JPG · OCR fallback enabled</span></div>
              <button disabled={running} onClick={() => fileRef.current?.click()}>Choose file</button>
            </section>

            <section className="workspace">
              <div className="run-panel">
                <div className="panel-header">
                  <div><h2>Recent runs</h2><span>{filteredRuns.length} invoices</span></div>
                  <label className="search"><Search size={15} /><input value={search} onChange={e => setSearch(e.target.value)} placeholder="Search invoices" /></label>
                </div>
                <div className="run-list">
                  {filteredRuns.map(run => (
                    <button key={run.run_id} className={`run-row ${selected?.run_id === run.run_id ? 'selected' : ''}`} onClick={() => setSelected(run)}>
                      <div className="file-icon"><FileText size={18} /></div>
                      <div className="run-main">
                        <strong>{run.extracted?.vendor_name || 'Unknown vendor'}</strong>
                        <span>{run.extracted?.invoice_number || run.filename}</span>
                      </div>
                      <div className="run-amount">
                        <strong>{run.extracted?.total_amount == null ? '—' : `$${Number(run.extracted.total_amount).toLocaleString(undefined, { minimumFractionDigits: 2 })}`}</strong>
                        <span>{new Date(run.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                      </div>
                      <DecisionBadge decision={run.decision} />
                    </button>
                  ))}
                  {filteredRuns.length === 0 && <div className="empty">No matching invoice runs.</div>}
                </div>
              </div>

              {activeProgress ? <RunProgressDetail progress={activeProgress} /> : selected ? <RunDetail run={selected} /> : <div className="detail-empty"><Gauge size={32} /><h3>Select an invoice run</h3><p>Review extraction, matching logic, and the deterministic decision trail.</p></div>}
            </section>
          </div>
        ) : (
          <div className="content"><PoTable pos={pos} /></div>
        )}
      </main>
    </div>
  )
}

function Metric({ title, value, icon, accent }: { title: string; value: string; icon: React.ReactNode; accent: string }) {
  return <div className="metric"><div className={`metric-icon ${accent}`}>{icon}</div><div><span>{title}</span><strong>{value}</strong></div></div>
}

function PipelineStages({ stages }: { stages: Run['stages'] }) {
  return (
    <div className="pipeline">
      {stages.map((stage, i) => {
        const Icon = stage.status === 'RUNNING' ? LoaderCircle : stage.status === 'PENDING' ? Circle : i === 3 ? ShieldCheck : CheckCircle2
        const detail = stage.status === 'PENDING'
          ? 'Pending'
          : stage.status === 'RUNNING'
            ? 'Running…'
            : `${stage.duration_ms} ms`
        return (
          <div className="stage" key={stage.stage_key} title={stage.summary}>
            <div className={`stage-node ${stage.status.toLowerCase()}`}><Icon size={14} /></div>
            {i < stages.length - 1 && <div className="stage-line" />}
            <div><strong>{stage.title}</strong><span>{detail}</span></div>
          </div>
        )
      })}
    </div>
  )
}

function RunProgressDetail({ progress }: { progress: RunProgress }) {
  const failed = progress.status === 'FAILED'
  return (
    <aside className="detail-panel">
      <div className="detail-header">
        <div><span>RUN {progress.run_id.slice(0, 8).toUpperCase()}</span><h2>{failed ? 'Processing failed' : 'Processing invoice'}</h2></div>
        <span className={`run-state ${failed ? 'failed' : 'running'}`}>{failed ? 'FAILED' : 'LIVE'}</span>
      </div>
      <PipelineStages stages={progress.stages} />
      <div className="decision-card">
        <span>{failed ? 'Processing error' : progress.filename}</span>
        <p>{failed ? progress.error : 'The invoice is moving through each pipeline stage. This view updates as stage statuses change.'}</p>
      </div>
    </aside>
  )
}

function formatMoney(value: number | null | undefined) {
  if (value == null || !Number.isFinite(value)) return '—'
  return `$${value.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function readLedgerEvidence(stages: PipelineStage[]): LedgerEvidence | null {
  const stage = stages.find(item => item.stage_key === 'DECISION_LEDGER')
  const value = stage?.payload?.ledger
  if (!isRecord(value) || typeof value.committed !== 'boolean') return null
  return {
    committed: value.committed,
    po_number: typeof value.po_number === 'string' ? value.po_number : null,
    previous_committed: typeof value.previous_committed === 'number' ? value.previous_committed : undefined,
    new_committed: typeof value.new_committed === 'number' ? value.new_committed : undefined,
    remaining_balance: typeof value.remaining_balance === 'number' ? value.remaining_balance : undefined,
    new_status: typeof value.new_status === 'string' ? value.new_status : undefined,
    message: typeof value.message === 'string' ? value.message : undefined,
  }
}

function formatRuleDetail(key: string, value: unknown) {
  if (value == null) return 'Not recorded'
  if (typeof value === 'number') {
    return ['line_sum', 'tax', 'calculated_total'].includes(key)
      ? formatMoney(value)
      : value.toLocaleString(undefined, { maximumFractionDigits: 3 })
  }
  if (typeof value === 'string' || typeof value === 'boolean') return String(value)
  return JSON.stringify(value)
}

function scoreLabel(key: string) {
  const labels: Record<string, string> = {
    po_number_similarity: 'PO reference similarity',
    vendor_match: 'Vendor match',
    description_similarity: 'Description similarity',
    amount_similarity: 'Amount threshold match',
  }
  return labels[key] || key.replace(/_/g, ' ')
}

function ScoreBreakdown({ candidate, hasPoReference }: { candidate: PoCandidate; hasPoReference: boolean }) {
  const scores = Object.entries(candidate.breakdown || {})
  if (scores.length === 0 && !candidate.score_calculation) return null
  return (
    <div className="score-breakdown">
      {scores.map(([key, score]) => {
        const percentage = Math.round(Math.max(0, Math.min(1, score)) * 100)
        const notProvided = key === 'po_number_similarity' && !hasPoReference
        return (
          <div className="score-row" key={key}>
            <span>{scoreLabel(key)}</span>
            <div className="score-track"><i style={{ width: `${percentage}%` }} /></div>
            <strong>{notProvided ? 'Not provided' : `${percentage}%`}</strong>
          </div>
        )
      })}
      {candidate.score_calculation && <p className="score-calculation"><strong>Confidence calculation:</strong> <code>{candidate.score_calculation}</code></p>}
      <small>Text scores use normalized character-sequence similarity. Amount match is binary: within max($150, 2% of PO total) or outside it.</small>
    </div>
  )
}

function RunDetail({ run }: { run: Run }) {
  const extraction = run.extracted
  const stages = run.stages || []
  const extractionStage = stages.find(stage => stage.stage_key === 'INGEST_EXTRACT')
  const poStage = stages.find(stage => stage.stage_key === 'PO_MATCH')
  const rulesStage = stages.find(stage => stage.stage_key === 'DETERMINISTIC_RULES')
  const decisionStage = stages.find(stage => stage.stage_key === 'DECISION_LEDGER')
  const matchedPo = run.po_match?.matched_po
  const candidates = [
    ...(matchedPo ? [matchedPo] : []),
    ...(run.po_match?.candidates || []).filter(candidate => candidate.po_number !== matchedPo?.po_number),
  ]
  const ledger = readLedgerEvidence(stages)

  return (
    <aside className="detail-panel">
      <div className="detail-header">
        <div><span>RUN {run.run_id.slice(0, 8).toUpperCase()}</span><h2>{extraction?.invoice_number || 'Invoice'}</h2></div>
        <DecisionBadge decision={run.decision} />
      </div>

      <PipelineStages stages={stages} />

      <div className="decision-card">
        <span>Executive decision</span>
        <p>{run.executive_summary}</p>
      </div>

      <div className="detail-section">
        <h3><span className="stage-index">Stage 1</span> Ingest &amp; Extraction</h3>
        <p className="stage-summary">{extractionStage?.summary || 'Extraction evidence for the selected invoice.'}</p>
        <div className="extraction-meta">
          <span>{(extraction?.document_type || 'Document type unavailable').replace(/_/g, ' ')}</span>
          <span>{extraction?.extraction_method || 'Extraction method unavailable'}</span>
          {extraction?.ocr_applied && <span>OCR applied</span>}
        </div>
        <div className="field-grid">
          <Field label="Vendor" value={extraction?.vendor_name || 'Missing'} />
          <Field label="Invoice number" value={extraction?.invoice_number || 'Missing'} />
          <Field label="Invoice date" value={extraction?.invoice_date || 'Missing'} />
          <Field label="Invoice total" value={extraction?.total_amount == null ? 'Missing' : formatMoney(extraction.total_amount)} />
          <Field label="PO reference on invoice" value={extraction?.po_number || 'Not stated'} />
          <Field label="Subtotal" value={extraction?.subtotal == null ? 'Not stated' : formatMoney(extraction.subtotal)} />
          <Field label="Tax stated separately" value={extraction?.tax_amount == null ? 'Not stated' : formatMoney(extraction.tax_amount)} />
          <Field label="Extraction confidence" value={`${Math.round((extraction?.overall_confidence || 0) * 100)}%`} />
        </div>
        {extraction?.line_items?.length ? (
          <div className="line-items">
            <strong>Extracted line items</strong>
            <div className="line-items-scroll">
              <table>
                <thead><tr><th>Description</th><th>Qty</th><th>Unit</th><th>Line total</th></tr></thead>
                <tbody>{extraction.line_items.map((item, index) => (
                  <tr key={`${item.description}-${index}`}>
                    <td>{item.description}</td><td>{item.quantity.toLocaleString()}</td>
                    <td>{formatMoney(item.unit_price)}</td><td>{formatMoney(item.line_total)}</td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          </div>
        ) : <p className="stage-note">No line items were extracted from this document.</p>}
      </div>

      <div className="detail-section">
        <h3><span className="stage-index">Stage 2</span> PO Matching</h3>
        <p className="stage-summary">{poStage?.summary || run.po_match?.reasoning}</p>
        {candidates.length ? (
          <div className="candidate-list">
            {candidates.map(candidate => {
              const isSelected = candidate.po_number === matchedPo?.po_number
              return (
                <div className={`match-card ${isSelected ? 'is-selected' : 'is-alternative'}`} key={candidate.po_number}>
                  <div className="match-top">
                    <strong>{candidate.po_number}{isSelected ? ' · selected' : ' · candidate'}</strong>
                    <span>{candidate.match_type.replace(/_/g, ' ')} · {Math.round(candidate.confidence * 100)}%</span>
                  </div>
                  <p>{candidate.description}</p>
                  <div className="match-facts">
                    <span>PO total <strong>{formatMoney(candidate.total_amount)}</strong></span>
                    <span>Remaining <strong>{formatMoney(candidate.remaining_balance)}</strong></span>
                  </div>
                  <ScoreBreakdown candidate={candidate} hasPoReference={Boolean(extraction?.po_number)} />
                </div>
              )
            })}
          </div>
        ) : (
          <div className="match-card no-match"><strong>No purchase order matched</strong><small>{run.po_match?.reasoning || 'No candidate details were returned.'}</small></div>
        )}
        {matchedPo && <p className="stage-note">A fuzzy or vendor-only candidate is a suggestion, not an accepted match. It must be confirmed before approval.</p>}
      </div>

      <div className="detail-section">
        <h3><span className="stage-index">Stage 3</span> Rule Engine</h3>
        <p className="stage-summary">{rulesStage?.summary || 'Deterministic validation evidence.'}</p>
        <div className="rule-list">
          {run.validation_rules?.map(rule => (
            <details className="rule" key={rule.rule_id} open={rule.rule_id === 'R2_MATH' || rule.status !== 'PASS'}>
              <summary className="rule-summary">
                <span className={`rule-status ${rule.status.toLowerCase()}`}>{rule.status === 'PASS' ? <CheckCircle2 size={14} /> : rule.status === 'FAIL' ? <XCircle size={14} /> : <AlertTriangle size={14} />}</span>
                <span className="rule-copy"><strong>{rule.rule_name}</strong><span>{rule.message}</span></span>
                <small>{rule.status}</small>
              </summary>
              <div className="rule-evidence">
                <div><strong>Formula</strong><code>{rule.formula}</code></div>
                <div><strong>Expected</strong><span>{rule.expected_value}</span></div>
                <div><strong>Actual</strong><span>{rule.actual_value}</span></div>
                {rule.rule_id === 'R2_MATH' && typeof rule.details?.line_sum === 'number' && typeof rule.details.tax === 'number' && typeof rule.details.calculated_total === 'number' && (
                  <p className="math-equation">
                    {formatMoney(rule.details.line_sum)} line items + {formatMoney(rule.details.tax)} tax = {formatMoney(rule.details.calculated_total)} calculated; invoice states {formatMoney(extraction?.total_amount)}.
                    {extraction?.total_amount != null && ` Difference: ${formatMoney(Math.abs(rule.details.calculated_total - extraction.total_amount))}.`}
                  </p>
                )}
                {Object.entries(rule.details || {}).length > 0 && (
                  <dl className="rule-details">
                    {Object.entries(rule.details || {}).map(([key, value]) => (
                      <div key={key}><dt>{key.replace(/_/g, ' ')}</dt><dd>{formatRuleDetail(key, value)}</dd></div>
                    ))}
                  </dl>
                )}
              </div>
            </details>
          ))}
        </div>
      </div>

      <div className="detail-section">
        <h3><span className="stage-index">Stage 4</span> Decision &amp; Ledger</h3>
        <p className="stage-summary">{decisionStage?.summary || 'Final outcome and posting result.'}</p>
        <div className="decision-reason"><strong>Decision reason</strong><p>{run.decision_reason}</p></div>
        {ledger?.committed ? (
          <div className="ledger-evidence committed">
            <strong>Invoice committed to {ledger.po_number}</strong>
            <span>PO committed amount: {formatMoney(ledger.previous_committed)} -&gt; {formatMoney(ledger.new_committed)}</span>
            <span>Remaining balance: {formatMoney(ledger.remaining_balance)} · Status: {ledger.new_status || 'Updated'}</span>
          </div>
        ) : (
          <div className="ledger-evidence unchanged">
            <strong>PO ledger unchanged</strong>
            <span>{ledger?.message || (run.decision === 'APPROVE' ? 'Ledger snapshot was not recorded for this older run.' : 'Review and rejected invoices are not committed.')}</span>
          </div>
        )}
      </div>
    </aside>
  )
}

function Field({ label, value }: { label: string; value: string }) {
  return <div className="field"><span>{label}</span><strong>{value}</strong></div>
}

function PoTable({ pos }: { pos: Po[] }) {
  return (
    <section className="po-page">
      <div className="po-heading"><div><p>Ledger</p><h2>Purchase orders</h2></div><span>{pos.length} open records</span></div>
      <div className="po-table">
        <div className="po-table-head"><span>PO / Vendor</span><span>Description</span><span>Total</span><span>Committed</span><span>Remaining</span><span>Status</span></div>
        {pos.map(po => (
          <div className="po-row" key={po.po_number}>
            <div><strong>{po.po_number}</strong><span>{po.vendor_name}</span></div>
            <div>{po.description}</div>
            <strong>${po.total_amount.toLocaleString()}</strong>
            <strong>${po.committed_amount.toLocaleString()}</strong>
            <strong className={po.remaining_balance <= 0 ? 'zero' : ''}>${po.remaining_balance.toLocaleString()}</strong>
            <span className={`po-status ${po.status.toLowerCase()}`}>{po.status.replace(/_/g, ' ')}</span>
          </div>
        ))}
      </div>
    </section>
  )
}

export default App
