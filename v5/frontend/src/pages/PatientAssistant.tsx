import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import api from '../services/api'

interface Citation { id: number; source: string; text: string }
interface Message { role: 'user' | 'bot'; text: string; sources?: string[]; citations?: Citation[]; route?: string }

const SUGGESTIONS = [
  'Which patient needs immediate attention?',
  'Who had cataract surgery?',
  'Which patients have diabetes?',
  'What is the cancellation policy?',
  'Who has a family history of glaucoma?',
  'What medicines were prescribed?',
]

export default function PatientAssistant() {
  const { logout, role } = useAuth()
  const navigate = useNavigate()
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [expandedCitations, setExpandedCitations] = useState<Record<number, boolean>>({})

  function handleLogout() { logout(); navigate('/login') }
  function backToDashboard() {
    navigate(role === 'doctor' ? '/doctor' : '/staff')
  }

  async function send(question?: string) {
    const q = (question ?? input).trim()
    if (!q || loading) return
    setInput('')
    setLoading(true)
    setMessages(prev => [...prev, { role: 'user', text: q }])
    try {
      const { data } = await api.post('/rag/ask', { question: q })
      setMessages(prev => [...prev, { role: 'bot', text: data.answer, sources: data.sources, citations: data.citations, route: data.route }])
    } catch {
      setMessages(prev => [...prev, { role: 'bot', text: 'Could not get a response. Check that the backend is running.' }])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100vh', background: '#f1f5f9', fontFamily: 'system-ui, sans-serif' }}>

      {/* Header */}
      <div style={{ background: '#1d4ed8', color: '#fff', padding: '14px 24px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div>
          <div style={{ fontWeight: 600, fontSize: 16 }}>Patient Assistant</div>
          <div style={{ fontSize: 12, opacity: 0.8 }}>Ask anything about patients, appointments or clinic policies</div>
        </div>
        <div style={{ display: 'flex', gap: 10 }}>
          <button onClick={backToDashboard} style={{ fontSize: 13, padding: '5px 14px', background: 'rgba(255,255,255,0.15)', border: '1px solid rgba(255,255,255,0.3)', color: '#fff', borderRadius: 4, cursor: 'pointer' }}>
            ← Back
          </button>
          <button onClick={handleLogout} style={{ fontSize: 13, padding: '5px 14px', background: 'transparent', border: '1px solid rgba(255,255,255,0.3)', color: '#fff', borderRadius: 4, cursor: 'pointer' }}>
            Logout
          </button>
        </div>
      </div>

      {/* Chat messages */}
      <div style={{ flex: 1, overflowY: 'auto', padding: 24, display: 'flex', flexDirection: 'column', gap: 14 }}>
        {messages.length === 0 && (
          <p style={{ color: '#94a3b8', fontSize: 14, textAlign: 'center', marginTop: 40 }}>
            Click a suggestion or type a question below.
          </p>
        )}
        {messages.map((m, i) => (
          <div key={i} style={{ display: 'flex', flexDirection: 'column', alignItems: m.role === 'user' ? 'flex-end' : 'flex-start', maxWidth: '75%', alignSelf: m.role === 'user' ? 'flex-end' : 'flex-start' }}>
            <div style={{
              padding: '10px 16px',
              borderRadius: 16,
              fontSize: 14,
              lineHeight: 1.6,
              whiteSpace: 'pre-wrap',
              background: m.role === 'user' ? '#1d4ed8' : '#fff',
              color: m.role === 'user' ? '#fff' : '#1e293b',
              borderBottomRightRadius: m.role === 'user' ? 4 : 16,
              borderBottomLeftRadius: m.role === 'bot' ? 4 : 16,
              boxShadow: m.role === 'bot' ? '0 1px 3px rgba(0,0,0,0.08)' : 'none',
            }}>
              {m.text}
            </div>
            {m.route && (
              <div style={{ fontSize: 11, color: '#94a3b8', marginTop: 4, paddingLeft: 4 }}>
                <span style={{
                  background: m.route === 'patient' ? '#eff6ff' : m.route === 'policy' ? '#f0fdf4' : m.route === 'medical' ? '#fff7ed' : '#f8fafc',
                  border: `1px solid ${m.route === 'patient' ? '#bfdbfe' : m.route === 'policy' ? '#bbf7d0' : m.route === 'medical' ? '#fed7aa' : '#e2e8f0'}`,
                  borderRadius: 10, padding: '1px 8px', fontSize: 11,
                  color: m.route === 'patient' ? '#1d4ed8' : m.route === 'policy' ? '#15803d' : m.route === 'medical' ? '#c2410c' : '#64748b',
                }}>
                  {m.route} route
                </span>
              </div>
            )}
            {m.citations && m.citations.length > 0 && (
              <div style={{ marginTop: 6, paddingLeft: 4, maxWidth: '100%' }}>
                <button
                  onClick={() => setExpandedCitations(prev => ({ ...prev, [i]: !prev[i] }))}
                  style={{ fontSize: 12, color: '#64748b', background: 'none', border: 'none', cursor: 'pointer', padding: 0 }}
                >
                  {expandedCitations[i] ? '▾ Hide sources' : `▸ View ${m.citations.length} source${m.citations.length > 1 ? 's' : ''}`}
                </button>
                {expandedCitations[i] && (
                  <div style={{ marginTop: 6, display: 'flex', flexDirection: 'column', gap: 6 }}>
                    {m.citations.map(c => (
                      <div key={c.id} style={{ background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 8, padding: '8px 12px' }}>
                        <div style={{ fontSize: 11, fontWeight: 600, color: '#1d4ed8', marginBottom: 4 }}>
                          [{c.id}] {c.source}
                        </div>
                        <div style={{ fontSize: 12, color: '#475569', lineHeight: 1.5 }}>{c.text}</div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>
        ))}
        {loading && (
          <div style={{ alignSelf: 'flex-start' }}>
            <div style={{ background: '#fff', padding: '12px 16px', borderRadius: 16, borderBottomLeftRadius: 4, fontSize: 14, color: '#94a3b8', boxShadow: '0 1px 3px rgba(0,0,0,0.08)' }}>
              Thinking…
            </div>
          </div>
        )}
      </div>

      {/* Suggestions */}
      <div style={{ background: '#fff', borderTop: '1px solid #e2e8f0', padding: '10px 24px', display: 'flex', flexWrap: 'wrap', gap: 8 }}>
        {SUGGESTIONS.map((s, i) => (
          <button key={i} onClick={() => send(s)} disabled={loading} style={{ background: '#fff', border: '1px solid #bfdbfe', color: '#1d4ed8', borderRadius: 20, padding: '5px 14px', fontSize: 13, cursor: 'pointer', whiteSpace: 'nowrap' }}>
            {s}
          </button>
        ))}
      </div>

      {/* Input */}
      <div style={{ background: '#fff', borderTop: '1px solid #e2e8f0', padding: '12px 24px', display: 'flex', gap: 10 }}>
        <input
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && send()}
          placeholder="Ask a question…"
          disabled={loading}
          style={{ flex: 1, border: '1px solid #cbd5e1', borderRadius: 24, padding: '10px 18px', fontSize: 14, outline: 'none' }}
        />
        <button onClick={() => send()} disabled={loading || !input.trim()} style={{ background: '#1d4ed8', color: '#fff', border: 'none', borderRadius: '50%', width: 42, height: 42, fontSize: 18, cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
          &#9658;
        </button>
      </div>
    </div>
  )
}
