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

interface Patient {
  id: number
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

export default function DoctorDashboard() {
  const { fullName, logout } = useAuth()
  const navigate = useNavigate()
  const [appointments, setAppointments] = useState<Appointment[]>([])
  const [filterDate, setFilterDate] = useState('')
  const [selectedPatient, setSelectedPatient] = useState<Patient | null>(null)
  const [selectedPatientAppts, setSelectedPatientAppts] = useState<Appointment[]>([])
  const [selectedPatientLab, setSelectedPatientLab] = useState('')
  const [loadingRecord, setLoadingRecord] = useState(false)
  const [summaryAppt, setSummaryAppt] = useState<Appointment | null>(null)
  const [summaryText, setSummaryText] = useState('')
  const [summaryPatient, setSummaryPatient] = useState<Patient | null>(null)
  const [savingText, setSavingText] = useState('')

  function fetchAppointments(date?: string) {
    const params = date ? { date } : {}
    api.get('/appointments', { params }).then(r => setAppointments(r.data)).catch(() => {})
  }

  useEffect(() => { fetchAppointments() }, [])

  async function markComplete(id: number) {
    await api.put(`/appointments/${id}/complete`)
    fetchAppointments(filterDate || undefined)
  }

  async function viewPatient(patientId: number) {
    setLoadingRecord(true)
    setSelectedPatientAppts([])
    setSelectedPatientLab('')
    const { data: patient } = await api.get(`/patients/${patientId}`)
    setSelectedPatient(patient)
    // Fetch appointments for this patient
    const { data: appts } = await api.get('/appointments', { params: { patient_id: patientId } })
    setSelectedPatientAppts(appts)
    // Fetch lab results via agent
    try {
      const { data: lab } = await api.post('/agent/chat', {
        message: `Get all lab results for ${patient.full_name}`,
        session_id: `doctor-record-${patientId}-${Date.now()}`,
      })
      setSelectedPatientLab(lab.reply || '')
    } catch { setSelectedPatientLab('') }
    setLoadingRecord(false)
  }

  async function saveVisitSummary() {
    if (!summaryAppt || !summaryText.trim()) return
    setSavingText('Saving…')
    try {
      await api.put(`/appointments/${summaryAppt.id}/summary`, { summary: summaryText })
      fetchAppointments(filterDate || undefined)
      setSummaryAppt(null)
      setSummaryText('')
      setSummaryPatient(null)
      setSavingText('✅ Saved and synced to City Care Lab')
      setTimeout(() => setSavingText(''), 3000)
    } catch {
      setSavingText('❌ Failed to save')
    }
  }

  return (
    <div style={{ maxWidth: 700, margin: '0 auto', padding: 24, fontFamily: 'system-ui, sans-serif' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <div>
          <h2 style={{ margin: 0 }}>{fullName}</h2>
          <p style={{ margin: '4px 0 0', color: '#64748b', fontSize: 13 }}>Doctor Dashboard — v8</p>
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
        : appointments.map((a, idx) => (
          <div key={a.id} style={{ background: '#fff', border: '1px solid #e2e8f0', borderRadius: 8, padding: '14px 16px', marginBottom: 10 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div>
                <span style={{ fontSize: 11, color: '#94a3b8', fontWeight: 600, marginRight: 6 }}>#{idx + 1}</span>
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
            <div style={{ display: 'flex', gap: 8, marginTop: 8 }}>
              <button onClick={() => viewPatient(a.patient.id)}
                style={{ fontSize: 12, padding: '3px 10px', background: '#eff6ff', border: '1px solid #bfdbfe', borderRadius: 4, cursor: 'pointer', color: '#2563eb' }}>
                View Medical Record
              </button>
              <button onClick={async () => {
                setSummaryAppt(a)
                setSummaryText(a.ai_summary || '')
                const { data } = await api.get(`/patients/${a.patient.id}`)
                setSummaryPatient(data)
              }}
                style={{ fontSize: 12, padding: '3px 10px', background: '#fefce8', border: '1px solid #fde68a', borderRadius: 4, cursor: 'pointer', color: '#92400e' }}>
                {a.ai_summary ? 'Edit Summary' : 'Write Summary'}
              </button>
            </div>
          </div>
        ))
      }

      {/* Visit summary form */}
      {summaryAppt && (
        <div style={{ marginTop: 20, background: '#fefce8', border: '1px solid #fde68a', borderRadius: 10, padding: 20 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
            <strong style={{ fontSize: 14, color: '#92400e' }}>
              📝 Visit Summary — {summaryAppt.patient.full_name} ({summaryAppt.slot_date} {summaryAppt.start_time})
            </strong>
            <button onClick={() => { setSummaryAppt(null); setSummaryPatient(null) }}
              style={{ fontSize: 12, padding: '3px 10px', border: '1px solid #fde68a', borderRadius: 4, cursor: 'pointer', background: '#fff' }}>
              Cancel
            </button>
          </div>
          {summaryPatient?.medical_notes && (
            <div style={{ marginBottom: 12, background: '#fff', border: '1px solid #fde68a', borderRadius: 6, padding: '10px 12px' }}>
              <div style={{ fontSize: 11, color: '#92400e', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: 5 }}>
                📋 Patient Medical Notes (for reference)
              </div>
              <div style={{ fontSize: 12, color: '#475569', lineHeight: 1.7, whiteSpace: 'pre-wrap' }}>
                {summaryPatient.medical_notes}
              </div>
            </div>
          )}
          <textarea
            value={summaryText}
            onChange={e => setSummaryText(e.target.value)}
            rows={6}
            placeholder="Write visit summary here — diagnosis, prescription, follow-up notes…"
            style={{ width: '100%', fontSize: 13, lineHeight: 1.7, padding: 10, borderRadius: 6, border: '1px solid #fde68a', resize: 'vertical', boxSizing: 'border-box', fontFamily: 'system-ui, sans-serif' }}
          />
          <div style={{ display: 'flex', gap: 10, marginTop: 10, alignItems: 'center' }}>
            <button onClick={saveVisitSummary} disabled={!summaryText.trim() || savingText === 'Saving…'}
              style={{ padding: '7px 20px', background: '#d97706', color: '#fff', border: 'none', borderRadius: 6, cursor: 'pointer', fontSize: 13, fontWeight: 600 }}>
              Save & Sync to City Care Lab
            </button>
            {savingText && <span style={{ fontSize: 13, color: savingText.startsWith('✅') ? '#16a34a' : '#dc2626' }}>{savingText}</span>}
          </div>
        </div>
      )}

      {/* Patient medical record panel */}
      {selectedPatient && (
        <div style={{ marginTop: 24, background: '#fff', border: '1px solid #e2e8f0', borderRadius: 10, padding: 20 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
            <h3 style={{ margin: 0, fontSize: 16 }}>📋 {selectedPatient.full_name}</h3>
            <button onClick={() => { setSelectedPatient(null); setSelectedPatientAppts([]); setSelectedPatientLab('') }}
              style={{ fontSize: 12, padding: '3px 10px', border: '1px solid #e2e8f0', borderRadius: 4, cursor: 'pointer', background: '#f8fafc' }}>
              Close
            </button>
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '8px 20px', fontSize: 13, marginBottom: 14 }}>
            <div><span style={{ color: '#64748b' }}>Date of Birth:</span> {selectedPatient.date_of_birth}</div>
            <div><span style={{ color: '#64748b' }}>Contact:</span> {selectedPatient.contact_number}</div>
          </div>

          {/* Medical Notes */}
          <div style={{ marginBottom: 16 }}>
            <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: 6 }}>Medical Notes</div>
            <div style={{ background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 6, padding: '10px 14px', fontSize: 13, lineHeight: 1.7, color: '#1e293b', whiteSpace: 'pre-wrap', minHeight: 40 }}>
              {selectedPatient.medical_notes || 'No medical notes recorded.'}
            </div>
          </div>

          {/* Appointment History with Visit Summaries */}
          {selectedPatientAppts.length > 0 && (
            <div style={{ marginBottom: 16 }}>
              <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: 6 }}>Appointment History</div>
              {selectedPatientAppts.map((a, i) => (
                <div key={a.id} style={{ background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 6, padding: '10px 14px', marginBottom: 6, fontSize: 13 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                    <span><span style={{ color: '#94a3b8', fontWeight: 600, marginRight: 6 }}>#{i + 1}</span>{a.slot_date} · {a.start_time}</span>
                    <span style={{ color: STATUS_COLOR[a.status] || '#374151', fontWeight: 600, fontSize: 11, textTransform: 'uppercase' }}>{a.status}</span>
                  </div>
                  {a.ai_summary && (
                    <div style={{ marginTop: 6, padding: '6px 10px', background: '#f0fdf4', border: '1px solid #bbf7d0', borderRadius: 4, fontSize: 12, color: '#14532d', lineHeight: 1.6 }}>
                      <strong>Visit Summary: </strong>{a.ai_summary}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}

          {/* Lab Results */}
          <div>
            <div style={{ fontSize: 11, color: '#64748b', textTransform: 'uppercase', letterSpacing: '0.05em', marginBottom: 6 }}>City Care Lab Results</div>
            {loadingRecord
              ? <p style={{ color: '#64748b', fontSize: 13 }}>Fetching lab results…</p>
              : selectedPatientLab
                ? <div style={{ background: '#f8fafc', border: '1px solid #e2e8f0', borderRadius: 6, padding: '10px 14px', fontSize: 13, lineHeight: 1.7, color: '#1e293b', whiteSpace: 'pre-wrap' }}
                    dangerouslySetInnerHTML={{ __html: selectedPatientLab.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>') }} />
                : <p style={{ color: '#94a3b8', fontSize: 13 }}>No lab results found.</p>
            }
          </div>
        </div>
      )}
    </div>
  )
}
