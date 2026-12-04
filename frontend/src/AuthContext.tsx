import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { getCurrentUser, login, setAccessToken, type AuthUser } from './api'

type AuthContextValue = {
  user: AuthUser | null
  isSigningIn: boolean
  signIn: (username: string, password: string) => Promise<void>
  signOut: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: Readonly<{ children: ReactNode }>) {
  const [user, setUser] = useState<AuthUser | null>(null)
  const [isSigningIn, setIsSigningIn] = useState(false)

  useEffect(() => {
    function clearSession() {
      setAccessToken(null)
      setUser(null)
    }
    window.addEventListener('netpulse:unauthorized', clearSession)
    return () => window.removeEventListener('netpulse:unauthorized', clearSession)
  }, [])

  const value = useMemo<AuthContextValue>(() => ({
    user,
    isSigningIn,
    async signIn(username, password) {
      setIsSigningIn(true)
      try {
        const token = await login(username, password)
        setAccessToken(token.access_token)
        setUser(await getCurrentUser())
      } catch (error) {
        setAccessToken(null)
        setUser(null)
        throw error
      } finally {
        setIsSigningIn(false)
      }
    },
    signOut() {
      setAccessToken(null)
      setUser(null)
    },
  }), [user, isSigningIn])

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used within AuthProvider')
  return context
}