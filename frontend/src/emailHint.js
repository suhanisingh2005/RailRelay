const KNOWN = [
    'gmail.com', 'googlemail.com', 'yahoo.com', 'yahoo.in', 'yahoo.co.in', 'yahoo.co.uk',
    'outlook.com', 'outlook.in', 'hotmail.com', 'hotmail.co.uk', 'live.com', 'live.in', 'msn.com',
    'icloud.com', 'me.com', 'proton.me', 'protonmail.com', 'rediffmail.com', 'mail.com',
    'aol.com', 'zoho.com', 'gmx.com', 'yandex.com', 'fastmail.com',
  ]
  
  const squash = (s) => s.replace(/(.)\1+/g, '$1')
  
  function distance(a, b) {
    const dp = Array.from({ length: a.length + 1 }, (_, i) => [i, ...Array(b.length).fill(0)])
    for (let j = 1; j <= b.length; j += 1) dp[0][j] = j
    for (let i = 1; i <= a.length; i += 1) {
      for (let j = 1; j <= b.length; j += 1) {
        dp[i][j] = Math.min(
          dp[i - 1][j] + 1,
          dp[i][j - 1] + 1,
          dp[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1),
        )
      }
    }
    return dp[a.length][b.length]
  }
  
  export function suggestEmail(email) {
    const at = email.lastIndexOf('@')
    if (at < 1) return null
    const name = email.slice(0, at)
    const domain = email.slice(at + 1).toLowerCase()
    if (domain.length < 4 || KNOWN.includes(domain)) return null
    let best = null
    for (const known of KNOWN) {
      const d = distance(squash(domain), squash(known))
      if (d <= 2 && (!best || d < best.d)) best = { known, d }
    }
    return best ? `${name}@${best.known}` : null
  }