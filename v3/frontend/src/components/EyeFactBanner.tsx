import { useEffect, useState } from 'react'
import api from '../services/api'

const FALLBACK_FACTS = [
  'The human eye can distinguish approximately 10 million different colours.',
  'Regular eye exams can detect glaucoma early, before any vision loss occurs.',
  'The cornea is one of the few tissues in the body that contains no blood vessels.',
  'Blinking keeps the eye surface moist and clears away small dust particles — adults blink about 15–20 times per minute.',
  'UV exposure is a leading risk factor for cataracts; wearing sunglasses outdoors reduces long-term risk significantly.',
  'The retina contains about 120 million rod cells for low-light vision and 6–7 million cone cells for colour vision.',
]

function randomFallback() {
  return FALLBACK_FACTS[Math.floor(Math.random() * FALLBACK_FACTS.length)]
}

export default function EyeFactBanner() {
  const [fact, setFact] = useState(randomFallback)
  const [refreshing, setRefreshing] = useState(false)

  async function fetchFact(showSpinner = false) {
    if (showSpinner) setRefreshing(true)
    try {
      const { data } = await api.get('/ai/eye-fact')
      setFact(data.fact)
    } catch {
      setFact(randomFallback())
    } finally {
      if (showSpinner) setRefreshing(false)
    }
  }

  useEffect(() => { fetchFact(false) }, [])

  return (
    <div style={{
      background: '#eff6ff',
      border: '1px solid #bfdbfe',
      borderRadius: 8,
      padding: '12px 16px',
      marginBottom: 24,
      display: 'flex',
      alignItems: 'flex-start',
      gap: 12,
    }}>
      <div style={{ flex: 1 }}>
        <span style={{
          fontSize: 11,
          fontWeight: 700,
          color: '#1d4ed8',
          textTransform: 'uppercase',
          letterSpacing: '0.07em',
        }}>
          Eye Health Fact
        </span>
        <p style={{ margin: '4px 0 0', fontSize: 14, color: '#1e3a5f', lineHeight: 1.6 }}>
          {fact}
        </p>
      </div>
      <button
        onClick={() => fetchFact(true)}
        disabled={refreshing}
        style={{
          fontSize: 12,
          padding: '4px 10px',
          border: '1px solid #93c5fd',
          background: '#fff',
          borderRadius: 4,
          cursor: refreshing ? 'not-allowed' : 'pointer',
          whiteSpace: 'nowrap',
          flexShrink: 0,
        }}
      >
        {refreshing ? 'Loading…' : 'New fact'}
      </button>
    </div>
  )
}
