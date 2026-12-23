import { useEffect, useState } from 'react'
import { useAuth } from '../context/AuthContext'
import { useNavigate } from 'react-router-dom'
import api from '../services/api'
import AppointmentCard from '../components/AppointmentCard'
import SlotPicker from '../components/SlotPicker'
import EyeFactBanner from '../components/EyeFactBanner'

interface Doctor { id: number; full_name: string; specialization: string }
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

export default function PatientDashboard() {
  const { fullName, logout } = useAuth()
  const navigate = useNavigate()

  const [appointments, setAppointments] = useState<Appointment[]>([])
  const [doctors, setDoctors] = useState<Doctor[]>([])
  const [doctorsError, setDoctorsError] = useState('')

  const [doctorId, setDoctorId] = useState<number | ''>('')
  const [bookDate, setBookDate] = useState('')
  const [slotId, setSlotId] = useState<number | null>(null)
  const [booking, setBooking] = useState(false)
  const [bookMsg, setBookMsg] = useState('')

  const [expandedSummary, setExpandedSummary] = useState<number | null>(null)

  const [apptLoading, setApptLoading] = useState(false)

  function fetchAppointments() {
    setApptLoading(true)
    api.get('/appointments')
      .then(r => setAppointments(r.data))
      .catch(() => {})
      .finally(() => setApptLoading(false))
  }

  useEffect(() => {
    fetchAppointments()
    api.get('/doctors')
      .then(r => setDoctors(r.data))
      .catch(() => setDoctorsError('Could not load doctors. Please refresh the page.'))

    window.addEventListener('focus', fetchAppointments)
    return () => window.removeEventListener('focus', fetchAppointments)
  }, [])

  const selectedDoctor = doctors.find(d => d.id === doctorId)

  async function handleBook() {
    if (!doctorId) { setBookMsg('Please select a doctor.'); return }
    if (!bookDate) { setBookMsg('Please select a date.'); return }
    if (!slotId) { setBookMsg('Please select an available time slot.'); return }

    setBooking(true); setBookMsg('')
    try {
      await api.post('/appointments', { timeslot_id: slotId })
      setBookMsg('Appointment booked successfully!')
      setSlotId(null)
      fetchAppointments()
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      setBookMsg(msg || 'Booking failed. Please try again.')
    } finally {
      setBooking(false)
    }
  }

  function handleLogout() { logout(); navigate('/login') }

  const boxStyle = {
    padding: 14,
    background: '#f9fafb',
    border: '1px solid #e5e7eb',
    borderRadius: 6,
    marginBottom: 10,
  }

  const stepLabelStyle = { fontSize: 13, fontWeight: 600 as const, marginBottom: 8, display: 'block' as const }

  return (
    <div style={{ maxWidth: 700, margin: '0 auto', padding: 24 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <h2>Welcome, {fullName}</h2>
        <button onClick={handleLogout}>Logout</button>
      </div>

      <EyeFactBanner />

      {/* BOOKING SECTION */}
      <section style={{ marginBottom: 32 }}>
        <h3 style={{ marginBottom: 12 }}>Book an Appointment</h3>

        <div style={boxStyle}>
          <span style={stepLabelStyle}>Step 1 — Choose a Doctor</span>
          {doctorsError
            ? <p style={{ color: 'red', fontSize: 14 }}>{doctorsError}</p>
            : doctors.length === 0
              ? <p style={{ fontSize: 14, color: '#6b7280' }}>Loading doctors…</p>
              : (
                <select
                  value={doctorId}
                  onChange={e => { setDoctorId(Number(e.target.value) || ''); setSlotId(null); setBookMsg('') }}
                  style={{ padding: 8, width: '100%', fontSize: 14 }}
                >
                  <option value="">— Select a doctor —</option>
                  {doctors.map(d => (
                    <option key={d.id} value={d.id}>{d.full_name} — {d.specialization}</option>
                  ))}
                </select>
              )
          }
        </div>

        {doctorId && (
          <div style={boxStyle}>
            <span style={stepLabelStyle}>Step 2 — Choose a Date for {selectedDoctor?.full_name}</span>
            <input
              type="date"
              value={bookDate}
              min={new Date().toISOString().split('T')[0]}
              onChange={e => { setBookDate(e.target.value); setSlotId(null); setBookMsg('') }}
              style={{ padding: 8, fontSize: 14, width: 180 }}
            />
          </div>
        )}

        {doctorId && bookDate && (
          <div style={boxStyle}>
            <span style={stepLabelStyle}>Step 3 — Choose an Available Time Slot</span>
            <SlotPicker
              doctorId={Number(doctorId)}
              date={bookDate}
              onSelect={id => { setSlotId(id); setBookMsg('') }}
              selectedSlotId={slotId}
            />
            {slotId && (
              <p style={{ fontSize: 13, color: '#2563eb', marginTop: 8 }}>
                Selected: {bookDate} — <strong>slot confirmed</strong>, click below to book.
              </p>
            )}
          </div>
        )}

        {doctorId && bookDate && (
          <div>
            <button
              onClick={handleBook}
              disabled={booking || !slotId}
              style={{
                padding: '9px 28px',
                background: slotId ? '#2563eb' : '#93c5fd',
                color: '#fff',
                border: 'none',
                borderRadius: 4,
                fontSize: 14,
                cursor: slotId ? 'pointer' : 'not-allowed',
              }}
            >
              {booking ? 'Booking…' : 'Confirm Booking'}
            </button>
            {bookMsg && (
              <span style={{
                marginLeft: 12,
                fontSize: 14,
                color: bookMsg.includes('successfully') ? '#16a34a' : '#dc2626',
              }}>
                {bookMsg}
              </span>
            )}
          </div>
        )}
      </section>

      {/* APPOINTMENTS LIST */}
      <section>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 12 }}>
          <h3 style={{ margin: 0 }}>My Appointments</h3>
          <button
            onClick={fetchAppointments}
            disabled={apptLoading}
            style={{ fontSize: 13, padding: '4px 12px', background: '#f9fafb', border: '1px solid #d1d5db', borderRadius: 4, cursor: 'pointer', color: '#374151' }}
          >
            {apptLoading ? 'Refreshing…' : '↻ Refresh'}
          </button>
        </div>
        {appointments.length === 0
          ? <p style={{ color: '#6b7280' }}>No appointments yet.</p>
          : appointments.map(a => (
            <div key={a.id}>
              <AppointmentCard appt={a} role="patient" onRefresh={fetchAppointments} />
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
      </section>
    </div>
  )
}
