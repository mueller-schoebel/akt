import { setupServer } from 'msw/node'
import { handlers } from './handlers'

/**
 * Configure and export MSW node server for test environment with default handlers.
 */
export const server = setupServer(...handlers)
