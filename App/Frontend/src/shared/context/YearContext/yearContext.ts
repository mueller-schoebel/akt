import { createContext } from 'react'

interface YearContextType {
  currentYear: number
  setYear: (year: number) => Promise<void>
  isLoading: boolean
}

export const YearContext = createContext<YearContextType | undefined>(undefined)
export type { YearContextType }
