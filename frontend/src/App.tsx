import { useEffect, useMemo, useRef, useState } from 'react'
import {
  Activity, ArrowUpRight, CheckCircle2, ChevronDown, CircleDollarSign,
  Clock3, FileText, Gauge, Inbox, LayoutDashboard, RefreshCw,
  Search, Settings, ShieldCheck, Upload, XCircle, AlertTriangle,
} from 'lucide-react'

type Scenario = { id: string; badge: string; title: string; subtitle: string; filename: string; expected_decision: string; category: string }
type Rule = { rule_id: string; rule_name: string; category: string; status: 'PASS' | 'WARN' | 'FAIL'; expected_value: string; actual_value: string; formula: string; message: string }
type Run = {
  run_id: string; filename: string; created_at: string; decision: 'APPROVE' | 'FLAG_FOR_REVIEW' | 'REJECT';
  decision_reason: string; executive_summary: string; total_duration_ms: number; page_count: number;
  page_image_urls: string[]; extracted: any; po_match: any; validation_rules: Rule[];
  stages: { stage_num: number; stage_key: string; title: string; status: string; duration_ms: number; summary: string }[];
  hitl_resolved?: boolean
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
  const [activeTab, setActiveTab] = useState<'runs' | 'purchase-orders'>('runs')
  const [scenarioOpen, setScenarioOpen] = useState(false)
  const [running, setRunning] = useState(false)
  const [search, setSearch] = useState('')
  const [dropActive, setDropActive] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)

  async function refresh() {
    const [runRes, scenarioRes, poRes] = await Promise.all([
      fetch(`${API}/api/runs`), fetch(`${API}/api/scenarios`), fetch(`${API}/api/purchase-orders`),
    ])
    const runData = await runRes.json()
    setRuns(runData)
    setScenarios(await scenarioRes.json())
    setPos(await poRes.json())
  }

  useEffect(() => { refresh() }, [])

  async function processFile(file: File) {
    setRunning(true)
    setScenarioOpen(false)
    const form = new FormData()
    form.append('file', file)
    try {
      const res = await fetch(`${API}/api/process`, { method: 'POST', body: form })
      if (!res.ok) throw new Error(await res.text())
      const run = await res.json()
      await refresh()
      setSelected(run)
    } finally {
      setRunning(false)
    }
  }

  async function runScenario(scenario: Scenario) {
    setRunning(true)
    setScenarioOpen(false)
    try {
      const res = await fetch(`${API}/api/scenarios/${scenario.id}/run`, { method: 'POST' })
      const run = await res.json()
      await refresh()
      setSelected(run)
    } finally {
      setRunning(false)
    }
  }

  async function resetData() {
    await fetch(`${API}/api/reset`, { method: 'POST' })
    await refresh()
    setSelected(null)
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
          <button onClick={resetData}><RefreshCw size={15} />Reset demo data</button>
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
              <button className="scenario-button" onClick={() => setScenarioOpen(!scenarioOpen)}>
                <Activity size={16} />Load test scenario<ChevronDown size={15} />
              </button>
              {scenarioOpen && <div className="scenario-menu">
                {scenarios.map(s => <button key={s.id} onClick={() => runScenario(s)}>
                  <span className="scenario-badge">{s.badge}</span>
                  <div><strong>{s.title}</strong><small>{s.subtitle}</small></div>
                  <ArrowUpRight size={15} />
                </button>)}
              </div>}
            </div>
            <button className="primary-button" onClick={() => fileRef.current?.click()}><Upload size={16} />Upload invoice</button>
            <input ref={fileRef} type="file" accept=".pdf,.png,.jpg,.jpeg" hidden onChange={e => e.target.files?.[0] && processFile(e.target.files[0])} />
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

            <section
              className={`upload-strip ${dropActive ? 'drop-active' : ''}`}
              onDragOver={e => { e.preventDefault(); setDropActive(true) }}
              onDragLeave={() => setDropActive(false)}
              onDrop={e => { e.preventDefault(); setDropActive(false); const f = e.dataTransfer.files[0]; if (f) processFile(f) }}
            >
              <div className="upload-icon"><FileText size={21} /></div>
              <div><strong>{running ? 'Processing invoice pipeline…' : 'Drop an invoice here or browse files'}</strong><span>PDF, PNG or JPG · OCR fallback enabled</span></div>
              <button onClick={() => fileRef.current?.click()}>Choose file</button>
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
                        <strong>${Number(run.extracted?.total_amount || 0).toLocaleString(undefined, { minimumFractionDigits: 2 })}</strong>
                        <span>{new Date(run.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}</span>
                      </div>
                      <DecisionBadge decision={run.decision} />
                    </button>
                  ))}
                  {filteredRuns.length === 0 && <div className="empty">No matching invoice runs.</div>}
                </div>
              </div>

              {selected ? <RunDetail run={selected} /> : <div className="detail-empty"><Gauge size={32} /><h3>Select an invoice run</h3><p>Review extraction, matching logic, and the deterministic decision trail.</p></div>}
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

