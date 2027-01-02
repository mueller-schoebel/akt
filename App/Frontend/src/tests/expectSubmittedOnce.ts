// Used by test files only, which fallow does not read.
// fallow-ignore-file unused-file
import { act, waitFor } from '@testing-library/react'
import { expect, type MockInstance } from 'vitest'

/**
 * Submits again while the first request is still open, like the second click of a double
 * click, and expects one request. The request is rejected at the end so that nothing stays pending.
 * @param spy - Spy on the service method that creates the data.
 * @param submit - Triggers the form once.
 * @param settleMs - Time for the second validation to reach the service.
 */
export async function expectSubmittedOnce(
  spy: MockInstance,
  submit: () => void,
  settleMs = 100
): Promise<void> {
  spy.mockClear()
  let release = () => {}
  spy.mockImplementation(
    () =>
      new Promise<never>((_, reject) => {
        release = () => reject(new Error('released by the test'))
      })
  )

  submit()
  await waitFor(() => expect(spy).toHaveBeenCalled(), { timeout: 3000 })
  submit()
  await act(() => new Promise((resolve) => setTimeout(resolve, settleMs)))

  expect(spy).toHaveBeenCalledTimes(1)
  await act(async () => release())
}
