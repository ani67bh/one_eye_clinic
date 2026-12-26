import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import api from '../services/api'

const PATIENTS = ['Priya Sharma', 'Arjun Mehta', 'Sunita Verma', 'Rahul Nair']
const TESTS    = ['', 'HbA1c', 'Blood Sugar (Fasting)', 'Eye Pressure (IOP)', 'Visual Acuity', 'Fundus Photography', 'CBC (Complete Blood Count)']

export default function LabResults() {
  const navigate = useNavigate()
  const [patient, setPatient] = useState('')
  const [test, setTest]       = useState('')
  const [result, setResult]   = useState('')
  const [loading, setLoading] = useState(false)

  async function fetchResults() {
    if (!patient) return
    setLoading(true)
    setResult('')
    try {
      const msg = test
        ? `Get lab results for ${patient} for ${test}`
        : `Get all lab results for ${patient}`
      const { data } = await api.post('/agent/chat', {
        message: msg,
        session_id: `lab-${patient}-${Date.now()}`,
      })
      setResult(data.reply)
    } catch {
      setResult('Error fetching results.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{ maxWidth: 700, margin: '0 auto', padding: 32, fontFamily: 'system-ui, sans-serif' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 24 }}>
        <div>
          <h2 style={{ margin: 0, fontSize: 22 }}>🧪 City Care Lab Results</h2>
          <p style={{ margin: '4px 0 0', color: '#64748b', fontSize: 13 }}>Powered by City Care Lab MCP Server</p>
        </div>
        <button onClick={() => navigate('/staff')}
          style={{ background: '#f1f5f9', border: '1px solid #e2e8f0', padding: '6px 14px', borderRadius: 6, cursor: 'pointer', fontSize: 13 }}>
          ← Back
        </button>
      </div>

      <div style={{ background: '#fff', border: '1px solid #e2e8f0', borderRadius: 10, padding: 20, marginBottom: 20 }}>
        <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
          <div style={{ flex: 1, minWidth: 200 }}>
            <label style={{ fontSize: 12, color: '#64748b', display: 'block', marginBottom: 4 }}>Patient</label>
            <select value={patient} onChange={e => setPatient(e.target.value)}
              style={{ width: '100%', padding: '8px 10px', border: '1px solid #cbd5e1', borderRadius: 6, fontSize: 14 }}>
              <option value="">Select patient…</option>
              {PATIENTS.map(p => <option key={p} value={p}>{p}</option>)}
            </select>
          </div>
          <div style={{ flex: 1, minWidth: 200 }}>
            <label style={{ fontSize: 12, color: '#64748b', display: 'block', marginBottom: 4 }}>Test (optional)</label>
            <select value={test} onChange={e => setTest(e.target.value)}
              style={{ width: '100%', padding: '8px 10px', border: '1px solid #cbd5e1', borderRadius: 6, fontSize: 14 }}>
              {TESTS.map(t => <option key={t} value={t}>{t || 'All tests'}</option>)}
            </select>
          </div>
          <div style={{ display: 'flex', alignItems: 'flex-end' }}>
            <button onClick={fetchResults} disabled={!patient || loading}
              style={{ padding: '8px 20px', background: '#16a34a', color: '#fff', border: 'none', borderRadius: 6, cursor: 'pointer', fontSize: 14, fontWeight: 600 }}>
              {loading ? 'Loading…' : 'Fetch Results'}
            </button>
          </div>
        </div>
      </div>

      {result && (
        <div style={{ background: '#f0fdf4', border: '1px solid #bbf7d0', borderRadius: 10, padding: 20 }}>
          <strong style={{ fontSize: 12, textTransform: 'uppercase', color: '#166534', letterSpacing: '0.05em', display: 'block', marginBottom: 10 }}>
            Results from City Care Lab
          </strong>
          {(() => {
            const isBulletList = result.trim().startsWith('*') || result.trim().startsWith('-')
            const blocks = isBulletList
              ? result.split(/\n(?=\s*[\*\-])/).map(s => s.replace(/^\s*[\*\-]\s*/, '').trim()).filter(s => s.length > 0)
              : result.split(/\n(?=\s*[✅⚠️])|(?:\n\n+)/).map(s => s.trim()).filter(s => s.length > 0)
            return blocks.map((block, i) => (
              <div key={i} style={{
                padding: '10px 14px',
                background: '#fff',
                border: '1px solid #bbf7d0',
                borderRadius: 6,
                fontSize: 13,
                lineHeight: 1.8,
                color: '#14532d',
                fontFamily: 'system-ui, sans-serif',
                marginBottom: i < blocks.length - 1 ? 10 : 0,
              }}
                dangerouslySetInnerHTML={{ __html: block.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>') }}
              />
            ))
          })()}
        </div>
      )}
    </div>
  )
}
