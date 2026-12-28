import { createContext } from 'react'
import type { AuthContextType } from '@shared/types/auth'

// Context object only (no components)
export const AuthContext = createContext<AuthContextType | undefined>(undefined)
