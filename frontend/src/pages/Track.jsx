import { useEffect, useRef, useState } from 'react'
import { api, hhmm, maskEmail, today, ymd } from '../api'
import { suggestEmail } from '../emailHint'
import CodeGate from '../components/CodeGate'
import RouteTable from '../components/RouteTable'
import TrackingPanel from '../components/TrackingPanel'

const blankLeg = () => ({ train: '', from: '', to: '', transfer: '', stops: [], note: '', bad: false })
const clean = (v) => v.toUpperCase().replace(/[^A-Z0-9]/g, '').slice(0, 6)
const LABEL = { safe: 'Safe', tight: 'Tight', missed: 'Likely missed' }

const hasStop = (l, c) => l.stops.some((s) => s.code === c)
const gap = (legs, i) =>
  i > 0 && legs[i].from.length >= 2 && legs[i - 1].to.length >= 2 && legs[i].from !== legs[i - 1].to
const transferOk = (legs, i) =>
  !gap(legs, i) || (Number(legs[i].transfer) >= 1 && Number(legs[i].transfer) <= 360)

function stationIssue(l, key) {
  const v = l[key]
  if (!v || !l.stops.length) return ''
  return l.stops.some((s) => s.code.startsWith(v)) ? '' : `${v} is not a stop of this train.`
}

function orderIssue(l) {
  if (!l.stops.length || !hasStop(l, l.from) || !hasStop(l, l.to)) return ''
  const codes = l.stops.map((s) => s.code)
  return codes.indexOf(l.from) >= codes.indexOf(l.to)
    ? 'The boarding station must come before the getting-off station on this train.'
    : ''
}

const legReady = (l) =>
  l.train.length === 5 && l.from.length >= 2 && l.to.length >= 2 &&
  (!l.stops.length || (hasStop(l, l.from) && hasStop(l, l.to) && !orderIssue(l)))

function liveLine(leg) {
  if (!leg.live) return 'Timetable only, no live data for this date'
  const mins = Math.round(leg.arrival_delay)
  if (leg.live_status === 'running') {
    return `Live (running): about ${mins} min late at arrival${leg.delay_basis === 'estimate' ? ' (estimate)' : ''}`
  }
  return `Train has not started (${leg.live_status || 'status unknown'}). RailRadar’s estimate: about ${mins} min late at arrival.`
}

function Close({ onClick, label = 'Dismiss' }) {
    return <button className="close" aria-label={label} title={label} onClick={onClick}>×</button>
  }


function LegCard({ leg, onClose }) {
if (!leg.ok) {
    return (
    <div className="card bad">
        {leg.train ? `Train ${leg.train}: ` : ''}{leg.error}
        <Close onClick={onClose} />
    </div>
    )
}
return (
    <div className="card">
    <Close onClick={onClose} />
    <div className="title">{leg.name || leg.train} <span className="muted">({leg.train})</span></div>
    <div>{leg.from} → {leg.to} on {ymd(leg.scheduled_departure)}</div>
    <div className="times">
        <span>Departs {hhmm(leg.scheduled_departure)}{leg.boarding_delay > 0 && <b> → {hhmm(leg.predicted_departure)}</b>}</span>
        <span>Arrives {hhmm(leg.scheduled_arrival)}{leg.arrival_delay > 0 && <b> → {hhmm(leg.predicted_arrival)}</b>}</span>
    </div>
    {!leg.runs && <div className="warn">This train does not run on that date.</div>}
    <div className="muted small">{liveLine(leg)}</div>
    </div>
)
}  

