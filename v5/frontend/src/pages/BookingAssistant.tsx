import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import api from '../services/api'

interface Message {
  role: 'user' | 'bot'
  text: string
  interrupted?: boolean
  interruptData?: InterruptData
}

interface InterruptData {
  action: 'book' | 'cancel' | 'reschedule'
  summary: string
  details: Record<string, string | number>
}

const SESSION_ID = () => `session_${Date.now()}_${Math.random().toString(36).slice(2)}`
const SS_SESSION_KEY  = 'booking_session_id'
const SS_MESSAGES_KEY = 'booking_messages'

const SUGGESTIONS = [
  'Book an appointment for Priya Sharma',
  'Cancel Arjun Mehta\'s appointment',
  'Reschedule Sunita Verma\'s appointment',
  'What slots are available tomorrow?',
  'Show Rahul Nair\'s appointments',
]

const ACTION_COLORS: Record<string, { bg: string; border: string; text: string; badge: string }> = {
  book:        { bg: '#f0fdf4', border: '#bbf7d0', text: '#14532d', badge: '#16a34a' },
  cancel:      { bg: '#fef2f2', border: '#fca5a5', text: '#7f1d1d', badge: '#dc2626' },
  reschedule:  { bg: '#fff7ed', border: '#fed7aa', text: '#7c2d12', badge: '#ea580c' },
}

