import { useState, useRef, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import api from '../services/api'

interface ToolCall {
  server: string
  tool:   string
  args:   Record<string, unknown>
  result: string | null
}

interface Message {
  role:       'user' | 'assistant'
  text:       string
  tool_calls: ToolCall[]
}

const SERVER_COLOR: Record<string, string> = {
  'one-eye-clinic': '#2563eb',
  'city-care-lab':  '#16a34a',
  unknown:          '#6b7280',
}

const SERVER_LABEL: Record<string, string> = {
  'one-eye-clinic': '🏥 One Eye',
  'city-care-lab':  '🧪 City Care Lab',
  unknown:          '⚙️ Unknown',
}

const SESSION_ID = (() => {
  const key = 'mcp_session_id'
  let id = sessionStorage.getItem(key)
  if (!id) { id = `mcp-${Date.now()}`; sessionStorage.setItem(key, id) }
  return id
})()

const SUGGESTIONS = [
  'Book Priya Sharma for tomorrow at 10am',
  'Order an HbA1c test for Arjun Mehta',
  'Show Rahul Nair appointments and get his lab results',
  'What lab tests are available?',
  'Cancel Sunita Verma\'s appointment',
]

export default function MCPAgent() {
  const navigate = useNavigate()
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput]       = useState('')
  const [loading, setLoading]   = useState(false)
  const [activeTools, setActiveTools] = useState<ToolCall[]>([])
  const bottomRef    = useRef<HTMLDivElement>(null)
  const toolPanelRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  useEffect(() => {
    if (toolPanelRef.current)
      toolPanelRef.current.scrollTop = toolPanelRef.current.scrollHeight
  }, [messages])

  // Restore messages from sessionStorage on mount
  useEffect(() => {
    const saved = sessionStorage.getItem('mcp_messages')
    if (saved) {
      try { setMessages(JSON.parse(saved)) } catch {}
    }
  }, [])

  // Persist messages to sessionStorage on change
  useEffect(() => {
    if (messages.length > 0)
      sessionStorage.setItem('mcp_messages', JSON.stringify(messages))
  }, [messages])

  async function send(text: string) {
    if (!text.trim() || loading) return
    const userMsg: Message = { role: 'user', text, tool_calls: [] }
    setMessages(prev => [...prev, userMsg])
    setInput('')
    setLoading(true)
    setActiveTools([])

    try {
      const { data } = await api.post('/agent/chat', { message: text, session_id: SESSION_ID })
      const assistantMsg: Message = {
        role: 'assistant',
        text: data.reply,
        tool_calls: data.tool_calls || [],
      }
      setActiveTools(data.tool_calls || [])
      setMessages(prev => [...prev, assistantMsg])
    } catch {
      setMessages(prev => [...prev, { role: 'assistant', text: 'Error — check backend connection.', tool_calls: [] }])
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
            <div style={{ fontWeight: 700, fontSize: 16 }}>One Eye Clinic — MCP Agent</div>
            <div style={{ fontSize: 12, opacity: 0.8, marginTop: 2 }}>
              <span style={{ marginRight: 12 }}>🏥 one-eye-clinic</span>
              <span>🧪 city-care-lab</span>
            </div>
          </div>
          <button onClick={() => navigate('/staff')} style={{ background: 'rgba(255,255,255,0.15)', border: 'none', color: '#fff', padding: '6px 14px', borderRadius: 6, cursor: 'pointer', fontSize: 13 }}>
            ← Back
          </button>
        </div>

        {/* Messages */}
        <div style={{ flex: 1, overflowY: 'auto', padding: 20, display: 'flex', flexDirection: 'column', gap: 12 }}>
          {messages.length === 0 && (
            <div style={{ textAlign: 'center', marginTop: 40 }}>
              <div style={{ fontSize: 32, marginBottom: 12 }}>🤖</div>
              <div style={{ color: '#475569', fontSize: 15, marginBottom: 20 }}>
                Ask me to book appointments, order lab tests, or look up patient info.
              </div>
            </div>
          )}

          {messages.map((m, i) => (
            <div key={i} style={{ display: 'flex', justifyContent: m.role === 'user' ? 'flex-end' : 'flex-start' }}>
              <div style={{
                maxWidth: '75%', padding: '10px 14px', borderRadius: 12, fontSize: 14, lineHeight: 1.6,
                background: m.role === 'user' ? '#2563eb' : '#fff',
                color: m.role === 'user' ? '#fff' : '#1e293b',
                boxShadow: '0 1px 3px rgba(0,0,0,0.08)',
                whiteSpace: 'pre-wrap',
              }}>
                {m.text}
              </div>
            </div>
          ))}

          {loading && (
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, color: '#64748b', fontSize: 13 }}>
              <span>⚙️ Agent working</span>
              {activeTools.length > 0 && (
                <span style={{ color: '#2563eb' }}>· calling tools…</span>
              )}
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Suggestion chips — above input */}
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
            placeholder="Book, cancel, reschedule, order lab tests…"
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
      <div style={{ width: 380, display: 'flex', flexDirection: 'column', background: '#0f172a' }}>

        <div style={{ padding: '14px 16px', borderBottom: '1px solid #1e293b' }}>
          <div style={{ color: '#f1f5f9', fontWeight: 600, fontSize: 14 }}>🔧 MCP Tool Calls</div>
          <div style={{ color: '#64748b', fontSize: 11, marginTop: 2 }}>Live trace of server interactions</div>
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

        {/* Server status */}
        <div style={{ padding: '10px 16px', borderTop: '1px solid #1e293b', display: 'flex', gap: 16 }}>
          {Object.entries(SERVER_LABEL).filter(([k]) => k !== 'unknown').map(([key, label]) => (
            <div key={key} style={{ display: 'flex', alignItems: 'center', gap: 5 }}>
              <div style={{ width: 7, height: 7, borderRadius: '50%', background: SERVER_COLOR[key] }} />
              <span style={{ color: '#94a3b8', fontSize: 11 }}>{label}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
