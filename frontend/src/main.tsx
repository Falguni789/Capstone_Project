import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { AuthProvider, useAuth } from './AuthContext'
import LoginPage from './LoginPage'
import './index.css'
import App from './App.tsx'

function AppEntry() {
  const { user, isSigningIn, signIn } = useAuth()
  return user
    ? <App />
    : <LoginPage onSignIn={signIn} loading={isSigningIn} />
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <AuthProvider>
      <AppEntry />
    </AuthProvider>
  </StrictMode>,
)