export default function BookingAssistant() {
  const { logout } = useAuth()
  const navigate = useNavigate()

  const [sessionId] = useState<string>(() =>
    sessionStorage.getItem(SS_SESSION_KEY) || SESSION_ID()
  )

  const [messages, setMessages] = useState<Message[]>(() => {
    try {
      const saved = sessionStorage.getItem(SS_MESSAGES_KEY)
      return saved ? JSON.parse(saved) : []
    } catch { return [] }
  })

  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)

  useEffect(() => { sessionStorage.setItem(SS_SESSION_KEY, sessionId) }, [sessionId])
  useEffect(() => { sessionStorage.setItem(SS_MESSAGES_KEY, JSON.stringify(messages)) }, [messages])

  function handleLogout() { logout(); navigate('/login') }

  async function send(question?: string) {
    const q = (question ?? input).trim()
    if (!q || loading) return
    setInput('')
    setLoading(true)
    setMessages(prev => [...prev, { role: 'user', text: q }])
    try {
      const { data } = await api.post('/booking-agent/chat', { message: q, session_id: sessionId })
      setMessages(prev => [...prev, {
        role: 'bot',
        text: data.reply,
        interrupted: data.interrupted,
        interruptData: data.interrupt_data,
      }])
    } catch {
      setMessages(prev => [...prev, { role: 'bot', text: 'Could not reach the booking agent. Check that the backend is running.' }])
    } finally {
      setLoading(false)
    }
  }

  async function handleConfirm(confirmed: boolean) {
    setLoading(true)
    setMessages(prev => prev.map((m, i) =>
      i === prev.length - 1 ? { ...m, interrupted: false } : m
    ))
    setMessages(prev => [...prev, { role: 'user', text: confirmed ? '✅ Yes, confirm' : '❌ No, cancel' }])
    try {
      const { data } = await api.post('/booking-agent/confirm', { session_id: sessionId, confirmed })
      setMessages(prev => [...prev, {
        role: 'bot',
        text: data.reply,
        interrupted: data.interrupted,
        interruptData: data.interrupt_data,
      }])
    } catch {
      setMessages(prev => [...prev, { role: 'bot', text: 'Error processing confirmation.' }])
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100vh', background: '#f1f5f9', fontFamily: 'system-ui, sans-serif' }}>

      {/* Header */}
      <div style={{ background: '#7c3aed', color: '#fff', padding: '14px 24px', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div>
          <div style={{ fontWeight: 600, fontSize: 16 }}>Booking Assistant</div>
          <div style={{ fontSize: 12, opacity: 0.8 }}>Book, cancel or reschedule appointments by chat</div>
        </div>
        <div style={{ display: 'flex', gap: 10 }}>
          <button onClick={() => navigate('/staff')} style={{ fontSize: 13, padding: '5px 14px', background: 'rgba(255,255,255,0.15)', border: '1px solid rgba(255,255,255,0.3)', color: '#fff', borderRadius: 4, cursor: 'pointer' }}>
            ← Back
          </button>
          <button onClick={handleLogout} style={{ fontSize: 13, padding: '5px 14px', background: 'transparent', border: '1px solid rgba(255,255,255,0.3)', color: '#fff', borderRadius: 4, cursor: 'pointer' }}>
            Logout
          </button>
        </div>
      </div>

      {/* Messages */}
      <div style={{ flex: 1, overflowY: 'auto', padding: 24, display: 'flex', flexDirection: 'column', gap: 14 }}>
        {messages.length === 0 && (
          <p style={{ color: '#94a3b8', fontSize: 14, textAlign: 'center', marginTop: 40 }}>
            Click a suggestion or describe what you'd like to do.
          </p>
        )}

        {messages.map((m, i) => (
          <div key={i} style={{ display: 'flex', flexDirection: 'column', alignItems: m.role === 'user' ? 'flex-end' : 'flex-start', maxWidth: '78%', alignSelf: m.role === 'user' ? 'flex-end' : 'flex-start' }}>
            <div style={{
              padding: '10px 16px',
              borderRadius: 16,
              fontSize: 14,
              lineHeight: 1.6,
              whiteSpace: 'pre-wrap',
              background: m.role === 'user' ? '#7c3aed' : '#fff',
              color: m.role === 'user' ? '#fff' : '#1e293b',
              borderBottomRightRadius: m.role === 'user' ? 4 : 16,
              borderBottomLeftRadius: m.role === 'bot' ? 4 : 16,
              boxShadow: m.role === 'bot' ? '0 1px 3px rgba(0,0,0,0.08)' : 'none',
            }}>
              {m.text}
            </div>

            {/* Confirmation card */}
            {m.interrupted && m.interruptData && (() => {
              const colors = ACTION_COLORS[m.interruptData.action] ?? ACTION_COLORS.book
              return (
                <div style={{ marginTop: 10, background: colors.bg, border: `1px solid ${colors.border}`, borderRadius: 10, padding: 16, maxWidth: 400 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 10 }}>
                    <span style={{ background: colors.badge, color: '#fff', fontSize: 11, fontWeight: 700, padding: '2px 10px', borderRadius: 20, textTransform: 'uppercase' }}>
                      {m.interruptData.action}
                    </span>
                    <span style={{ fontSize: 13, color: colors.text, fontWeight: 600 }}>Confirmation Required</span>
                  </div>
                  <p style={{ fontSize: 14, color: colors.text, margin: '0 0 14px', lineHeight: 1.5 }}>
                    {m.interruptData.summary}
                  </p>
                  <div style={{ display: 'flex', gap: 8 }}>
                    <button
                      onClick={() => handleConfirm(true)}
                      disabled={loading}
                      style={{ flex: 1, padding: '8px 0', background: colors.badge, color: '#fff', border: 'none', borderRadius: 6, fontWeight: 600, fontSize: 14, cursor: 'pointer' }}
                    >
                      ✓ Confirm
                    </button>
                    <button
                      onClick={() => handleConfirm(false)}
                      disabled={loading}
                      style={{ flex: 1, padding: '8px 0', background: '#fff', color: '#64748b', border: '1px solid #e2e8f0', borderRadius: 6, fontWeight: 600, fontSize: 14, cursor: 'pointer' }}
                    >
                      ✗ Cancel
                    </button>
                  </div>
                </div>
              )
            })()}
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
          <button key={i} onClick={() => send(s)} disabled={loading} style={{ background: '#fff', border: '1px solid #ddd6fe', color: '#7c3aed', borderRadius: 20, padding: '5px 14px', fontSize: 13, cursor: 'pointer', whiteSpace: 'nowrap' }}>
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
          placeholder="Describe what you'd like to book, cancel or reschedule…"
          disabled={loading}
          style={{ flex: 1, border: '1px solid #cbd5e1', borderRadius: 24, padding: '10px 18px', fontSize: 14, outline: 'none' }}
        />
        <button onClick={() => send()} disabled={loading || !input.trim()} style={{ background: '#7c3aed', color: '#fff', border: 'none', borderRadius: '50%', width: 42, height: 42, fontSize: 18, cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
          &#9658;
        </button>
      </div>
    </div>
  )
}
