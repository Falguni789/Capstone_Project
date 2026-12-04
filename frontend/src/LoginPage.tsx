import { useState, type SyntheticEvent } from 'react'
import { Activity, ArrowRight, Eye, EyeOff, LockKeyhole, Network } from 'lucide-react'
import { ApiError } from './api'

type Props = Readonly<{
  onSignIn: (username: string, password: string) => Promise<void>
  loading: boolean
}>

function errorMessage(reason: unknown): string {
  if (reason instanceof ApiError && reason.status === 422) {
    return 'Check the username and password fields.'
  }
  if (reason instanceof TypeError) return 'Unable to reach NetPulse. Try again in a moment.'
  return 'Sign-in failed. Check your username and password.'
}

export default function LoginPage({ onSignIn, loading }: Props) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [passwordVisible, setPasswordVisible] = useState(false)
  const [error, setError] = useState('')

  async function submit(event: SyntheticEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    try {
      await onSignIn(username.trim(), password)
    } catch (reason) {
      setError(errorMessage(reason))
    }
  }

  return (
    <main className="login-screen">
      <section className="login-identity" aria-label="NetPulse">
        <div className="login-brand"><span className="login-brand-icon"><Activity size={21} /></span><span>NetPulse</span></div>
        <div className="network-mark" aria-hidden="true"><Network size={44} strokeWidth={1.4} /><span /><span /><span /></div>
        <p className="login-kicker">NETWORK OPERATIONS</p>
        <h1>Know what's<br />happening on your network.</h1>
        <p className="login-description">A clear view of your devices, alerts, and network health.</p>
        <div className="login-identity-foot"><span className="live-dot" />SECURE OPERATIONS CONSOLE</div>
      </section>

      <section className="login-form-area">
        <div className="login-form-wrap">
          <div className="login-mobile-brand"><span className="login-brand-icon"><Activity size={20} /></span><strong>NetPulse</strong></div>
          <p className="login-eyebrow">ACCOUNT ACCESS</p>
          <h2>Sign in</h2>
          <p className="login-intro">Use your operations account to continue.</p>
          <form className="login-form" onSubmit={submit}>
            <label htmlFor="login-username">Username</label>
            <input
              id="login-username"
              name="username"
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
              required
              maxLength={64}
              value={username}
              onChange={(event) => setUsername(event.target.value)}
            />
            <label htmlFor="login-password">Password</label>
            <div className="password-field">
              <LockKeyhole size={17} aria-hidden="true" />
              <input
                id="login-password"
                name="password"
                type={passwordVisible ? 'text' : 'password'}
                autoComplete="current-password"
                required
                maxLength={256}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
              <button
                type="button"
                className="password-toggle"
                title={passwordVisible ? 'Hide password' : 'Show password'}
                aria-label={passwordVisible ? 'Hide password' : 'Show password'}
                onClick={() => setPasswordVisible((visible) => !visible)}
              >
                {passwordVisible ? <EyeOff size={17} /> : <Eye size={17} />}
              </button>
            </div>
            {error && <p className="login-error" role="alert">{error}</p>}
            <button className="login-submit" type="submit" disabled={loading}>
              <span>{loading ? 'Signing in...' : 'Sign in'}</span>
              {!loading && <ArrowRight size={17} />}
            </button>
          </form>
          <p className="login-secure-note"><LockKeyhole size={14} />Access is monitored and role restricted.</p>
        </div>
      </section>
    </main>
  )
}