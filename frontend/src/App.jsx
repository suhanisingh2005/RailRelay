import { useState } from 'react'
import './App.css'
import Track from './pages/Track'
import SeeJourney from './pages/SeeJourney'

const params = new URLSearchParams(window.location.search)
const fromLink = {
  from: params.get('from') || '',
  to: params.get('to') || '',
  after: params.get('after') || '',
}
const stopId = /^[0-9a-f]{12}$/.test(params.get('stop') || '') ? params.get('stop') : ''

export default function App() {
  const [tab, setTab] = useState(fromLink.from && fromLink.to ? 'see' : 'track')
  return (
    <>
      <header className="top">
        <div className="brand">
          <img className="logo" src="/logo.jpg" alt="RailRelay_logo" />
          <span>RailRelay</span>
        </div>
        <nav>
          <button className={tab === 'track' ? 'active' : ''} onClick={() => setTab('track')}>Track</button>
          <button className={tab === 'see' ? 'active' : ''} onClick={() => setTab('see')}>See Journey</button>
        </nav>
      </header>
      <main>
        <div hidden={tab !== 'track'}><Track stopId={stopId} /></div>
        <div hidden={tab !== 'see'}><SeeJourney initial={fromLink} /></div>
      </main>
    </>
  )
}