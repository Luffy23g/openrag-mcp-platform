import { useCallback, useEffect, useState } from 'react'
import { getToken, me } from './api'
import type { User } from './api'
import Dashboard from './Dashboard'
import Login from './Login'

export default function App() {
  const [user, setUser] = useState<User | null>(null)
  const [checking, setChecking] = useState(() => getToken() !== null)

  const loadUser = useCallback(async () => {
    try {
      setUser(await me())
    } catch {
      setUser(null)
    } finally {
      setChecking(false)
    }
  }, [])

  useEffect(() => {
    if (getToken()) void loadUser()
    const onLogout = () => setUser(null)
    window.addEventListener('openrag:logout', onLogout)
    return () => window.removeEventListener('openrag:logout', onLogout)
  }, [loadUser])

  return (
    <div className="liquid-bg">
      <div className="blob blob-1" aria-hidden="true" />
      <div className="blob blob-2" aria-hidden="true" />
      <div className="blob blob-3" aria-hidden="true" />
      <div className="relative z-10">
        {checking ? (
          <p className="p-8 text-white/70">Loading...</p>
        ) : !user ? (
          <Login onLoggedIn={loadUser} />
        ) : (
          <Dashboard user={user} onLogout={() => setUser(null)} />
        )}
      </div>
    </div>
  )
}