import { Fragment, useState } from 'react'
import { api, IRCTC_URL, dayShift, dmy, duration, hhmm, ymd } from '../api'

const COUNTS = import.meta.env.VITE_SEAT_COUNTS === 'on'

const CLASSES = [
  ['3A', '3A · AC 3 Tier'], ['SL', 'SL · Sleeper'], ['2A', '2A · AC 2 Tier'],
  ['1A', '1A · First AC'], ['CC', 'CC · AC Chair Car'], ['EC', 'EC · Executive Chair'],
  ['3E', '3E · AC 3 Economy'], ['2S', '2S · Second Sitting'],
]

const layoverText = (min) => (min < 60 ? `${min} min` : duration(min))
const dayTip = (n) => `${n} day${n > 1 ? 's' : ''} after the boarding day`
const Plus = ({ n }) => (n > 0 ? <sup title={dayTip(n)}> +{n}</sup> : null)

function IrctcLink({ label = 'CHECK ON IRCTC', kind = 'unknown', title }) {
  return (
    <a className={`badge ${kind}`} href={IRCTC_URL} target="_blank" rel="noopener noreferrer"
      title={title || 'Opens the IRCTC website. Confirm availability there.'}>
      {label}
    </a>
  )
}

function Seat({ seat }) {
  if (!seat) return <span className="muted">—</span>
  if (seat === 'loading') return <span className="muted">Checking…</span>
  return (
    <span className="seat">
      {seat.class && <span className="cls">{seat.class}</span>}
      <IrctcLink label={seat.label} kind={seat.kind}
        title={seat.reason ? `${seat.reason}. Opens the IRCTC website.` : undefined} />
      {seat.kind === 'unknown' && seat.reason && <span className="small muted">{seat.reason}</span>}
    </span>
  )
}

export default function RouteTable({ options }) {
  const [cls, setCls] = useState('3A')
  const [seats, setSeats] = useState({})
  const slot = (oi, li) => `${cls}-${oi}-${li}`
  const noCounts = Object.values(seats).some((s) => s && s !== 'loading' && s.kind === 'unknown')

  const checkSeats = async (oi, option) => {
    setSeats((s) => {
      const next = { ...s }
      option.legs.forEach((_, li) => { next[slot(oi, li)] = 'loading' })
      return next
    })
    for (let li = 0; li < option.legs.length; li += 1) {
      const leg = option.legs[li]
      const q = new URLSearchParams({
        train: leg.train, from: leg.from, to: leg.to, date: ymd(leg.departure), class: cls,
      })
      let result
      try {
        result = await api(`/availability?${q}`)
      } catch (e) {
        result = { kind: 'unknown', label: 'CHECK ON IRCTC', reason: e.message }
      }
      setSeats((s) => ({ ...s, [slot(oi, li)]: result }))
    }
  }

  return (
    <div>
      {COUNTS && (
        <div className="classbar">
          <label htmlFor="seatclass">Seat class</label>
          <select id="seatclass" value={cls} onChange={(e) => setCls(e.target.value)}>
            {CLASSES.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
          </select>
          <span className="muted small">Trains without this class show their best available class.</span>
        </div>
      )}

      {options.map((o, oi) => (
        <section className="journey" key={oi}>
          <div className="jhead">
            <div>
              <h3>Journey {oi + 1}</h3>
              <div className="summary">
                <span>Total Time: <b>{duration(o.duration_min)}</b></span>
                <span>Boarding Time: <b>{hhmm(o.departure)}</b></span>
                <span>Reaching Time: <b>{hhmm(o.arrival)}</b><Plus n={dayShift(o.arrival, o.departure)} /></span>
                <span>Connecting Trains: <b>{o.legs.length}</b></span>
              </div>
            </div>
            {COUNTS && <button className="ghost small-btn" onClick={() => checkSeats(oi, o)}>Check seats</button>}
          </div>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Train No.</th><th>From</th><th>To</th><th>Departure</th><th>Arrival</th>
                  <th>Availability<br />(for {dmy(o.departure)})</th>
                </tr>
              </thead>
              <tbody>
                {o.legs.map((leg, li) => {
                  const lay = o.layovers[li]
                  return (
                    <Fragment key={li}>
                      <tr>
                        <td className="mono"><div>{leg.train}</div><div className="small muted">{leg.name}</div></td>
                        <td className="mono" title={leg.from_name}>{leg.from}</td>
                        <td className="mono" title={leg.to_name}>{leg.to}</td>
                        <td className="mono">{hhmm(leg.departure)}<Plus n={dayShift(leg.departure, o.departure)} /></td>
                        <td className="mono">{hhmm(leg.arrival)}<Plus n={dayShift(leg.arrival, o.departure)} /></td>
                        <td>{COUNTS ? <Seat seat={seats[slot(oi, li)]} /> : <IrctcLink />}</td>
                      </tr>
                      {lay && (
                        <tr className="layover">
                          <td colSpan="6">• Layover: {layoverText(lay.minutes)} at {lay.name || lay.station} ({lay.station})</td>
                        </tr>
                      )}
                    </Fragment>
                  )
                })}
              </tbody>
            </table>
          </div>
        </section>
      ))}

      {COUNTS && noCounts && (
        <p className="msg">Seat counts aren’t available right now, so the badges link to IRCTC instead. Tap one to check there.</p>
      )}
      <p className="muted small">
        Timetable times only. “+1” means the next day.{' '}
        {COUNTS
          ? 'Seat data comes from a third-party source and can be out of date, so tap a badge to confirm on IRCTC.'
          : 'Live seat counts need a paid data plan, so each badge opens IRCTC, where you can check seats.'}
      </p>
    </div>
  )
}