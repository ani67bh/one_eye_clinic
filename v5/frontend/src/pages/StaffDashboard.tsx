import { useEffect, useState } from 'react'
import { useAuth } from '../context/AuthContext'
import { useNavigate } from 'react-router-dom'
import api from '../services/api'
import AppointmentCard from '../components/AppointmentCard'
import SlotPicker from '../components/SlotPicker'
import PatientForm from '../components/PatientForm'

interface Appointment {
  id: number; patient: { id: number; full_name: string }
  doctor: { id: number; full_name: string }; slot_date: string; start_time: string; status: string; booked_at: string
  ai_summary: string | null
}
interface Doctor { id: number; full_name: string; specialization: string }
interface Patient {
  id: number; full_name: string; email: string; date_of_birth: string; contact_number: string; medical_notes: string | null
}
interface RedFlag { issue: string; severity: 'low' | 'medium' | 'high' }

type Tab = 'appointments' | 'patients' | 'slots'

export default function StaffDashboard() {
  const { fullName, logout } = useAuth()
  const navigate = useNavigate()
  const [tab, setTab] = useState<Tab>('appointments')

  const [doctors, setDoctors] = useState<Doctor[]>([])
  const [appointments, setAppointments] = useState<Appointment[]>([])

  const [bookPatientSearch, setBookPatientSearch] = useState('')
  const [bookPatientResults, setBookPatientResults] = useState<Patient[]>([])
  const [selectedBookPatient, setSelectedBookPatient] = useState<Patient | null>(null)
  const [bookDoctorId, setBookDoctorId] = useState<number | ''>('')
  const [bookDate, setBookDate] = useState('')
  const [slotId, setSlotId] = useState<number | null>(null)
  const [booking, setBooking] = useState(false)
  const [bookMsg, setBookMsg] = useState('')

  const [patients, setPatients] = useState<Patient[]>([])
  const [nameSearch, setNameSearch] = useState('')
  const [selectedPatient, setSelectedPatient] = useState<Patient | null>(null)
  const [patientError, setPatientError] = useState('')

  const [slotDoctorId, setSlotDoctorId] = useState<number | ''>('')
  const [slotDate, setSlotDate] = useState('')
  const [selectedTimes, setSelectedTimes] = useState<string[]>([])
  const [creatingSlots, setCreatingSlots] = useState(false)
  const [slotMsg, setSlotMsg] = useState('')

  const [expandedSummary, setExpandedSummary] = useState<number | null>(null)
  const [redFlags, setRedFlags] = useState<RedFlag[] | null>(null)
  const [redFlagLoading, setRedFlagLoading] = useState(false)

  function fetchAppointments() {
    api.get('/appointments').then(r => setAppointments(r.data)).catch(() => {})
  }

  useEffect(() => {
    fetchAppointments()
    api.get('/doctors').then(r => setDoctors(r.data)).catch(() => {})
  }, [])

  function searchBookPatients() {
    if (!bookPatientSearch.trim()) return
    api.get('/patients', { params: { name: bookPatientSearch } })
      .then(r => setBookPatientResults(r.data))
      .catch(() => setBookPatientResults([]))
  }

  async function handleBook() {
    if (!selectedBookPatient) { setBookMsg('Please select a patient first.'); return }
    if (!bookDoctorId) { setBookMsg('Please select a doctor.'); return }
    if (!bookDate) { setBookMsg('Please select a date.'); return }
    if (!slotId) { setBookMsg('Please select a time slot.'); return }
    setBooking(true); setBookMsg('')
    try {
      await api.post('/appointments', { timeslot_id: slotId, patient_id: selectedBookPatient.id })
      setBookMsg(`Appointment booked for ${selectedBookPatient.full_name}!`)
      setSlotId(null)
      fetchAppointments()
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      setBookMsg(msg || 'Booking failed.')
    } finally { setBooking(false) }
  }

  function searchPatients(name?: string) {
    setPatientError('')
    const params = name ? { name } : {}
    api.get('/patients', { params })
      .then(r => setPatients(r.data))
      .catch(err => {
        const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
        setPatientError(msg || 'Failed to load patients. Check that the backend is running.')
        setPatients([])
      })
  }

  useEffect(() => {
    if (tab === 'patients') searchPatients()
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab])

  async function checkRedFlags(patientId: number) {
    setRedFlagLoading(true)
    setRedFlags(null)
    try {
      const { data } = await api.post('/ai/red-flag-check', { patient_id: patientId })
      setRedFlags(data.flags)
    } catch {
      setRedFlags([])
    } finally {
      setRedFlagLoading(false)
    }
  }

  const TIME_OPTIONS = Array.from({ length: 18 }, (_, i) => {
    const h = Math.floor(i / 2) + 8
    const m = i % 2 === 0 ? '00' : '30'
    return `${String(h).padStart(2, '0')}:${m}`
  })

  function toggleTime(t: string) {
    setSelectedTimes(prev => prev.includes(t) ? prev.filter(x => x !== t) : [...prev, t])
  }

  async function handleCreateSlots() {
    if (!slotDoctorId || !slotDate || !selectedTimes.length) return
    setCreatingSlots(true); setSlotMsg('')
    try {
      const { data } = await api.post(`/doctors/${slotDoctorId}/slots`, { slot_date: slotDate, start_times: selectedTimes })
      setSlotMsg(`Created ${data.created} slots (${data.skipped_duplicates} duplicates skipped).`)
      setSelectedTimes([])
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      setSlotMsg(msg || 'Failed.')
    } finally { setCreatingSlots(false) }
  }

  function handleLogout() { logout(); navigate('/login') }

  const tabStyle = (active: boolean) => ({
    padding: '8px 20px', marginRight: 4, border: 'none',
    borderBottom: active ? '2px solid #2563eb' : '2px solid transparent',
    background: 'none', cursor: 'pointer', fontWeight: active ? 600 : 400,
  })

  const severityColor: Record<string, string> = { high: '#fef2f2', medium: '#fffbeb', low: '#eff6ff' }
  const severityBorder: Record<string, string> = { high: '#fca5a5', medium: '#fcd34d', low: '#93c5fd' }
  const severityText: Record<string, string> = { high: '#991b1b', medium: '#92400e', low: '#1e40af' }

  return (
    <div style={{ maxWidth: 820, margin: '0 auto', padding: 24 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <h2>Staff: {fullName}</h2>
        <div style={{ display: 'flex', gap: 8 }}>
          <button onClick={() => navigate('/staff-assistant')} style={{ fontSize: 13, padding: '5px 14px', background: '#eff6ff', border: '1px solid #93c5fd', color: '#1d4ed8', borderRadius: 4, cursor: 'pointer' }}>
            Patient Assistant
          </button>
          <button onClick={() => navigate('/booking-assistant')} style={{ fontSize: 13, padding: '5px 14px', background: '#f5f3ff', border: '1px solid #ddd6fe', color: '#7c3aed', borderRadius: 4, cursor: 'pointer' }}>
            Booking Assistant
          </button>
          <button onClick={() => navigate('/eval-dashboard')} style={{ fontSize: 13, padding: '5px 14px', background: '#f0fdf4', border: '1px solid #bbf7d0', color: '#15803d', borderRadius: 4, cursor: 'pointer' }}>
            LLMOps Dashboard
          </button>
          <button onClick={handleLogout}>Logout</button>
        </div>
      </div>

      <div style={{ borderBottom: '1px solid #e5e7eb', marginBottom: 20 }}>
        {(['appointments', 'patients', 'slots'] as Tab[]).map(t => (
          <button key={t} style={tabStyle(tab === t)} onClick={() => setTab(t)}>
            {t.charAt(0).toUpperCase() + t.slice(1)}
          </button>
        ))}
      </div>

      {/* APPOINTMENTS TAB */}
      {tab === 'appointments' && (
        <>
          <h3>Book an Appointment</h3>

          <div style={{ marginBottom: 12, padding: 12, background: '#f9fafb', borderRadius: 6, border: '1px solid #e5e7eb' }}>
            <label style={{ fontSize: 13, fontWeight: 600 }}>Step 1 — Select Patient</label>
            {selectedBookPatient ? (
              <div style={{ marginTop: 8, display: 'flex', alignItems: 'center', gap: 10 }}>
                <span style={{ padding: '5px 12px', background: '#eff6ff', border: '1px solid #93c5fd', borderRadius: 4, fontSize: 14 }}>
                  {selectedBookPatient.full_name}
                </span>
                <button onClick={() => { setSelectedBookPatient(null); setBookPatientResults([]) }}
                  style={{ fontSize: 12, padding: '3px 8px' }}>Change</button>
              </div>
            ) : (
              <div style={{ marginTop: 8 }}>
                <div style={{ display: 'flex', gap: 8 }}>
                  <input
                    placeholder="Search patient by name…"
                    value={bookPatientSearch}
                    onChange={e => setBookPatientSearch(e.target.value)}
                    onKeyDown={e => e.key === 'Enter' && searchBookPatients()}
                    style={{ padding: 7, flex: 1 }}
                  />
                  <button onClick={searchBookPatients} style={{ padding: '7px 14px' }}>Search</button>
                </div>
                {bookPatientResults.length > 0 && (
                  <div style={{ marginTop: 6, border: '1px solid #e5e7eb', borderRadius: 4, background: '#fff' }}>
                    {bookPatientResults.map(p => (
                      <div key={p.id} onClick={() => { setSelectedBookPatient(p); setBookPatientResults([]) }}
                        style={{ padding: '8px 12px', cursor: 'pointer', borderBottom: '1px solid #f3f4f6', fontSize: 14 }}
                        onMouseOver={e => (e.currentTarget.style.background = '#f9fafb')}
                        onMouseOut={e => (e.currentTarget.style.background = '#fff')}>
                        <strong>{p.full_name}</strong>
                        <span style={{ color: '#6b7280', marginLeft: 8, fontSize: 13 }}>{p.email}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          <div style={{ marginBottom: 12, padding: 12, background: '#f9fafb', borderRadius: 6, border: '1px solid #e5e7eb' }}>
            <label style={{ fontSize: 13, fontWeight: 600 }}>Step 2 — Select Doctor, Date & Slot</label>
            <div style={{ display: 'flex', gap: 12, marginTop: 8, flexWrap: 'wrap' }}>
              <select value={bookDoctorId}
                onChange={e => { setBookDoctorId(Number(e.target.value)); setSlotId(null) }}
                style={{ padding: 7, minWidth: 200 }}>
                <option value="">Select doctor…</option>
                {doctors.map(d => <option key={d.id} value={d.id}>{d.full_name} — {d.specialization}</option>)}
              </select>
              <input type="date" value={bookDate}
                onChange={e => { setBookDate(e.target.value); setSlotId(null) }}
                min={new Date().toISOString().split('T')[0]}
                style={{ padding: 7 }} />
            </div>
            {bookDoctorId && bookDate && (
              <div style={{ marginTop: 8 }}>
                <label style={{ fontSize: 13, color: '#6b7280' }}>Available slots:</label>
                <SlotPicker doctorId={Number(bookDoctorId)} date={bookDate} onSelect={setSlotId} selectedSlotId={slotId} />
              </div>
            )}
          </div>

          <div style={{ marginBottom: 24 }}>
            <button onClick={handleBook} disabled={booking}
              style={{ padding: '8px 24px', background: '#2563eb', color: '#fff', border: 'none', borderRadius: 4, fontSize: 14 }}>
              {booking ? 'Booking…' : 'Confirm Booking'}
            </button>
            {bookMsg && (
              <span style={{ marginLeft: 12, fontSize: 14, color: bookMsg.includes('booked') ? 'green' : 'red' }}>
                {bookMsg}
              </span>
            )}
          </div>

          <h3>All Appointments</h3>
          {appointments.length === 0
            ? <p style={{ color: '#6b7280' }}>No appointments found.</p>
            : appointments.map(a => (
              <div key={a.id}>
                <AppointmentCard appt={a} role="staff" onRefresh={fetchAppointments} />
                {a.ai_summary && (
                  <div style={{ marginTop: -6, marginBottom: 10 }}>
                    <button
                      onClick={() => setExpandedSummary(expandedSummary === a.id ? null : a.id)}
                      style={{ fontSize: 12, padding: '3px 10px', border: '1px solid #d1d5db', borderRadius: 4, background: '#fff', cursor: 'pointer' }}
                    >
                      {expandedSummary === a.id ? 'Hide Summary' : 'View Visit Summary'}
                    </button>
                    {expandedSummary === a.id && (
                      <div style={{
                        marginTop: 8,
                        padding: 14,
                        background: '#f0fdf4',
                        border: '1px solid #bbf7d0',
                        borderRadius: 6,
                        fontSize: 14,
                        lineHeight: 1.7,
                        color: '#14532d',
                        whiteSpace: 'pre-wrap',
                      }}>
                        {a.ai_summary}
                      </div>
                    )}
                  </div>
                )}
              </div>
            ))
          }
        </>
      )}

      {/* PATIENTS TAB */}
      {tab === 'patients' && (
        <>
          <div style={{ display: 'flex', gap: 8, marginBottom: 16 }}>
            <input placeholder="Search by name… (leave blank for all)" value={nameSearch}
              onChange={e => setNameSearch(e.target.value)} style={{ padding: 7, flex: 1 }}
              onKeyDown={e => e.key === 'Enter' && searchPatients(nameSearch || undefined)} />
            <button onClick={() => searchPatients(nameSearch || undefined)} style={{ padding: '7px 16px' }}>Search</button>
            {nameSearch && <button onClick={() => { setNameSearch(''); searchPatients() }} style={{ padding: '7px 12px' }}>Clear</button>}
          </div>

          {patientError && (
            <p style={{ color: '#dc2626', fontSize: 14, marginBottom: 12 }}>{patientError}</p>
          )}

          {selectedPatient ? (
            <>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  <button onClick={() => { setSelectedPatient(null); setRedFlags(null) }} style={{ fontSize: 13 }}>← Back</button>
                  <h3 style={{ margin: 0 }}>{selectedPatient.full_name}</h3>
                </div>
                <button
                  onClick={() => checkRedFlags(selectedPatient.id)}
                  disabled={redFlagLoading}
                  style={{ fontSize: 13, padding: '5px 14px', background: '#fff7ed', border: '1px solid #fed7aa', borderRadius: 4, cursor: 'pointer' }}
                >
                  {redFlagLoading ? 'Checking…' : 'Check Red Flags'}
                </button>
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

              <PatientForm patient={selectedPatient} onSaved={() => searchPatients()} />
            </>
          ) : (
            patients.length === 0
              ? <p style={{ color: '#6b7280' }}>No patients found.</p>
              : patients.map(p => (
                <div key={p.id} onClick={() => { setSelectedPatient(p); setRedFlags(null) }}
                  style={{ padding: 12, border: '1px solid #e5e7eb', borderRadius: 6, marginBottom: 8, cursor: 'pointer' }}>
                  <strong>{p.full_name}</strong>
                  <span style={{ fontSize: 13, color: '#6b7280', marginLeft: 10 }}>{p.email}</span>
                </div>
              ))
          )}
        </>
      )}

      {/* SLOTS TAB */}
      {tab === 'slots' && (
        <>
          <h3>Create Doctor Slots</h3>
          <div style={{ display: 'flex', gap: 12, marginBottom: 12, flexWrap: 'wrap' }}>
            <select value={slotDoctorId} onChange={e => setSlotDoctorId(Number(e.target.value))}
              style={{ padding: 7, minWidth: 200 }}>
              <option value="">Select doctor…</option>
              {doctors.map(d => <option key={d.id} value={d.id}>{d.full_name}</option>)}
            </select>
            <input type="date" value={slotDate} onChange={e => setSlotDate(e.target.value)}
              min={new Date().toISOString().split('T')[0]} style={{ padding: 7 }} />
          </div>
          <p style={{ fontSize: 13, color: '#6b7280', marginBottom: 6 }}>Select time slots (30-min blocks):</p>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
            {TIME_OPTIONS.map(t => (
              <button key={t} onClick={() => toggleTime(t)}
                style={{
                  padding: '5px 12px', fontSize: 13, borderRadius: 4,
                  border: selectedTimes.includes(t) ? '2px solid #2563eb' : '1px solid #d1d5db',
                  background: selectedTimes.includes(t) ? '#eff6ff' : '#fff',
                }}>
                {t}
              </button>
            ))}
          </div>
          <div style={{ marginTop: 14 }}>
            <button onClick={handleCreateSlots}
              disabled={creatingSlots || !slotDoctorId || !slotDate || !selectedTimes.length}
              style={{ padding: '7px 20px', background: '#16a34a', color: '#fff', border: 'none', borderRadius: 4 }}>
              {creatingSlots ? 'Creating…' : `Create ${selectedTimes.length} Slot(s)`}
            </button>
            {slotMsg && <span style={{ marginLeft: 10, fontSize: 13 }}>{slotMsg}</span>}
          </div>
        </>
      )}
    </div>
  )
}
