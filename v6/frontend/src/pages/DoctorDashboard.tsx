import { useEffect, useState } from 'react'
import { useAuth } from '../context/AuthContext'
import { useNavigate } from 'react-router-dom'
import api from '../services/api'

interface Appointment {
  id: number
  patient: { id: number; full_name: string }
  slot_date: string
  start_time: string
  status: string
  ai_summary: string | null
}

const STATUS_COLOR: Record<string, string> = {
  scheduled:   '#2563eb',
  rescheduled: '#d97706',
  cancelled:   '#dc2626',
  completed:   '#16a34a',
}

export default function DoctorDashboard() {
  const { fullName, logout } = useAuth()
  const navigate = useNavigate()
  const [appointments, setAppointments] = useState<Appointment[]>([])
  const [filterDate, setFilterDate] = useState('')

  function fetchAppointments(date?: string) {
    const params = date ? { date } : {}
    api.get('/appointments', { params }).then(r => setAppointments(r.data)).catch(() => {})
  }

  useEffect(() => { fetchAppointments() }, [])

  async function markComplete(id: number) {
    await api.put(`/appointments/${id}/complete`)
    fetchAppointments(filterDate || undefined)
  }

  return (
    <div style={{ maxWidth: 700, margin: '0 auto', padding: 24, fontFamily: 'system-ui, sans-serif' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <div>
          <h2 style={{ margin: 0 }}>{fullName}</h2>
          <p style={{ margin: '4px 0 0', color: '#64748b', fontSize: 13 }}>Doctor Dashboard — v6</p>
        </div>
        <button onClick={() => { logout(); navigate('/login') }}
          style={{ padding: '7px 16px', border: '1px solid #e2e8f0', borderRadius: 6, cursor: 'pointer', background: '#fff', fontSize: 13 }}>
          Logout
        </button>
      </div>

      <div style={{ display: 'flex', gap: 10, marginBottom: 16, alignItems: 'center' }}>
        <label style={{ fontSize: 14 }}>Filter by date:</label>
        <input type="date" value={filterDate}
          onChange={e => { setFilterDate(e.target.value); fetchAppointments(e.target.value || undefined) }}
          style={{ padding: 6, border: '1px solid #cbd5e1', borderRadius: 6 }} />
        {filterDate && (
          <button onClick={() => { setFilterDate(''); fetchAppointments() }}
            style={{ fontSize: 12, padding: '4px 10px', border: '1px solid #e2e8f0', borderRadius: 6, cursor: 'pointer' }}>
            Clear
          </button>
        )}
      </div>

      {appointments.length === 0
        ? <p style={{ color: '#6b7280' }}>No appointments{filterDate ? ` on ${filterDate}` : ''}.</p>
        : appointments.map(a => (
          <div key={a.id} style={{ background: '#fff', border: '1px solid #e2e8f0', borderRadius: 8, padding: '14px 16px', marginBottom: 10 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div>
                <strong style={{ fontSize: 15 }}>{a.patient.full_name}</strong>
                <span style={{ color: '#64748b', fontSize: 13, marginLeft: 10 }}>{a.slot_date} · {a.start_time}</span>
              </div>
              <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                <span style={{ color: STATUS_COLOR[a.status] || '#374151', fontWeight: 600, fontSize: 12, textTransform: 'uppercase' }}>
                  {a.status}
                </span>
                {a.status === 'scheduled' || a.status === 'rescheduled' ? (
                  <button onClick={() => markComplete(a.id)}
                    style={{ fontSize: 12, padding: '4px 10px', background: '#f0fdf4', border: '1px solid #bbf7d0', borderRadius: 4, cursor: 'pointer', color: '#16a34a' }}>
                    Mark Complete
                  </button>
                ) : null}
              </div>
            </div>
            {a.ai_summary && (
              <div style={{ marginTop: 8, padding: '8px 12px', background: '#f8fafc', borderRadius: 6, fontSize: 13, color: '#475569' }}>
                {a.ai_summary}
              </div>
            )}
          </div>
        ))
      }
    </div>
  )
}
