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

  useEffect(() => {
    api.get('/appointments').then(r => setAppointments(r.data)).catch(() => {})
    api.get('/patients/me').then(r => setProfile(r.data)).catch(() => {})
  }, [])

  async function cancel(id: number) {
    await api.put(`/appointments/${id}/cancel`)
    api.get('/appointments').then(r => setAppointments(r.data))
  }

  return (
    <div style={{ maxWidth: 650, margin: '0 auto', padding: 24, fontFamily: 'system-ui, sans-serif' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <div>
          <h2 style={{ margin: 0 }}>Welcome, {fullName}</h2>
          <p style={{ margin: '4px 0 0', color: '#64748b', fontSize: 13 }}>One Eye Clinic — v6</p>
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

      <h3 style={{ marginBottom: 12, fontSize: 16 }}>My Appointments</h3>

      {appointments.length === 0
        ? <p style={{ color: '#6b7280' }}>No appointments booked yet.</p>
        : appointments.map(a => (
          <div key={a.id} style={{ background: '#fff', border: '1px solid #e2e8f0', borderRadius: 8, padding: '14px 16px', marginBottom: 10, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
            <div>
              <strong style={{ fontSize: 14 }}>Dr. {a.doctor.full_name}</strong>
              <div style={{ color: '#64748b', fontSize: 13, marginTop: 2 }}>{a.slot_date} · {a.start_time}</div>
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
        ))
      }
    </div>
  )
}
