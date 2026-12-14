import { useEffect, useState } from 'react'
import { getHealth, errorMessage } from '../services/api'

// Checks the API now and every 15 s so the header always shows connectivity.
export default function useBackendStatus() {
  const [state, setState] = useState({ status: 'checking', message: '' })

  useEffect(() => {
    let active = true
    const check = () =>
      getHealth()
        .then((h) => active && setState({ status: h.status === 'ok' ? 'online' : 'degraded', message: h.notice }))
        .catch((e) => active && setState({ status: 'offline', message: errorMessage(e) }))
    check()
    const id = setInterval(check, 15000)
    return () => {
      active = false
      clearInterval(id)
    }
  }, [])

  return state
}
