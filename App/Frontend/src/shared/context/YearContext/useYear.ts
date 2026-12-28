/**
 * Year context hook module.
 *
 * Provides access to year/season context for multi-year tombola support.
 */

import { useContext } from 'react'
import { YearContext, type YearContextType } from './yearContext'

/**
 * Hook for accessing year context.
 *
 * Provides current selected tombola year and methods to manage year selection.
 * Useful for filtering data and configuring operations by year.
 * Must be used within a YearProvider component.
 * @returns {YearContextType} Year context with current year and year selection methods
 * @throws {Error} If hook is used outside YearProvider component
 * @example
 * ```typescript
 * function ItemsList() {
 *   const { year, setYear, availableYears } = useYear();
 *   const items = await itemService.getAll(1, 50, undefined, year);
 *
 *   return (
 *     <div>
 *       <select value={year} onChange={(e) => setYear(Number(e.target.value))}>
 *         {availableYears.map(y => (
 *           <option key={y} value={y}>{y}</option>
 *         ))}
 *       </select>
 *       <ItemTable items={items} />
 *     </div>
 *   );
 * }
 * ```
 */
export const useYear = (): YearContextType => {
  const context = useContext(YearContext)
  if (context === undefined) {
    throw new Error('useYear must be used within a YearProvider')
  }
  return context
}
