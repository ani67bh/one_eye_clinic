import { useAuth } from '../context/AuthContext'
import { useNavigate } from 'react-router-dom'
import { useEffect, useState } from 'react'
import api from '../services/api'

interface Appointment {
  id: number
  patient:    { full_name: string }
  doctor:     { full_name: string }
  slot_date:  string
  start_time: string
  status:     string
  ai_summary: string | null
}

const STATUS_COLOR: Record<string, string> = {
  scheduled:   '#2563eb',
  rescheduled: '#d97706',
  cancelled:   '#dc2626',
  completed:   '#16a34a',
}

export default function StaffDashboard() {
  const { fullName, logout } = useAuth()
  const navigate = useNavigate()
  const [appointments, setAppointments] = useState<Appointment[]>([])

  useEffect(() => {
    api.get('/appointments').then(r => setAppointments(r.data)).catch(() => {})
  }, [])

  function handleLogout() { logout(); navigate('/login') }

  const cards = [
    {
      icon: '🤖',
      title: 'MCP Agent',
      desc: 'Book, cancel, reschedule and order lab tests via the unified MCP agent.',
      color: '#1e40af',
      bg: '#eff6ff',
      border: '#bfdbfe',
      action: () => navigate('/mcp-agent'),
      label: 'Open Agent',
    },
    {
      icon: '🧪',
      title: 'Lab Results',
      desc: 'View City Care Lab test results for any patient.',
      color: '#166534',
      bg: '#f0fdf4',
      border: '#bbf7d0',
      action: () => navigate('/lab-results'),
      label: 'View Results',
    },
  ]

  return (
    <div style={{ maxWidth: 800, margin: '0 auto', padding: 32, fontFamily: 'system-ui, sans-serif' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 32 }}>
        <div>
          <h2 style={{ margin: 0, fontSize: 24 }}>One Eye Clinic</h2>
          <p style={{ margin: '4px 0 0', color: '#64748b', fontSize: 14 }}>
            v8 — Domain MCP + HiTL · {fullName}
          </p>
        </div>
        <button onClick={handleLogout}
          style={{ padding: '8px 16px', border: '1px solid #e2e8f0', borderRadius: 6, cursor: 'pointer', background: '#fff', fontSize: 13 }}>
          Logout
        </button>
      </div>

      <div style={{ background: '#fff', border: '1px solid #e2e8f0', borderRadius: 10, padding: '14px 18px', marginBottom: 24, fontSize: 13, color: '#475569' }}>
        <strong>What's new in v6:</strong> Two MCP servers (One Eye Clinic + City Care Lab) are connected to a unified LangGraph ReAct agent.
        Type a single message to book an appointment <em>and</em> order a lab test simultaneously.
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20 }}>
        {cards.map(card => (
          <div key={card.title} style={{ background: card.bg, border: `1px solid ${card.border}`, borderRadius: 12, padding: 24 }}>
            <div style={{ fontSize: 36, marginBottom: 12 }}>{card.icon}</div>
            <h3 style={{ margin: '0 0 8px', color: card.color, fontSize: 18 }}>{card.title}</h3>
            <p style={{ margin: '0 0 20px', color: '#475569', fontSize: 13, lineHeight: 1.6 }}>{card.desc}</p>
            <button onClick={card.action}
              style={{ background: card.color, color: '#fff', border: 'none', padding: '8px 20px', borderRadius: 6, cursor: 'pointer', fontSize: 13, fontWeight: 600 }}>
              {card.label}
            </button>
          </div>
        ))}
      </div>

      {/* Recent Appointments — full detail */}
      {appointments.length > 0 && (
        <div style={{ marginTop: 24, background: '#fff', border: '1px solid #e2e8f0', borderRadius: 10, overflow: 'hidden' }}>
          <div style={{ padding: '12px 18px', borderBottom: '1px solid #e2e8f0', fontWeight: 600, fontSize: 14 }}>
            Recent Appointments
          </div>
          {appointments.slice(0, 10).map((a, idx) => (
            <div key={a.id} style={{
              padding: '12px 18px',
              borderBottom: idx < appointments.slice(0, 10).length - 1 ? '1px solid #f1f5f9' : 'none',
            }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
                <div>
                  <span style={{ fontSize: 11, color: '#94a3b8', fontWeight: 600, marginRight: 6 }}>#{idx + 1}</span>
                  <strong style={{ fontSize: 14 }}>{a.patient.full_name}</strong>
                  <span style={{ fontSize: 12, color: '#64748b', marginLeft: 10 }}>with Dr. {a.doctor.full_name}</span>
                  <div style={{ fontSize: 12, color: '#64748b', marginTop: 2, marginLeft: 20 }}>{a.slot_date} · {a.start_time}</div>
                </div>
                <span style={{ color: STATUS_COLOR[a.status] || '#374151', fontWeight: 600, fontSize: 11, textTransform: 'uppercase', marginTop: 2 }}>
                  {a.status}
                </span>
              </div>
              {a.ai_summary && (
                <div style={{ marginTop: 8, padding: '8px 12px', background: '#f0fdf4', border: '1px solid #bbf7d0', borderRadius: 6, fontSize: 12, color: '#14532d', lineHeight: 1.6 }}>
                  <strong style={{ fontSize: 11, textTransform: 'uppercase', letterSpacing: '0.04em' }}>Visit Summary: </strong>
                  {a.ai_summary}
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* MCP Architecture diagram */}
      <div style={{ marginTop: 28, background: '#0f172a', borderRadius: 10, padding: 20, color: '#94a3b8', fontSize: 12, fontFamily: 'monospace' }}>
        <div style={{ color: '#7dd3fc', marginBottom: 8, fontWeight: 600 }}>MCP Architecture</div>
        <div style={{ color: '#2563eb' }}>🏥 One Eye MCP Server</div>
        <div style={{ paddingLeft: 16, color: '#64748b' }}>→ book_appointment, cancel_appointment, reschedule_appointment</div>
        <div style={{ paddingLeft: 16, color: '#64748b' }}>→ get_available_slots, get_patient_appointments, get_patient_info</div>
        <div style={{ color: '#16a34a', marginTop: 8 }}>🧪 City Care Lab MCP Server</div>
        <div style={{ paddingLeft: 16, color: '#64748b' }}>→ order_test, get_lab_results, check_lab_availability, get_test_types</div>
        <div style={{ marginTop: 8, color: '#fbbf24' }}>⚡ LangGraph ReAct Agent (Gemini) via langchain-mcp-adapters</div>
      </div>
    </div>
  )
}
