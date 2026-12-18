import { useEffect, useRef, useState } from 'react'
import { api, maskEmail } from '../api'

export default function CodeGate({ email, intro, autoSend = false, onUnlocked }) {
  const [step, setStep] = useState('idle') // idle | sending | sent | checking
  const [code, setCode] = useState('')
  const [msg, setMsg] = useState('')
  const started = useRef(false)

  const send = async () => {
    setMsg('')
    setStep('sending')
    try {
      const { status } = await api('/session/code', { email })
      setStep('sent')
      setMsg(status === 'wait'
        ? 'A code was sent a moment ago. Check your inbox (and spam), or ask again in a minute.'
        : `We emailed a 6-digit code to ${maskEmail(email)}. It works for 10 minutes.`)
    } catch (e) {
      setStep('idle')
      setMsg(e.message)
    }
  }

  useEffect(() => {
    if (autoSend && !started.current) { started.current = true; send() }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const open = async () => {
    setMsg('')
    setStep('checking')
    try {
      const { token } = await api('/session/open', { email, code })
      onUnlocked(token)
    } catch (e) {
      setStep('sent')
      setMsg(e.message)
    }
  }

  return (
    <div className="gate">
      <p className="small">{intro}</p>
      {(step === 'idle' || step === 'sending') && (
        <button className="ghost" onClick={send} disabled={step === 'sending'}>
          {step === 'sending' ? 'Sending…' : `Email me a code (${maskEmail(email)})`}
        </button>
      )}
      {(step === 'sent' || step === 'checking') && (
        <div className="inline">
          <input value={code} inputMode="numeric" autoComplete="one-time-code" placeholder="6-digit code"
            onChange={(e) => setCode(e.target.value.replace(/\D/g, '').slice(0, 6))} />
          <button onClick={open} disabled={code.length !== 6 || step === 'checking'}>
            {step === 'checking' ? 'Checking…' : 'Continue'}
          </button>
        </div>
      )}
      {step === 'sent' && <button className="link" onClick={send}>Send a new code</button>}
      {msg && <p className="muted small">{msg}</p>}
    </div>
  )
}