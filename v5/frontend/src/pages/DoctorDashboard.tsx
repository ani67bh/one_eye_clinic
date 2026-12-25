import { useEffect, useState } from 'react'
import { useAuth } from '../context/AuthContext'
import { useNavigate } from 'react-router-dom'
import api from '../services/api'
import AppointmentCard from '../components/AppointmentCard'
import PatientForm from '../components/PatientForm'
import EyeFactBanner from '../components/EyeFactBanner'

interface Appointment {
  id: number
  patient: { id: number; full_name: string }
  doctor: { id: number; full_name: string }
  slot_date: string
  start_time: string
  status: string
  booked_at: string
  ai_summary: string | null
}
interface Patient {
  id: number; full_name: string; email: string; date_of_birth: string; contact_number: string; medical_notes: string | null
}
interface RedFlag { issue: string; severity: 'low' | 'medium' | 'high' }
interface Slot { id: number; slot_date: string; start_time: string; is_available: boolean }

export default function DoctorDashboard() {
  const { fullName, logout } = useAuth()
  const navigate = useNavigate()
  const [appointments, setAppointments] = useState<Appointment[]>([])
  const [filterDate, setFilterDate] = useState('')
  const [selectedPatient, setSelectedPatient] = useState<Patient | null>(null)
  const [loadingPatient, setLoadingPatient] = useState(false)
  const [tab, setTab] = useState<'appointments' | 'slots' | 'patient'>('appointments')

  const [summaryState, setSummaryState] = useState<Record<number, { loading: boolean; text: string | null }>>({})
  const [editingId, setEditingId] = useState<number | null>(null)
  const [editText, setEditText] = useState('')
  const [savingEdit, setSavingEdit] = useState(false)
  const [redFlags, setRedFlags] = useState<RedFlag[] | null>(null)
  const [redFlagLoading, setRedFlagLoading] = useState(false)

  const [allPatients, setAllPatients] = useState<Patient[]>([])
  const [patientFilter, setPatientFilter] = useState('')
  const [loadingPatients, setLoadingPatients] = useState(false)

  const [slots, setSlots] = useState<Slot[]>([])
  const [slotDate, setSlotDate] = useState(() => new Date().toISOString().slice(0, 10))
  const [doctorId, setDoctorId] = useState<number | null>(null)

  function fetchAppointments(date?: string) {
    const params = date ? { date } : {}
    api.get('/appointments', { params }).then(r => setAppointments(r.data)).catch(() => {})
  }

  useEffect(() => { fetchAppointments() }, [])

  useEffect(() => {
    api.get('/doctors').then(r => { if (r.data.length > 0) setDoctorId(r.data[0].id) }).catch(() => {})
  }, [])

  function fetchSlots(date: string) {
    if (!doctorId) return
    api.get(`/doctors/${doctorId}/slots`, { params: { date } })
      .then(r => setSlots(r.data))
      .catch(() => {})
  }

  useEffect(() => { if (doctorId) fetchSlots(slotDate) }, [doctorId, slotDate])

  function fetchAllPatients() {
    setLoadingPatients(true)
    api.get('/patients', { params: { limit: 100 } })
      .then(r => setAllPatients(r.data))
      .catch(() => {})
      .finally(() => setLoadingPatients(false))
  }

  useEffect(() => { fetchAllPatients() }, [])

  async function viewPatient(patientId: number) {
    setLoadingPatient(true)
    setRedFlags(null)
    try {
      const { data } = await api.get(`/patients/${patientId}`)
      setSelectedPatient(data)
      setTab('patient')
    } catch {
      alert('Could not load patient record.')
    } finally {
      setLoadingPatient(false)
    }
  }

  async function generateSummary(apptId: number) {
    setSummaryState(prev => ({ ...prev, [apptId]: { loading: true, text: null } }))
    try {
      const { data } = await api.post('/ai/visit-summary', { appointment_id: apptId })
      setSummaryState(prev => ({ ...prev, [apptId]: { loading: false, text: data.summary } }))
      fetchAppointments(filterDate || undefined)
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      setSummaryState(prev => ({ ...prev, [apptId]: { loading: false, text: msg || 'Failed to generate summary.' } }))
    }
  }

  async function saveEditedSummary(apptId: number) {
    setSavingEdit(true)
    try {
      const { data } = await api.put('/ai/visit-summary', { appointment_id: apptId, summary: editText })
      setSummaryState(prev => ({ ...prev, [apptId]: { loading: false, text: data.summary } }))
      setEditingId(null)
      fetchAppointments(filterDate || undefined)
    } catch {
      alert('Failed to save summary.')
    } finally {
      setSavingEdit(false)
    }
  }

  async function checkRedFlags(patientId: number) {
    setRedFlagLoading(true)
    setRedFlags(null)
    try {
      const { data } = await api.post('/ai/red-flag-check', { patient_id: patientId }, { timeout: 60000 })
      setRedFlags(data.flags)
    } catch (err: unknown) {
      const axiosErr = err as { response?: { data?: { detail?: string } }; code?: string; message?: string }
      const msg = axiosErr?.response?.data?.detail
        ?? (axiosErr?.code === 'ECONNABORTED' ? 'Request timed out — Gemini is slow. Try again.' : null)
        ?? axiosErr?.message
        ?? 'Could not complete red flag check. Ensure the backend is running and GOOGLE_API_KEY is set.'
      setRedFlags([{ issue: msg, severity: 'low' }])
    } finally {
      setRedFlagLoading(false)
    }
  }

  function selectPatient(patient: Patient) {
    setSelectedPatient(patient)
    setPatientFilter('')
    setRedFlags(null)
  }

  function handleLogout() { logout(); navigate('/login') }

  const tabStyle = (active: boolean) => ({
    padding: '8px 20px', marginRight: 4, border: 'none', borderBottom: active ? '2px solid #2563eb' : '2px solid transparent',
    background: 'none', cursor: 'pointer', fontWeight: active ? 600 : 400,
  })

  const severityColor: Record<string, string> = {
    high: '#fef2f2',
    medium: '#fffbeb',
    low: '#eff6ff',
  }
  const severityBorder: Record<string, string> = {
    high: '#fca5a5',
    medium: '#fcd34d',
    low: '#93c5fd',
  }
  const severityText: Record<string, string> = {
    high: '#991b1b',
    medium: '#92400e',
    low: '#1e40af',
  }

  return (
    <div style={{ maxWidth: 700, margin: '0 auto', padding: 24 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <h2>{fullName}</h2>
        <div style={{ display: 'flex', gap: 8 }}>
          <button onClick={() => navigate('/assistant')} style={{ fontSize: 13, padding: '5px 14px', background: '#eff6ff', border: '1px solid #93c5fd', color: '#1d4ed8', borderRadius: 4, cursor: 'pointer' }}>
            Patient Assistant
          </button>
          <button onClick={handleLogout}>Logout</button>
        </div>
      </div>

      <EyeFactBanner />

      <div style={{ borderBottom: '1px solid #e5e7eb', marginBottom: 20 }}>
        <button style={tabStyle(tab === 'appointments')} onClick={() => setTab('appointments')}>My Appointments</button>
        <button style={tabStyle(tab === 'slots')} onClick={() => setTab('slots')}>My Slots</button>
        <button
          style={tabStyle(tab === 'patient')}
          onClick={() => setTab('patient')}
        >
          Patient Record{selectedPatient ? ` — ${selectedPatient.full_name}` : ''}
        </button>
      </div>

      {tab === 'appointments' && (
        <>
          <div style={{ display: 'flex', gap: 10, marginBottom: 16, alignItems: 'center' }}>
            <label style={{ fontSize: 14 }}>Filter by date:</label>
            <input
              type="date"
              value={filterDate}
              onChange={e => { setFilterDate(e.target.value); fetchAppointments(e.target.value || undefined) }}
              style={{ padding: 6 }}
            />
            {filterDate && (
              <button onClick={() => { setFilterDate(''); fetchAppointments() }}
                style={{ fontSize: 12, padding: '4px 10px' }}>Clear</button>
            )}
          </div>

          {appointments.length === 0
            ? <p style={{ color: '#6b7280' }}>No appointments{filterDate ? ` on ${filterDate}` : ''} scheduled.</p>
            : appointments.map(a => {
              const s = summaryState[a.id]
              const displayedSummary = s?.text ?? a.ai_summary
              return (
                <div key={a.id}>
                  <AppointmentCard appt={a} role="doctor" onRefresh={fetchAppointments} />
                  <div style={{ display: 'flex', gap: 8, marginTop: -6, marginBottom: 10, flexWrap: 'wrap' }}>
                    <button onClick={() => viewPatient(a.patient.id)} disabled={loadingPatient}
                      style={{ fontSize: 12, padding: '3px 10px' }}>
                      View Patient Record
                    </button>
                    <button
                      onClick={() => generateSummary(a.id)}
                      disabled={s?.loading || editingId === a.id}
                      style={{ fontSize: 12, padding: '3px 10px', background: '#f0fdf4', border: '1px solid #bbf7d0', borderRadius: 4, cursor: 'pointer' }}
                    >
                      {s?.loading ? 'Generating…' : displayedSummary ? 'Regenerate via AI' : 'Generate via AI'}
                    </button>
                    {editingId !== a.id && (
                      <button
                        onClick={() => { setEditingId(a.id); setEditText(displayedSummary ?? '') }}
                        style={{ fontSize: 12, padding: '3px 10px', background: '#eff6ff', border: '1px solid #93c5fd', borderRadius: 4, cursor: 'pointer' }}
                      >
                        {displayedSummary ? 'Edit Summary' : 'Write Summary'}
                      </button>
                    )}
                  </div>
                  {editingId === a.id && (
                    <div style={{ marginBottom: 14, padding: 14, background: '#eff6ff', border: '1px solid #93c5fd', borderRadius: 6 }}>
                      <strong style={{ fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.05em', color: '#1d4ed8', display: 'block', marginBottom: 8 }}>
                        {displayedSummary ? 'Edit Visit Summary' : 'Write Visit Summary'}
                      </strong>
                      <textarea
                        value={editText}
                        onChange={e => setEditText(e.target.value)}
                        rows={8}
                        placeholder="Write the visit summary here…"
                        style={{ width: '100%', fontSize: 14, lineHeight: 1.7, padding: 8, borderRadius: 4, border: '1px solid #93c5fd', resize: 'vertical', boxSizing: 'border-box' }}
                      />
                      <div style={{ display: 'flex', gap: 8, marginTop: 8 }}>
                        <button
                          onClick={() => saveEditedSummary(a.id)}
                          disabled={savingEdit || !editText.trim()}
                          style={{ fontSize: 13, padding: '5px 16px', background: '#2563eb', color: '#fff', border: 'none', borderRadius: 4, cursor: 'pointer' }}
                        >
                          {savingEdit ? 'Saving…' : 'Save Summary'}
                        </button>
                        <button
                          onClick={() => setEditingId(null)}
                          style={{ fontSize: 13, padding: '5px 12px', border: '1px solid #d1d5db', borderRadius: 4, background: '#fff', cursor: 'pointer' }}
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  )}
                  {displayedSummary && editingId !== a.id && (
                    <div style={{
                      marginBottom: 14,
                      padding: 14,
                      background: '#f0fdf4',
                      border: '1px solid #bbf7d0',
                      borderRadius: 6,
                    }}>
                      <strong style={{ fontSize: 12, textTransform: 'uppercase', letterSpacing: '0.05em', color: '#166534', display: 'block', marginBottom: 6 }}>
                        Visit Summary
                      </strong>
                      <p style={{ margin: 0, fontSize: 14, lineHeight: 1.7, color: '#14532d', whiteSpace: 'pre-wrap' }}>
                        {displayedSummary}
                      </p>
                    </div>
                  )}
                </div>
              )
            })
          }
        </>
      )}

      {tab === 'slots' && (
        <>
          <div style={{ display: 'flex', gap: 10, marginBottom: 16, alignItems: 'center' }}>
            <label style={{ fontSize: 14 }}>Date:</label>
            <input
              type="date"
              value={slotDate}
              onChange={e => setSlotDate(e.target.value)}
              style={{ padding: 6 }}
            />
          </div>
          {slots.length === 0
            ? <p style={{ color: '#6b7280' }}>No slots on {slotDate}.</p>
            : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                {slots.map(s => (
                  <div key={s.id} style={{
                    display: 'flex', justifyContent: 'space-between', alignItems: 'center',
                    padding: '10px 14px', borderRadius: 6,
                    border: `1px solid ${s.is_available ? '#bbf7d0' : '#fca5a5'}`,
                    background: s.is_available ? '#f0fdf4' : '#fef2f2',
                  }}>
                    <span style={{ fontSize: 14, fontWeight: 500 }}>{s.start_time}</span>
                    <span style={{ fontSize: 13, fontWeight: 600, color: s.is_available ? '#16a34a' : '#dc2626' }}>
                      {s.is_available ? 'Available' : 'Booked'}
                    </span>
                  </div>
                ))}
              </div>
            )
          }
        </>
      )}

      {tab === 'patient' && !selectedPatient && (
        <div>
          <input
            type="text"
            placeholder="Filter patients by name…"
            value={patientFilter}
            onChange={e => setPatientFilter(e.target.value)}
            style={{ padding: '8px 12px', width: '100%', fontSize: 14, border: '1px solid #d1d5db', borderRadius: 6, boxSizing: 'border-box', marginBottom: 10 }}
          />
          {loadingPatients
            ? <p style={{ color: '#6b7280', fontSize: 14 }}>Loading patients…</p>
            : (
              <div style={{ border: '1px solid #e5e7eb', borderRadius: 6, overflow: 'hidden' }}>
                {allPatients
                  .filter(p => p.full_name.toLowerCase().includes(patientFilter.toLowerCase()))
                  .map(p => (
                    <div
                      key={p.id}
                      onClick={() => selectPatient(p)}
                      style={{ padding: '10px 14px', cursor: 'pointer', borderBottom: '1px solid #f3f4f6', background: '#fff' }}
                      onMouseEnter={e => (e.currentTarget.style.background = '#eff6ff')}
                      onMouseLeave={e => (e.currentTarget.style.background = '#fff')}
                    >
                      <strong style={{ fontSize: 14 }}>{p.full_name}</strong>
                      <span style={{ fontSize: 12, color: '#6b7280', marginLeft: 10 }}>{p.email}</span>
                    </div>
                  ))
                }
                {allPatients.filter(p => p.full_name.toLowerCase().includes(patientFilter.toLowerCase())).length === 0 && (
                  <p style={{ padding: '12px 14px', color: '#6b7280', fontSize: 14, margin: 0 }}>No patients found.</p>
                )}
              </div>
            )
          }
        </div>
      )}

      {tab === 'patient' && selectedPatient && (
        <>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
            <h3 style={{ margin: 0 }}>Patient: {selectedPatient.full_name}</h3>
            <div style={{ display: 'flex', gap: 8 }}>
              <button
                onClick={() => { setSelectedPatient(null); setRedFlags(null) }}
                style={{ fontSize: 13, padding: '5px 14px', background: '#f3f4f6', border: '1px solid #d1d5db', borderRadius: 4, cursor: 'pointer' }}
              >
                All Patients
              </button>
              <button
                onClick={() => checkRedFlags(selectedPatient.id)}
                disabled={redFlagLoading}
                style={{ fontSize: 13, padding: '5px 14px', background: '#fff7ed', border: '1px solid #fed7aa', borderRadius: 4, cursor: 'pointer' }}
              >
                {redFlagLoading ? 'Checking…' : 'Check Red Flags'}
              </button>
            </div>
          </div>

          {redFlagLoading && (
            <div style={{ marginBottom: 12, padding: 12, background: '#fff7ed', border: '1px solid #fed7aa', borderRadius: 6, fontSize: 14, color: '#92400e' }}>
              Analysing medical notes for red flags… (usually takes 5–10 seconds)
            </div>
          )}

          {redFlags !== null && !redFlagLoading && (
            <div style={{ marginBottom: 16 }}>
              <strong style={{ fontSize: 13 }}>Red Flag Analysis</strong>
              {redFlags.length === 0
                ? (
                  <div style={{ marginTop: 8, padding: 12, background: '#f0fdf4', border: '1px solid #bbf7d0', borderRadius: 6, fontSize: 14, color: '#15803d' }}>
                    No red flags detected.
                  </div>
                )
                : (
                  <div style={{ marginTop: 8, display: 'flex', flexDirection: 'column', gap: 8 }}>
                    {redFlags.map((f, i) => (
                      <div key={i} style={{
                        padding: '10px 14px',
                        background: severityColor[f.severity],
                        border: `1px solid ${severityBorder[f.severity]}`,
                        borderRadius: 6,
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                      }}>
                        <span style={{ fontSize: 14, color: severityText[f.severity] }}>{f.issue}</span>
                        <span style={{
                          fontSize: 11,
                          fontWeight: 700,
                          textTransform: 'uppercase',
                          color: severityText[f.severity],
                          border: `1px solid ${severityBorder[f.severity]}`,
                          borderRadius: 4,
                          padding: '2px 8px',
                        }}>
                          {f.severity}
                        </span>
                      </div>
                    ))}
                  </div>
                )
              }
            </div>
          )}

          <PatientForm patient={selectedPatient} readOnly />
        </>
      )}
    </div>
  )
}
