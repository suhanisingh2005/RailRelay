import { when } from '../api'

export default function TrackingPanel({ journeys, onStop, busyId, note }) {
  return (
    <div className="panel">
      {note && <p className="muted small">{note}</p>}
      {journeys.length === 0 ? (
        <p className="muted">Nothing is being tracked right now.</p>
      ) : (
        <div className="scroll">
          <table>
            <thead>
              <tr><th>Journey</th><th>Boarding time</th><th>Getting off time</th><th>Summary</th><th /></tr>
            </thead>
            <tbody>
              {journeys.map((j, i) => (
                <tr key={j.journeyId}>
                  <td className="mono">{i + 1}</td>
                  <td className="mono">{j.boardAt ? when(j.boardAt) : (j.date || '—')}</td>
                  <td className="mono">{j.alightAt ? when(j.alightAt) : '—'}</td>
                  <td className="mono">{j.summary || '—'}</td>
                  <td>
                    <button className="ghost small-btn" disabled={busyId === j.journeyId}
                      onClick={() => onStop(j.journeyId)}>Stop tracking</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}