function RunDetail({ run }: { run: Run }) {
  return (
    <aside className="detail-panel">
      <div className="detail-header">
        <div><span>RUN {run.run_id.slice(0, 8).toUpperCase()}</span><h2>{run.extracted?.invoice_number || 'Invoice'}</h2></div>
        <DecisionBadge decision={run.decision} />
      </div>

      <div className="pipeline">
        {run.stages?.map((stage, i) => (
          <div className="stage" key={stage.stage_key}>
            <div className={`stage-node ${stage.status.toLowerCase()}`}>{i === 3 ? <ShieldCheck size={14} /> : <CheckCircle2 size={14} />}</div>
            {i < run.stages.length - 1 && <div className="stage-line" />}
            <div><strong>{stage.title}</strong><span>{stage.duration_ms} ms</span></div>
          </div>
        ))}
      </div>

      <div className="decision-card">
        <span>Executive decision</span>
        <p>{run.executive_summary}</p>
      </div>

      <div className="detail-section">
        <h3>Extracted fields</h3>
        <div className="field-grid">
          <Field label="Vendor" value={run.extracted?.vendor_name || '—'} />
          <Field label="Invoice date" value={run.extracted?.invoice_date || '—'} />
          <Field label="PO reference" value={run.po_match?.matched_po?.po_number || run.extracted?.po_number || '—'} />
          <Field label="Confidence" value={`${Math.round((run.extracted?.overall_confidence || 0) * 100)}%`} />
        </div>
      </div>

      <div className="detail-section">
        <h3>Purchase order match</h3>
        {run.po_match?.matched_po ? (
          <div className="match-card">
            <div className="match-top">
              <strong>{run.po_match.matched_po.po_number}</strong>
              <span>{run.po_match.matched_po.match_type.replace(/_/g, ' ')} · {Math.round(run.po_match.matched_po.confidence * 100)}%</span>
            </div>
            <p>{run.po_match.matched_po.description}</p>
            <small>{run.po_match.reasoning}</small>
          </div>
        ) : (
          <div className="match-card no-match"><strong>No purchase order matched</strong><small>{run.po_match?.reasoning}</small></div>
        )}
      </div>

      <div className="detail-section">
        <h3>Validation rules</h3>
        <div className="rule-list">
          {run.validation_rules?.map(rule => (
            <div className="rule" key={rule.rule_id}>
              <div className={`rule-status ${rule.status.toLowerCase()}`}>{rule.status === 'PASS' ? <CheckCircle2 size={14} /> : rule.status === 'FAIL' ? <XCircle size={14} /> : <AlertTriangle size={14} />}</div>
              <div><strong>{rule.rule_name}</strong><span>{rule.message}</span></div>
              <small>{rule.actual_value}</small>
            </div>
          ))}
        </div>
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
