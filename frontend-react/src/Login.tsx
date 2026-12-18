import { useState } from 'react'
import { login, register } from './api'

type Props = { onLoggedIn: () => void }

export default function Login({ onLoggedIn }: Props) {
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      if (mode === 'register') await register(username, password)
      await login(username, password)
      onLoggedIn()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center p-4">
      <form onSubmit={submit} className="glass w-full max-w-sm p-8">
        <h1 className="text-3xl font-semibold tracking-tight text-white">OpenRAG</h1>
        <p className="mt-1 text-sm text-white/70">
          {mode === 'login' ? 'Sign in to your documents' : 'Create an account'}
        </p>

        <label className="mt-6 block text-sm font-medium text-white/90" htmlFor="username">
          Username
        </label>
        <input
          id="username"
          className="field mt-1"
          value={username}
          onChange={(e) => setUsername(e.target.value)}
          autoComplete="username"
          required
        />

        <label className="mt-4 block text-sm font-medium text-white/90" htmlFor="password">
          Password
        </label>
        <input
          id="password"
          type="password"
          className="field mt-1"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
          required
        />
        {mode === 'register' && (
          <p className="mt-1 text-xs text-white/60">
            Username: 3-50 letters, digits, dot, dash or underscore. Password: at least 10 characters.
          </p>
        )}

        {error && (
          <p role="alert" className="alert-glass mt-4">
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={busy}
          className="btn-liquid mt-6 w-full"
        >
          {busy ? 'Please wait...' : mode === 'login' ? 'Sign in' : 'Register and sign in'}
        </button>

        <button
          type="button"
          onClick={() => {
            setMode(mode === 'login' ? 'register' : 'login')
            setError('')
          }}
          className="mt-4 w-full text-sm text-cyan-200 hover:underline"
        >
          {mode === 'login' ? 'Need an account? Register' : 'Have an account? Sign in'}
        </button>
      </form>
    </div>
  )
}