function Verdict({ data }) {
    const [alts, setAlts] = useState({})
    const [gone, setGone] = useState({})
    const hide = (k) => setGone((g) => ({ ...g, [k]: true }))
    const finalTo = data.legs.filter((l) => l.ok).at(-1)?.to
  
    const loadAlts = async (i, c) => {
      setAlts((a) => ({ ...a, [i]: { loading: true } }))
      try {
        const out = await api('/routes', { from: c.station, to: finalTo, after: c.predicted_arrival })
        setAlts((a) => ({ ...a, [i]: { options: out.options, added: out.added, note: out.note } }))
      } catch (e) {
        setAlts((a) => ({ ...a, [i]: { error: e.message } }))
      }
    }
  
    return (
      <section>
        {data.legs.map((l, i) => (
          gone[`l${i}`] ? null : <LegCard key={i} leg={l} onClose={() => hide(`l${i}`)} />
        ))}
        {data.connections.map((c, i) => {
          if (gone[`c${i}`]) return null
          if (!c.ok) {
            return <div className="card bad" key={i}>{c.error}<Close onClick={() => hide(`c${i}`)} /></div>
          }
          const buf = c.buffer_min ?? 10
          const differ = c.to_station && c.to_station !== c.station
          const kind = differ ? `${buf}-minute travel time` : `${buf}-minute change time`
          const place = differ ? `from ${c.station} to ${c.to_station}` : `at ${c.station}`
          const spare = c.slack_min > 360
            ? `Long wait of about ${Math.round(c.slack_min / 60)} hours`
            : c.slack_min >= 0
              ? `${c.slack_min} min to spare after the ${kind}`
              : `${-c.slack_min} min short of the ${kind}`
          const lateWord = c.from_status && c.from_status !== 'running' ? 'is estimated to be' : 'is running'
          const alt = alts[i]
          return (
            <div className={`card conn ${c.status}`} key={i}>
              <Close onClick={() => hide(`c${i}`)} />
              <div className="title">{LABEL[c.status]} connection {place}</div>
              {c.from_live && c.from_delay > 0 && (
                <div>{c.from_train} {lateWord} about {Math.round(c.from_delay)} min late.</div>
              )}
              {c.next_train_delay > 0 && (
                <div>{c.to_train} is also running about {Math.round(c.next_train_delay)} min late; we counted half of that.</div>
              )}
              <div>{c.from_train} arrives about {hhmm(c.predicted_arrival)}; {c.to_train} leaves about {hhmm(c.next_departure)}.</div>
              <div className="muted small">{spare}</div>
              {c.status !== 'safe' && finalTo && !alt && (
                <button className="ghost" onClick={() => loadAlts(i, c)}>See alternate journey options</button>
              )}
              {alt?.loading && <p className="muted">Searching… new trains may be loaded, which can take up to 20 seconds.</p>}
              {alt?.error && <div className="msg err">{alt.error}</div>}
              {alt?.options && (
                <>
                  {alt.added > 0 && <p className="muted small">Loaded {alt.added} new train{alt.added > 1 ? 's' : ''} for this search.</p>}
                  {alt.note && <p className="muted small">{alt.note}</p>}
                  {alt.options.length
                    ? <><h4>Other ways to reach {finalTo} from {c.station}</h4><RouteTable options={alt.options} /></>
                    : <p className="muted">No other trains found within the next 24 hours.</p>}
                </>
              )}
            </div>
          )
        })}
      </section>
    )
  }


