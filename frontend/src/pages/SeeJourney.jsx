import { useEffect, useState } from 'react'
import { api, dmy, hhmm, today } from '../api'
import RouteTable from '../components/RouteTable'

const code = (v) => v.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 6)
const AFTER_RE = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?$/

export default function SeeJourney({ initial }) {
  const start = initial || {}
  const [from, setFrom] = useState(code(start.from || ''))
  const [to, setTo] = useState(code(start.to || ''))
  const [date, setDate] = useState(today())
  const [after, setAfter] = useState(AFTER_RE.test(start.after || '') ? start.after : '')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [found, setFound] = useState(null)
  const [run, setRun] = useState(0)

  const go = async (body) => {
    setError('')
    setBusy(true)
    try {
      setFound(await api('/routes', body))
      setRun((r) => r + 1)
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const search = () => {
    if (from.length < 2 || to.length < 2) { setError('Enter two station codes, for example NDLS and CNB.'); return }
    setAfter('')
    go({ from, to, date })
  }

  useEffect(() => {
    if (after && from.length >= 2 && to.length >= 2) go({ from, to, after })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return (
    <section>
      <h2>See Journey</h2>
      <div className="stations">
        <div>
          <label htmlFor="s1">Station 1</label>
          <input id="s1" value={from} onChange={(e) => setFrom(code(e.target.value))} placeholder="e.g. NDLS" />
        </div>
        <div className="arrow" aria-hidden="true">→</div>
        <div>
          <label htmlFor="s2">Station 2</label>
          <input id="s2" value={to} onChange={(e) => setTo(code(e.target.value))} placeholder="e.g. BSB" />
        </div>
      </div>
      <div className="field narrow">
        <label htmlFor="sd">Journey date</label>
        <input id="sd" type="date" value={date} min={today()} onChange={(e) => setDate(e.target.value)} />
      </div>
      <button onClick={search} disabled={busy}>{busy ? 'Searching…' : 'Find out'}</button>
      <p className="muted small">
        {busy
          ? 'A first search for a new station pair can take up to 20 seconds while new trains are loaded.'
          : 'Use station codes. Direct trains search live; connecting routes use stored schedules due to current API limits.'}
      </p>

      {error && <div className="msg err" role="alert">{error}</div>}
      {after && found && (
        <p className="msg">
          Showing trains from {from} to {to} after your predicted arrival around {hhmm(after)} on {dmy(after)},
          allowing 10 minutes to change trains.
        </p>
      )}

      {found && (
        <>
          {found.added > 0 && (
            <p className="msg ok">Loaded {found.added} new train{found.added > 1 ? 's' : ''} into the timetable for this search.</p>
          )}
          {found.note && <p className="muted small">{found.note}</p>}
          {found.options.length
            ? <RouteTable key={run} options={found.options} />
            : <p className="muted">No routes found ({found.trains_searched} trains in the timetable).</p>}
        </>
      )}
    </section>
  )
}