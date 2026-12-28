import { useState } from 'react'
import { LoginForm, RegisterForm } from './components'

/**
 * AuthScreen - Main authentication screen component
 * Manages login and registration form display with switching between modes.
 * Registration is disabled in production builds (import.meta.env.PROD === true).
 * @returns Authentication form layout with login or register form
 */
export function AuthScreen() {
  const registrationEnabled = !import.meta.env.PROD
  const [showRegister, setShowRegister] = useState(false)

  if (registrationEnabled && showRegister) {
    return <RegisterForm onSwitchToLogin={() => setShowRegister(false)} />
  }

  return (
    <LoginForm onSwitchToRegister={registrationEnabled ? () => setShowRegister(true) : undefined} />
  )
}
