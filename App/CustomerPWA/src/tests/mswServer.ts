import { setupServer } from 'msw/node'
import { handlers } from './handlers'

/**
 * Configure and export the MSW node server for the test environment.
 */
export const server = setupServer(...handlers)
