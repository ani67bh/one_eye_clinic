import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import api from '../services/api'

// ── Types ─────────────────────────────────────────────────────────────────────

interface TraceRecord {
  name:          string
  session_id:    string
  component:     string
  label:         string
  input_tokens:  number
  output_tokens: number
  total_tokens:  number
  cost_usd:      number
  latency_ms:    number
  timestamp:     string
}

interface CostSummary {
  total_cost_usd: number
  total_calls:    number
  total_tokens:   number
  by_component:   Record<string, { cost: number; tokens: number; calls: number }>
  by_label:       Record<string, { cost: number; tokens: number; calls: number }>
  recent:         TraceRecord[]
}

interface EvalResult {
  suite:   string
  passed:  number
  total:   number
  metric:  string
  score:   number
}

// ── Sub-components ────────────────────────────────────────────────────────────

function StatCard({ label, value, sub, color = '#1e293b' }: {
  label: string; value: string | number; sub?: string; color?: string
}) {
  return (
    <div style={{ background: '#fff', borderRadius: 10, padding: '16px 20px', flex: 1, minWidth: 140,
      boxShadow: '0 1px 4px rgba(0,0,0,.07)' }}>
      <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', letterSpacing: '.05em' }}>{label}</div>
      <div style={{ fontSize: 26, fontWeight: 700, color, margin: '4px 0' }}>{value}</div>
      {sub && <div style={{ fontSize: 12, color: '#94a3b8' }}>{sub}</div>}
    </div>
  )
}

function SectionTitle({ children }: { children: React.ReactNode }) {
  return (
    <h2 style={{ fontSize: 15, fontWeight: 600, margin: '0 0 12px',
      paddingBottom: 8, borderBottom: '2px solid #e2e8f0' }}>{children}</h2>
  )
}

// ── Main Dashboard ────────────────────────────────────────────────────────────

