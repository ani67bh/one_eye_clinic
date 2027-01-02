import { useState, useRef, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import api from '../services/api'

interface ToolCall {
  server: string
  tool:   string
  args:   Record<string, unknown>
  result: string | null
}

interface InterruptData {
  action:  string
  summary: string
  details: Record<string, unknown>
}

interface Message {
  role:           'user' | 'assistant'
  text:           string
  tool_calls:     ToolCall[]
  interrupted?:   boolean
  interrupt_data?: InterruptData | null
}

// ── 4 server colours ──────────────────────────────────────────────────────────
const SERVER_COLOR: Record<string, string> = {
  'booking':         '#2563eb',   // blue
  'health-record':   '#16a34a',   // green
  'postgres-reader': '#7c3aed',   // purple
  'brave-search':    '#ea580c',   // orange
  unknown:           '#6b7280',
}

const SERVER_LABEL: Record<string, string> = {
  'booking':         '📅 Booking',
  'health-record':   '🏥 Health Record',
  'postgres-reader': '🗄️ Postgres',
  'brave-search':    '🔍 Brave Search',
  unknown:           '⚙️ Unknown',
}

// ── HiTL confirmation colours ─────────────────────────────────────────────────
const ACTION_STYLE: Record<string, { bg: string; border: string; badge: string }> = {
  book:       { bg: '#f0fdf4', border: '#bbf7d0', badge: '#16a34a' },
  cancel:     { bg: '#fef2f2', border: '#fecaca', badge: '#dc2626' },
  reschedule: { bg: '#fff7ed', border: '#fed7aa', badge: '#ea580c' },
  order_test: { bg: '#eff6ff', border: '#bfdbfe', badge: '#2563eb' },
}

const SESSION_ID = (() => {
  const key = 'mcp_session_id_v8'
  let id = sessionStorage.getItem(key)
  if (!id) { id = `mcp-${Date.now()}`; sessionStorage.setItem(key, id) }
  return id
})()

const SUGGESTIONS = [
  'Book Priya Sharma for tomorrow at 10am',
  'Order an HbA1c test for Arjun Mehta',
  'Show Rahul Nair appointments and get his lab results',
  'What is diabetic retinopathy?',
  'Check red flags for Arjun Mehta',
]

export default function MCPAgent() {
  const navigate = useNavigate()
  const [messages, setMessages]       = useState<Message[]>([])
  const [input, setInput]             = useState('')
  const [loading, setLoading]         = useState(false)
  const [activeTools, setActiveTools] = useState<ToolCall[]>([])
  const bottomRef    = useRef<HTMLDivElement>(null)
  const toolPanelRef = useRef<HTMLDivElement>(null)

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages])
  useEffect(() => {
    if (toolPanelRef.current) toolPanelRef.current.scrollTop = toolPanelRef.current.scrollHeight
  }, [messages])

  useEffect(() => {
    const saved = sessionStorage.getItem('mcp_messages_v8')
    if (saved) { try { setMessages(JSON.parse(saved)) } catch {} }
  }, [])

  useEffect(() => {
    if (messages.length > 0) sessionStorage.setItem('mcp_messages_v8', JSON.stringify(messages))
  }, [messages])

  async function send(text: string) {
    if (!text.trim() || loading) return
    setMessages(prev => [...prev, { role: 'user', text, tool_calls: [] }])
    setInput('')
    setLoading(true)
    setActiveTools([])
    try {
      const { data } = await api.post('/agent/chat', { message: text, session_id: SESSION_ID })
      setActiveTools(data.tool_calls || [])
      setMessages(prev => [...prev, {
        role:           'assistant',
        text:           data.reply,
        tool_calls:     data.tool_calls || [],
        interrupted:    data.interrupted,
        interrupt_data: data.interrupt_data,
      }])
    } catch {
      setMessages(prev => [...prev, { role: 'assistant', text: 'Error — check backend connection.', tool_calls: [] }])
    } finally {
      setLoading(false)
    }
  }

  async function handleConfirm(msgIndex: number, confirmed: boolean) {
    // Dismiss confirmation card immediately
    setMessages(prev => prev.map((m, i) =>
      i === msgIndex ? { ...m, interrupted: false, interrupt_data: null } : m
    ))
    setMessages(prev => [...prev, {
      role: 'user', text: confirmed ? '✅ Yes, confirm' : '❌ No, cancel', tool_calls: [],
    }])
    setLoading(true)
    try {
      const { data } = await api.post('/agent/confirm', { session_id: SESSION_ID, confirmed })
      setMessages(prev => [...prev, {
        role: 'assistant', text: data.reply, tool_calls: data.tool_calls || [],
        interrupted: data.interrupted, interrupt_data: data.interrupt_data,
      }])
    } catch {
      setMessages(prev => [...prev, { role: 'assistant', text: 'Error confirming action.', tool_calls: [] }])
    } finally {
      setLoading(false)
    }
  }

  const allToolCalls = messages.flatMap(m => m.tool_calls)

  return (
    <div style={{ display: 'flex', height: '100vh', fontFamily: 'system-ui, sans-serif', background: '#f8fafc' }}>

      {/* ── LEFT: Chat panel ── */}
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', borderRight: '1px solid #e2e8f0' }}>

        {/* Header */}
        <div style={{ background: '#1e40af', color: '#fff', padding: '14px 20px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div>
            <div style={{ fontWeight: 700, fontSize: 16 }}>One Eye Clinic — MCP Agent v8</div>
            <div style={{ fontSize: 11, opacity: 0.75, marginTop: 3, display: 'flex', gap: 10, flexWrap: 'wrap' }}>
              <span>📅 Booking</span>
              <span>🏥 Health Record</span>
              <span>🗄️ Postgres</span>
              <span>🔍 Brave Search</span>
            </div>
          </div>
          <button onClick={() => navigate('/staff')}
            style={{ background: 'rgba(255,255,255,0.15)', border: 'none', color: '#fff', padding: '6px 14px', borderRadius: 6, cursor: 'pointer', fontSize: 13 }}>
            ← Back
          </button>
        </div>

        {/* Messages */}
        <div style={{ flex: 1, overflowY: 'auto', padding: 20, display: 'flex', flexDirection: 'column', gap: 12 }}>
          {messages.length === 0 && (
            <div style={{ textAlign: 'center', marginTop: 40 }}>
              <div style={{ fontSize: 32, marginBottom: 12 }}>🤖</div>
              <div style={{ color: '#475569', fontSize: 15, marginBottom: 20 }}>
                Book appointments, order lab tests, search medical info, or look up patient data.
              </div>
            </div>
          )}

          {messages.map((m, i) => (
            <div key={i}>
              <div style={{ display: 'flex', justifyContent: m.role === 'user' ? 'flex-end' : 'flex-start' }}>
                <div style={{
                  maxWidth: '75%', padding: '10px 14px', borderRadius: 12, fontSize: 14, lineHeight: 1.6,
                  background: m.role === 'user' ? '#2563eb' : '#fff',
                  color: m.role === 'user' ? '#fff' : '#1e293b',
                  boxShadow: '0 1px 3px rgba(0,0,0,0.08)', whiteSpace: 'pre-wrap',
                }}>
                  {m.text}
                </div>
              </div>

              {/* HiTL confirmation card */}
              {m.interrupted && m.interrupt_data && (
                <div style={{ marginTop: 10, maxWidth: '75%' }}>
                  {(() => {
                    const action = m.interrupt_data.action as string
                    const style  = ACTION_STYLE[action] || ACTION_STYLE.book
                    return (
                      <div style={{ background: style.bg, border: `1px solid ${style.border}`, borderRadius: 10, padding: 16 }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
                          <span style={{ background: style.badge, color: '#fff', fontSize: 10, fontWeight: 700, padding: '2px 8px', borderRadius: 12, textTransform: 'uppercase' }}>
                            {action.replace('_', ' ')}
                          </span>
                          <span style={{ fontSize: 12, fontWeight: 600, color: '#1e293b' }}>Confirmation Required</span>
                        </div>
                        <p style={{ fontSize: 13, color: '#334155', margin: '0 0 12px', lineHeight: 1.5 }}>
                          {m.interrupt_data.summary}
                        </p>
                        <div style={{ display: 'flex', gap: 8 }}>
                          <button onClick={() => handleConfirm(i, true)}
                            style={{ background: style.badge, color: '#fff', border: 'none', padding: '7px 18px', borderRadius: 6, cursor: 'pointer', fontSize: 13, fontWeight: 600 }}>
                            ✓ Confirm
                          </button>
                          <button onClick={() => handleConfirm(i, false)}
                            style={{ background: '#fff', color: '#64748b', border: '1px solid #e2e8f0', padding: '7px 18px', borderRadius: 6, cursor: 'pointer', fontSize: 13 }}>
                            ✗ Cancel
                          </button>
                        </div>
                      </div>
                    )
                  })()}
                </div>
              )}
            </div>
          ))}

          {loading && (
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: '#64748b', fontSize: 13 }}>
              <span>⚙️ Agent working</span>
              {activeTools.length > 0 && <span style={{ color: '#2563eb' }}>· calling tools…</span>}
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Suggestion chips */}
        {!input && !loading && (
          <div style={{ padding: '8px 16px 0', display: 'flex', flexWrap: 'wrap', gap: 6, background: '#fff' }}>
            {SUGGESTIONS.map(s => (
              <button key={s} onClick={() => send(s)}
                style={{ background: '#eff6ff', border: '1px solid #bfdbfe', color: '#1d4ed8', padding: '5px 11px', borderRadius: 20, fontSize: 11, cursor: 'pointer', whiteSpace: 'nowrap' }}>
                {s}
              </button>
            ))}
          </div>
        )}

        {/* Input */}
        <div style={{ padding: '12px 16px', borderTop: '1px solid #e2e8f0', background: '#fff', display: 'flex', gap: 8 }}>
          <input
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={e => e.key === 'Enter' && send(input)}
            placeholder="Book, cancel, order lab tests, search medical info…"
            disabled={loading}
            style={{ flex: 1, padding: '10px 14px', border: '1px solid #cbd5e1', borderRadius: 8, fontSize: 14, outline: 'none' }}
          />
          <button onClick={() => send(input)} disabled={loading || !input.trim()}
            style={{ padding: '10px 20px', background: '#2563eb', color: '#fff', border: 'none', borderRadius: 8, cursor: 'pointer', fontSize: 14, fontWeight: 600 }}>
            {loading ? '…' : '▶'}
          </button>
        </div>
      </div>

      {/* ── RIGHT: MCP Tool Trace panel ── */}
      <div style={{ width: 400, display: 'flex', flexDirection: 'column', background: '#0f172a' }}>

        <div style={{ padding: '14px 16px', borderBottom: '1px solid #1e293b' }}>
          <div style={{ color: '#f1f5f9', fontWeight: 600, fontSize: 14 }}>🔧 MCP Tool Calls</div>
          <div style={{ color: '#64748b', fontSize: 11, marginTop: 2 }}>Live trace — 4 servers</div>
        </div>

        <div ref={toolPanelRef} style={{ flex: 1, overflowY: 'auto', padding: 12, display: 'flex', flexDirection: 'column', gap: 10 }}>
          {allToolCalls.length === 0 && (
            <div style={{ color: '#475569', fontSize: 12, textAlign: 'center', marginTop: 40 }}>
              Tool calls will appear here as the agent works.
            </div>
          )}
          {allToolCalls.map((tc, i) => {
            const color = SERVER_COLOR[tc.server] || '#6b7280'
            const label = SERVER_LABEL[tc.server] || tc.server
            return (
              <div key={i} style={{ background: '#1e293b', borderRadius: 8, padding: 12, borderLeft: `3px solid ${color}` }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 6 }}>
                  <span style={{ color, fontSize: 11, fontWeight: 700 }}>{label}</span>
                  <span style={{ color: '#94a3b8', fontSize: 11 }}>→ {tc.tool}</span>
                </div>
                <div style={{ fontFamily: 'monospace', fontSize: 11, color: '#cbd5e1', marginBottom: 6 }}>
                  {Object.entries(tc.args).map(([k, v]) => (
                    <div key={k}><span style={{ color: '#7dd3fc' }}>{k}</span>: <span style={{ color: '#fbbf24' }}>{String(v)}</span></div>
                  ))}
                </div>
                {tc.result && (
                  <div style={{ background: '#0f172a', borderRadius: 4, padding: '6px 8px', fontSize: 11, color: '#86efac', whiteSpace: 'pre-wrap', maxHeight: 120, overflowY: 'auto' }}>
                    {tc.result.slice(0, 300)}{tc.result.length > 300 ? '…' : ''}
                  </div>
                )}
              </div>
            )
          })}
        </div>

        {/* Server status dots — 4 servers */}
        <div style={{ padding: '10px 16px', borderTop: '1px solid #1e293b', display: 'flex', gap: 12, flexWrap: 'wrap' }}>
          {Object.entries(SERVER_LABEL).filter(([k]) => k !== 'unknown').map(([key, label]) => (
            <div key={key} style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
              <div style={{ width: 7, height: 7, borderRadius: '50%', background: SERVER_COLOR[key] }} />
              <span style={{ color: '#94a3b8', fontSize: 10 }}>{label}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
