import { createContext, useContext } from 'react'

/** Lets a form inside a guarded dialog report that the user changed it. */
export const DiscardGuardContext = createContext<() => void>(() => {})

/**
 * For forms inside a guarded dialog: pass the result to `<Form onValuesChange>`, and call it
 * for changes the antd form does not see.
 * @returns Marks the dialog's input as changed.
 */
export function useMarkDirty() {
  return useContext(DiscardGuardContext)
}