export default function EvalDashboard() {
  const { logout } = useAuth()
  const navigate   = useNavigate()

  const [costs,   setCosts]   = useState<CostSummary | null>(null)
  const [evals,   setEvals]   = useState<EvalResult[]>([])
  const [traces,  setTraces]  = useState<TraceRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [tab,     setTab]     = useState<'overview' | 'traces' | 'evals' | 'costs'>('overview')

  useEffect(() => {
    Promise.all([
      api.get('/evals/costs').then(r => setCosts(r.data)).catch(() => {}),
      api.get('/evals/results').then(r => setEvals(r.data)).catch(() => {}),
      api.get('/evals/traces').then(r => setTraces(r.data)).catch(() => {}),
    ]).finally(() => setLoading(false))
  }, [])

  const tabStyle = (active: boolean) => ({
    padding: '8px 18px', border: 'none', background: 'none', cursor: 'pointer',
    fontWeight: active ? 600 : 400, fontSize: 14,
    borderBottom: active ? '2px solid #7c3aed' : '2px solid transparent',
    color: active ? '#7c3aed' : '#64748b',
  })

  const totalCost   = costs?.total_cost_usd ?? 0
  const totalTokens = costs?.total_tokens   ?? 0
  const totalCalls  = costs?.total_calls    ?? 0
  const passedEvals = evals.reduce((a, e) => a + e.passed, 0)
  const totalEvals  = evals.reduce((a, e) => a + e.total,  0)

  return (
    <div style={{ display: 'flex', flexDirection: 'column', minHeight: '100vh', background: '#f1f5f9',
      fontFamily: 'system-ui, sans-serif' }}>

      {/* Header */}
      <div style={{ background: 'linear-gradient(135deg, #7c3aed, #2563eb)', color: '#fff',
        padding: '14px 24px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div>
          <div style={{ fontWeight: 700, fontSize: 17 }}>LLMOps Dashboard</div>
          <div style={{ fontSize: 12, opacity: .8 }}>Traces · Evals · Costs · Safety — One Eye Clinic v5</div>
        </div>
        <div style={{ display: 'flex', gap: 10 }}>
          <button onClick={() => navigate('/staff')}
            style={{ fontSize: 13, padding: '5px 14px', background: 'rgba(255,255,255,.15)',
              border: '1px solid rgba(255,255,255,.3)', color: '#fff', borderRadius: 4, cursor: 'pointer' }}>
            ← Back
          </button>
          <button onClick={() => { logout(); navigate('/login') }}
            style={{ fontSize: 13, padding: '5px 14px', background: 'transparent',
              border: '1px solid rgba(255,255,255,.3)', color: '#fff', borderRadius: 4, cursor: 'pointer' }}>
            Logout
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div style={{ background: '#fff', borderBottom: '1px solid #e2e8f0', padding: '0 24px', display: 'flex' }}>
        {(['overview','traces','evals','costs'] as const).map(t => (
          <button key={t} style={tabStyle(tab === t)} onClick={() => setTab(t)}>
            {t.charAt(0).toUpperCase() + t.slice(1)}
          </button>
        ))}
      </div>

      <div style={{ padding: 24 }}>
        {loading && (
          <p style={{ color: '#94a3b8', textAlign: 'center', marginTop: 40 }}>Loading dashboard data…</p>
        )}

        {/* ── OVERVIEW TAB ─────────────────────────────────────────────── */}
        {!loading && tab === 'overview' && (
          <>
            {/* Top stats */}
            <div style={{ display: 'flex', gap: 16, marginBottom: 24, flexWrap: 'wrap' }}>
              <StatCard label="Total LLM Calls" value={totalCalls} sub="since server start" />
              <StatCard label="Total Tokens"    value={totalTokens.toLocaleString()} sub="input + output" />
              <StatCard label="Total Cost"      value={`$${totalCost.toFixed(5)}`} sub="USD (estimated)" color="#7c3aed" />
              <StatCard label="Evals Passed"    value={`${passedEvals}/${totalEvals}`}
                sub="across all suites"
                color={passedEvals === totalEvals ? '#16a34a' : '#dc2626'} />
              <StatCard label="Active Traces"   value={traces.length} sub="in memory" />
            </div>

            {/* Eval summary */}
            {evals.length > 0 && (
              <div style={{ marginBottom: 24 }}>
                <SectionTitle>Evaluation Summary</SectionTitle>
                <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
                  {evals.map((e, i) => {
                    const pct = e.total > 0 ? e.passed / e.total : 0
                    const col = pct === 1 ? '#16a34a' : pct >= 0.8 ? '#d97706' : '#dc2626'
                    return (
                      <div key={i} style={{ background: '#fff', borderRadius: 8, padding: '12px 16px',
                        flex: 1, minWidth: 160, boxShadow: '0 1px 3px rgba(0,0,0,.06)',
                        borderLeft: `4px solid ${col}` }}>
                        <div style={{ fontSize: 12, color: '#64748b', marginBottom: 4 }}>{e.suite}</div>
                        <div style={{ fontSize: 20, fontWeight: 700, color: col }}>{e.passed}/{e.total}</div>
                        <div style={{ fontSize: 12, color: '#94a3b8' }}>
                          {e.metric}: {(e.score * 100).toFixed(1)}%
                        </div>
                      </div>
                    )
                  })}
                </div>
              </div>
            )}

            {/* Cost by component */}
            {costs?.by_component && Object.keys(costs.by_component).length > 0 && (
              <div>
                <SectionTitle>Cost by Component</SectionTitle>
                <table style={{ width: '100%', borderCollapse: 'collapse', background: '#fff',
                  borderRadius: 8, overflow: 'hidden', boxShadow: '0 1px 3px rgba(0,0,0,.06)' }}>
                  <thead>
                    <tr style={{ background: '#f8fafc' }}>
                      {['Component','Calls','Tokens','Cost (USD)'].map(h => (
                        <th key={h} style={{ padding: '10px 16px', textAlign: 'left', fontSize: 11,
                          textTransform: 'uppercase', color: '#64748b' }}>{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(costs.by_component).map(([comp, data]) => (
                      <tr key={comp} style={{ borderTop: '1px solid #f1f5f9' }}>
                        <td style={{ padding: '9px 16px', fontSize: 13 }}>{comp}</td>
                        <td style={{ padding: '9px 16px', fontSize: 13 }}>{data.calls}</td>
                        <td style={{ padding: '9px 16px', fontSize: 13 }}>{data.tokens.toLocaleString()}</td>
                        <td style={{ padding: '9px 16px', fontSize: 13, color: '#7c3aed', fontWeight: 600 }}>
                          ${data.cost.toFixed(6)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {!costs && !evals.length && (
              <div style={{ background: '#fff', border: '1px solid #e2e8f0', borderRadius: 8,
                padding: 24, textAlign: 'center', color: '#64748b' }}>
                <p style={{ fontSize: 15, marginBottom: 8 }}>No data yet.</p>
                <p style={{ fontSize: 13 }}>
                  Run the eval suite: <code>venv/bin/python evals/eval_suite.py</code>
                  <br />or use the Booking Assistant to generate traces.
                </p>
              </div>
            )}
          </>
        )}

        {/* ── TRACES TAB ───────────────────────────────────────────────── */}
        {!loading && tab === 'traces' && (
          <>
            <SectionTitle>Recent LLM Traces ({traces.length})</SectionTitle>
            {traces.length === 0 ? (
              <p style={{ color: '#94a3b8', fontSize: 14 }}>No traces yet. Use the Booking Assistant to generate some.</p>
            ) : (
              <table style={{ width: '100%', borderCollapse: 'collapse', background: '#fff',
                borderRadius: 8, overflow: 'hidden', boxShadow: '0 1px 3px rgba(0,0,0,.06)' }}>
                <thead>
                  <tr style={{ background: '#f8fafc' }}>
                    {['Timestamp','Component','Label','Tokens','Cost','Latency'].map(h => (
                      <th key={h} style={{ padding: '10px 14px', textAlign: 'left', fontSize: 11,
                        textTransform: 'uppercase', color: '#64748b' }}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {[...traces].reverse().map((t, i) => (
                    <tr key={i} style={{ borderTop: '1px solid #f1f5f9' }}>
                      <td style={{ padding: '8px 14px', fontSize: 12, color: '#94a3b8' }}>
                        {t.timestamp ? new Date(t.timestamp).toLocaleTimeString() : '-'}
                      </td>
                      <td style={{ padding: '8px 14px', fontSize: 13 }}>
                        <span style={{ background: '#ede9fe', color: '#5b21b6', borderRadius: 4,
                          padding: '2px 8px', fontSize: 11, fontWeight: 600 }}>
                          {t.component}
                        </span>
                      </td>
                      <td style={{ padding: '8px 14px', fontSize: 13 }}>{t.label}</td>
                      <td style={{ padding: '8px 14px', fontSize: 13 }}>{t.total_tokens}</td>
                      <td style={{ padding: '8px 14px', fontSize: 13, color: '#7c3aed' }}>
                        ${t.cost_usd.toFixed(6)}
                      </td>
                      <td style={{ padding: '8px 14px', fontSize: 13, color: '#64748b' }}>
                        {t.latency_ms}ms
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </>
        )}

        {/* ── EVALS TAB ────────────────────────────────────────────────── */}
        {!loading && tab === 'evals' && (
          <>
            <SectionTitle>Eval Results</SectionTitle>
            {evals.length === 0 ? (
              <div style={{ background: '#fff', border: '1px solid #e2e8f0', borderRadius: 8,
                padding: 24, color: '#64748b', fontSize: 14 }}>
                No eval results yet.
                <br /><br />
                Run: <code style={{ background: '#f1f5f9', padding: '2px 8px', borderRadius: 4 }}>
                  cd v5/backend && venv/bin/python evals/eval_suite.py
                </code>
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                {evals.map((e, i) => {
                  const pct = e.total > 0 ? e.passed / e.total : 0
                  const col = pct === 1 ? '#16a34a' : pct >= 0.8 ? '#d97706' : '#dc2626'
                  return (
                    <div key={i} style={{ background: '#fff', borderRadius: 8, padding: '14px 18px',
                      boxShadow: '0 1px 3px rgba(0,0,0,.06)', display: 'flex',
                      justifyContent: 'space-between', alignItems: 'center' }}>
                      <div>
                        <div style={{ fontWeight: 600, fontSize: 14 }}>{e.suite}</div>
                        <div style={{ fontSize: 12, color: '#64748b', marginTop: 2 }}>
                          {e.metric}: {(e.score * 100).toFixed(1)}%
                        </div>
                      </div>
                      <div style={{ textAlign: 'right' }}>
                        <div style={{ fontSize: 22, fontWeight: 700, color: col }}>{e.passed}/{e.total}</div>
                        <div style={{ fontSize: 11, color: '#94a3b8' }}>passed</div>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </>
        )}

        {/* ── COSTS TAB ────────────────────────────────────────────────── */}
        {!loading && tab === 'costs' && (
          <>
            <div style={{ display: 'flex', gap: 16, marginBottom: 24, flexWrap: 'wrap' }}>
              <StatCard label="Total Cost"   value={`$${totalCost.toFixed(5)}`}   color="#7c3aed" />
              <StatCard label="Total Calls"  value={totalCalls}  sub="LLM calls"  />
              <StatCard label="Total Tokens" value={totalTokens.toLocaleString()} />
              <StatCard label="Avg per Call" value={totalCalls > 0 ? `$${(totalCost/totalCalls).toFixed(6)}` : '-'} />
            </div>

            {costs?.by_label && Object.keys(costs.by_label).length > 0 && (
              <>
                <SectionTitle>Cost by Intent / Route</SectionTitle>
                <table style={{ width: '100%', borderCollapse: 'collapse', background: '#fff',
                  borderRadius: 8, overflow: 'hidden', boxShadow: '0 1px 3px rgba(0,0,0,.06)',
                  marginBottom: 24 }}>
                  <thead>
                    <tr style={{ background: '#f8fafc' }}>
                      {['Label','Calls','Tokens','Cost (USD)'].map(h => (
                        <th key={h} style={{ padding: '10px 16px', textAlign: 'left', fontSize: 11,
                          textTransform: 'uppercase', color: '#64748b' }}>{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {Object.entries(costs.by_label)
                      .sort(([,a],[,b]) => b.cost - a.cost)
                      .map(([label, data]) => (
                        <tr key={label} style={{ borderTop: '1px solid #f1f5f9' }}>
                          <td style={{ padding: '9px 16px', fontSize: 13, fontWeight: 500 }}>{label}</td>
                          <td style={{ padding: '9px 16px', fontSize: 13 }}>{data.calls}</td>
                          <td style={{ padding: '9px 16px', fontSize: 13 }}>{data.tokens.toLocaleString()}</td>
                          <td style={{ padding: '9px 16px', fontSize: 13, color: '#7c3aed', fontWeight: 600 }}>
                            ${data.cost.toFixed(6)}
                          </td>
                        </tr>
                      ))
                    }
                  </tbody>
                </table>
              </>
            )}

            {!costs && (
              <p style={{ color: '#94a3b8', fontSize: 14 }}>
                No cost data yet. Use the Booking Assistant or run the eval suite.
              </p>
            )}
          </>
        )}
      </div>
    </div>
  )
}