export default function Track({ stopId = '' }) {
  const [date, setDate] = useState(today())
  const [legs, setLegs] = useState([blankLeg()])
  const [email, setEmail] = useState('')
  const [emailState, setEmailState] = useState('idle')
  const [emailMsg, setEmailMsg] = useState('')
  const [result, setResult] = useState(null)
  const [tracked, setTracked] = useState(false)
  const [run, setRun] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [token, setToken] = useState('')
  const [journeys, setJourneys] = useState([])
  const [stopJourneys, setStopJourneys] = useState(null)
  const [gate, setGate] = useState(0)
  const [panelOpen, setPanelOpen] = useState(Boolean(stopId))
  const [busyId, setBusyId] = useState('')
  const [panelNote, setPanelNote] = useState(
    stopId ? 'You opened a stop link from a RailRelay alert. Press “Stop tracking” on the journey you want to stop.' : '',
  )
  const [stopMsg, setStopMsg] = useState('')
  const panelRef = useRef(null)

  const cleanEmail = email.trim().toLowerCase()
  const suggestion = emailState !== 'confirmed' ? suggestEmail(cleanEmail) : null
  const canManage = emailState === 'confirmed' || Boolean(stopId)
  const count = token ? journeys.length : (stopJourneys ? stopJourneys.length : null)

  useEffect(() => {
    try {
      localStorage.removeItem('trackerEmail')
      localStorage.removeItem('railrelayTracked')
    } catch { /* ignore */ }
    if (!stopId) return
    window.history.replaceState(null, '', window.location.pathname)
    api('/journeys/lookup', { ids: [stopId] })
      .then((out) => {
        setStopJourneys(out.journeys)
        if (!out.journeys.length) setPanelNote('That journey is already stopped or has finished.')
        setTimeout(() => panelRef.current?.scrollIntoView({ behavior: 'smooth' }), 300)
      })
      .catch((e) => setError(e.message))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    if (emailState !== 'pending') return undefined
    let tries = 0
    const id = setInterval(async () => {
      tries += 1
      try {
        const { status } = await api(`/email/status?email=${encodeURIComponent(cleanEmail)}`)
        if (status === 'confirmed') setEmailState('confirmed')
      } catch { /* keep waiting */ }
      if (tries > 150) clearInterval(id)
    }, 4000)
    return () => clearInterval(id)
  }, [emailState, cleanEmail])

  const loadMine = async (tok) => {
    try {
      const out = await api('/journeys/mine', { email: cleanEmail, token: tok })
      setJourneys(out.journeys)
      return true
    } catch (e) {
      if (e.data?.needsCode) { setToken(''); setJourneys([]) } else setError(e.message)
      return false
    }
  }

  const verify = async () => {
    setEmailMsg('')
    setEmailState('sending')
    try {
      const { status } = await api('/email/subscribe', { email: cleanEmail })
      if (status === 'confirmed') setEmailState('confirmed')
      else {
        setEmailState('pending')
        if (status === 'wait') setEmailMsg('A confirmation email was sent a moment ago. You can ask for another in a minute.')
      }
    } catch (e) {
      setEmailState('error')
      setEmailMsg(e.message)
    }
  }

  const changeEmail = (value) => {
    setEmail(value)
    setEmailState('idle')
    setEmailMsg('')
    setToken('')
    setJourneys([])
    setGate(0)
  }

  const setLeg = (i, patch) => setLegs((ls) => ls.map((l, k) => (k === i ? { ...l, ...patch } : l)))

  const setTo = (i, value) => setLegs((ls) => ls.map((l, k) => {
    if (k === i) return { ...l, to: value }
    if (k === i + 1 && (l.from === '' || l.from === ls[i].to)) return { ...l, from: value }
    return l
  }))

  const lookup = async (i, no) => {
    setLeg(i, { train: no, stops: [], note: no.length === 5 ? 'Looking up…' : '', bad: false })
    if (no.length !== 5) return
    try {
      const t = await api(`/trains/${no}`)
      setLegs((ls) => ls.map((l, k) => {
        if (k !== i || l.train !== no) return l
        const prevTo = i > 0 ? ls[i - 1].to : ''
        const fromGuess = t.stops.some((s) => s.code === prevTo) ? prevTo : ''
        return { ...l, stops: t.stops, note: '', bad: false, from: l.from || fromGuess }
      }))
    } catch (e) {
      setLegs((ls) => ls.map((l, k) => (k === i && l.train === no ? { ...l, note: e.message, bad: true } : l)))
    }
  }

  const plan = () => ({
    date,
    legs: legs.map((l, i) => ({
      train: l.train,
      from: l.from,
      to: l.to,
      ...(gap(legs, i) ? { transfer: Number(l.transfer) } : {}),
    })),
  })
  const ready = legs.every((l, i) => legReady(l) && transferOk(legs, i))
  const farDate = Math.abs((new Date(date) - new Date(today())) / 86400000) > 1
  const notReadyMsg = 'Fill in every train number, both station codes, and the travel time wherever the stations differ.'

  const check = async () => {
    setError('')
    if (!ready) { setError(notReadyMsg); return }
    setBusy(true)
    try {
      setResult(await api('/journey', plan()))
      setRun((r) => r + 1)
    } catch (e) { setError(e.message) } finally { setBusy(false) }
  }

  const doTrack = async (tok) => {
    setBusy(true)
    try {
      await api('/journeys', { ...plan(), email: cleanEmail, token: tok })
      setTracked(true)
      await loadMine(tok)
    } catch (e) {
      if (e.data?.needsCode) {
        setToken('')
        setGate((g) => g + 1)
      } else {
        setError(e.message)
        if (/already tracking/i.test(e.message)) {
          await loadMine(tok)
          setPanelOpen(true)
        }
      }
    } finally { setBusy(false) }
  }

  const track = () => {
    setError(''); setStopMsg(''); setTracked(false)
    if (!ready) { setError(notReadyMsg); return }
    if (emailState !== 'confirmed') { setError('Confirm your email first using the Verify button.'); return }
    if (!token) { setGate((g) => g + 1); return }
    doTrack(token)
  }

  const stopOne = async (id) => {
    setBusyId(id); setStopMsg(''); setError('')
    try {
      const out = await api(`/journeys/${id}/stop`, {})
      setStopMsg(out.stopped ? 'Stopped tracking that journey.' : 'That journey was already stopped.')
      setJourneys((js) => js.filter((j) => j.journeyId !== id))
      setStopJourneys((js) => (js ? js.filter((j) => j.journeyId !== id) : js))
      setTracked(false)
    } catch (e) { setError(e.message) } finally { setBusyId('') }
  }

  return (
    <section>
      <h2>Add Journey</h2>

      <div className="field narrow">
        <label htmlFor="jd">Journey date</label>
        <input id="jd" type="date" value={date} onChange={(e) => setDate(e.target.value)} />
        {farDate && <div className="hint">Live delays are only available from about a day before travel. This date will use the timetable only.</div>}
      </div>

      <div className="field">
        <label htmlFor="em">Verify Email</label>
        <div className="inline">
          <input id="em" type="email" value={email} autoComplete="off" onChange={(e) => changeEmail(e.target.value)} />
          <button className="ghost" onClick={verify} disabled={!email.includes('@') || emailState === 'sending'}>Verify</button>
        </div>
        {suggestion && (
          <div className="hint">
            Did you mean <b>{suggestion}</b>?{' '}
            <button className="link" onClick={() => changeEmail(suggestion)}>Use this</button>
          </div>
        )}
        {emailState === 'sending' && <div className="hint">Sending…</div>}
        {emailState === 'pending' && (
          <div className="hint">
            We sent an email from AWS Notifications to {maskEmail(cleanEmail)}. Open it and click “Confirm subscription”
            (check spam too). This page updates by itself.{emailMsg && ` ${emailMsg}`}
          </div>
        )}
        {emailState === 'confirmed' && <div className="hint ok">✓ Email confirmed. Alerts for this journey will go to {maskEmail(cleanEmail)}.</div>}
        {emailState === 'error' && <div className="hint bad">{emailMsg}</div>}
      </div>

      {legs.map((l, i) => {
        const issue = stationIssue(l, 'from') || stationIssue(l, 'to') || orderIssue(l)
        const prev = legs[i - 1]
        return (
          <div className="legblock" key={i}>
            {gap(legs, i) && (
              <div className="field narrow transfer">
                <label>Travel time {prev.to} → {l.from} (minutes)</label>
                <input inputMode="numeric" value={l.transfer} placeholder="e.g. 60"
                  onChange={(e) => setLeg(i, { transfer: e.target.value.replace(/\D/g, '').slice(0, 3) })} />
                <div className="hint">
                  How long you need to get from {prev.to} to {l.from}, with a safety margin. This replaces the usual
                  10-minute change time for this connection.
                </div>
              </div>
            )}
            <div className="legrow">
              <div>
                <label>Train Number</label>
                <input inputMode="numeric" value={l.train}
                  onChange={(e) => lookup(i, e.target.value.replace(/\D/g, '').slice(0, 5))} />
              </div>
              <div>
                <label>Boarding Station</label>
                <input list={`stops-${i}`} value={l.from} placeholder="e.g. NDLS"
                  onChange={(e) => setLeg(i, { from: clean(e.target.value) })} />
              </div>
              <div>
                <label>Getting Off Station</label>
                <input list={`stops-${i}`} value={l.to} placeholder="e.g. BSB"
                  onChange={(e) => setTo(i, clean(e.target.value))} />
              </div>
              {legs.length > 1
                ? <button className="x" aria-label="Remove train" onClick={() => setLegs(legs.filter((_, k) => k !== i))}>×</button>
                : <span />}
            </div>
            <datalist id={`stops-${i}`}>
              {l.stops.map((s) => <option key={s.code} value={s.code}>{s.name}</option>)}
            </datalist>
            {l.note && <div className={`hint${l.bad ? ' bad' : ''}`}>{l.note}</div>}
            {issue && <div className="hint bad">{issue}</div>}
          </div>
        )
      })}

      {legs.length < 4 && (
        <button className="ghost"
          onClick={() => setLegs([...legs, { ...blankLeg(), from: legs[legs.length - 1].to }])}>
          + Add train
        </button>
      )}

      <div className="actions">
        <button onClick={check} disabled={busy}>{busy ? 'Working…' : 'Check now'}</button>
        <button className="ghost" onClick={track} disabled={busy}>Track this journey</button>
        {canManage && (
          <button className="ghost" onClick={() => setPanelOpen((o) => !o)} aria-expanded={panelOpen}>
            Tracking Now{count !== null ? ` (${count})` : ''} {panelOpen ? '▴' : '▾'}
          </button>
        )}
      </div>

      {gate > 0 && (
        <div>
          <CodeGate key={gate} email={cleanEmail} autoSend
            intro="To track this journey, confirm it’s you with the code we email."
            onUnlocked={async (tok) => { setToken(tok); setGate(0); await doTrack(tok) }} />
          <button className="link" onClick={() => setGate(0)}>Cancel</button>
        </div>
      )}

      {error && (
        <div className="msg err dismissible" role="alert">{error}<Close onClick={() => setError('')} /></div>
      )}
      {tracked && (
        <div className="msg ok dismissible">
          Tracking started. You’ll get an email at {maskEmail(cleanEmail)} if a train is running late or a connection
          looks tight or missed. Manage it under Tracking Now.
          <Close onClick={() => setTracked(false)} />
        </div>
      )}

      {canManage && panelOpen && (
        <div ref={panelRef}>
          {token || stopJourneys !== null ? (
            <TrackingPanel journeys={token ? journeys : stopJourneys} onStop={stopOne}
              busyId={busyId} note={stopMsg || panelNote} />
          ) : (
            <div className="panel">
              <CodeGate email={cleanEmail}
                intro="To view or stop your tracked journeys, we’ll email a code to confirm it’s you."
                onUnlocked={async (tok) => { setToken(tok); await loadMine(tok) }} />
            </div>
          )}
        </div>
      )}

      {result && <p><button className="link" onClick={() => setResult(null)}>Clear results</button></p>}
      {result && <Verdict key={run} data={result} />}
    </section>
  )
}