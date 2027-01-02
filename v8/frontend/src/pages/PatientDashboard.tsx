import { useEffect, useState } from 'react'
import { useAuth } from '../context/AuthContext'
import { useNavigate } from 'react-router-dom'
import api from '../services/api'

interface Appointment {
  id: number
  doctor: { full_name: string }
  slot_date: string
  start_time: string
  status: string
  ai_summary: string | null
}

interface Profile {
  full_name: string
  date_of_birth: string
  contact_number: string
  medical_notes: string | null
}

const STATUS_COLOR: Record<string, string> = {
  scheduled:   '#2563eb',
  rescheduled: '#d97706',
  cancelled:   '#dc2626',
  completed:   '#16a34a',
}

export default function PatientDashboard() {
  const { fullName, logout } = useAuth()
  const navigate = useNavigate()
  const [appointments, setAppointments] = useState<Appointment[]>([])
  const [profile, setProfile] = useState<Profile | null>(null)
  const [labResults, setLabResults] = useState('')
  const [loadingLab, setLoadingLab] = useState(false)

  useEffect(() => {
    api.get('/appointments').then(r => setAppointments(r.data)).catch(() => {})
    api.get('/patients/me').then(r => {
      setProfile(r.data)
      fetchLabResults(r.data.full_name)
    }).catch(() => {})
  }, [])

  async function fetchLabResults(patientName: string) {
    setLoadingLab(true)
    try {
      const { data } = await api.post('/agent/chat', {
        message: `Get all lab results for ${patientName}`,
        session_id: `patient-lab-${Date.now()}`,
      })
      setLabResults(data.reply)
    } catch {
      setLabResults('')
    } finally {
      setLoadingLab(false)
    }
  }

  async function cancel(id: number) {
    await api.put(`/appointments/${id}/cancel`)
    api.get('/appointments').then(r => setAppointments(r.data))
  }

  return (
    <div style={{ maxWidth: 650, margin: '0 auto', padding: 24, fontFamily: 'system-ui, sans-serif' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <div>
          <h2 style={{ margin: 0 }}>Welcome, {fullName}</h2>
          <p style={{ margin: '4px 0 0', color: '#64748b', fontSize: 13 }}>One Eye Clinic — v8</p>
        </div>
        <button onClick={() => { logout(); navigate('/login') }}
          style={{ padding: '7px 16px', border: '1px solid #e2e8f0', borderRadius: 6, cursor: 'pointer', background: '#fff', fontSize: 13 }}>
          Logout
        </button>
      </div>

      {/* Medical record */}
      {profile && profile.medical_notes && (
        <div style={{ background: '#fff', border: '1px solid #e2e8f0', borderRadius: 10, padding: 18, marginBottom: 20 }}>
          <div style={{ fontSize: 12, color: '#64748b', textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: 8 }}>My Medical Record</div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '6px 20px', fontSize: 13, marginBottom: 10, color: '#475569' }}>
            <div><span style={{ color: '#94a3b8' }}>DOB:</span> {profile.date_of_birth}</div>
            <div><span style={{ color: '#94a3b8' }}>Contact:</span> {profile.contact_number}</div>
          </div>
          <div style={{ background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 6, padding: '10px 14px', fontSize: 13, lineHeight: 1.7, color: '#1e293b', whiteSpace: 'pre-wrap' }}>
            {profile.medical_notes}
          </div>
        </div>
      )}

      {/* Lab Results */}
      <div style={{ background: '#fff', border: '1px solid #e2e8f0', borderRadius: 10, overflow: 'hidden', marginBottom: 20 }}>
        <div style={{ padding: '12px 18px', borderBottom: '1px solid #e2e8f0', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span style={{ fontWeight: 600, fontSize: 14 }}>🧪 My Lab Results</span>
          {profile && (
            <button onClick={() => fetchLabResults(profile.full_name)} disabled={loadingLab}
              style={{ fontSize: 12, padding: '3px 10px', border: '1px solid #e2e8f0', borderRadius: 4, cursor: 'pointer', background: '#f8fafc' }}>
              {loadingLab ? 'Loading…' : '↻ Refresh'}
            </button>
          )}
        </div>
        <div style={{ padding: '12px 18px' }}>
          {loadingLab
            ? <p style={{ color: '#64748b', fontSize: 13 }}>Fetching from City Care Lab…</p>
            : labResults
              ? (() => {
                  // Split on double newlines OR on lines starting with result icons
                  // Split on bullet lines (* or -), icon lines (✅⚠️), or double newlines
                  const hasBullets = /\n\s*[\*\-] /.test(labResults) || /^\s*[\*\-] /.test(labResults)
                  const blocks = hasBullets
                    ? labResults.split(/\n(?=\s*[\*\-] )/).map(s => s.replace(/^\s*[\*\-]\s*/, '').trim()).filter(s => s.length > 0)
                    : labResults.split(/\n(?=\s*[✅⚠️])|(?:\n\n+)/).map(s => s.trim()).filter(s => s.length > 0)
                  return blocks.map((block, i) => (
                    <div key={i} style={{
                      padding: '10px 14px',
                      background: '#f8fafc',
                      border: '1px solid #e2e8f0',
                      borderRadius: 6,
                      fontSize: 13,
                      lineHeight: 1.8,
                      color: '#1e293b',
                      fontFamily: 'system-ui, sans-serif',
                      marginBottom: i < blocks.length - 1 ? 10 : 0,
                    }}
                      dangerouslySetInnerHTML={{ __html: block.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>') }}
                    />
                  ))
                })()
              : <p style={{ color: '#94a3b8', fontSize: 13 }}>No lab results found.</p>
          }
        </div>
      </div>

      <h3 style={{ marginBottom: 12, fontSize: 16 }}>My Appointments</h3>

      {appointments.length === 0
        ? <p style={{ color: '#6b7280' }}>No appointments booked yet.</p>
        : appointments.map((a, idx) => (
          <div key={a.id} style={{ background: '#fff', border: '1px solid #e2e8f0', borderRadius: 8, padding: '14px 16px', marginBottom: 10 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div>
                <span style={{ fontSize: 11, color: '#94a3b8', fontWeight: 600, marginRight: 8 }}>#{idx + 1}</span>
                <strong style={{ fontSize: 14 }}>Dr. {a.doctor.full_name}</strong>
                <div style={{ color: '#64748b', fontSize: 13, marginTop: 2, marginLeft: 20 }}>{a.slot_date} · {a.start_time}</div>
              </div>
              <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                <span style={{ color: STATUS_COLOR[a.status] || '#374151', fontWeight: 600, fontSize: 11, textTransform: 'uppercase' }}>
                  {a.status}
                </span>
                {(a.status === 'scheduled' || a.status === 'rescheduled') && (
                  <button onClick={() => cancel(a.id)}
                    style={{ fontSize: 12, padding: '4px 10px', background: '#fef2f2', border: '1px solid #fca5a5', borderRadius: 4, cursor: 'pointer', color: '#dc2626' }}>
                    Cancel
                  </button>
                )}
              </div>
            </div>
            {a.ai_summary && (
              <div style={{ marginTop: 10, padding: '10px 12px', background: '#f0fdf4', border: '1px solid #bbf7d0', borderRadius: 6, fontSize: 13, color: '#14532d', lineHeight: 1.6 }}>
                <span style={{ fontSize: 11, fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em', color: '#16a34a' }}>Visit Summary: </span>
                {a.ai_summary}
              </div>
            )}
          </div>
        ))
      }
    </div>
  )
}
