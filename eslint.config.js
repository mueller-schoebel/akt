/**
 * Root ESLint configuration fallback.
 * Since this is a monorepo, ESLint v9+ requires a config file at the root level
 * to prevent IDE extension errors when editing files outside of the frontend workspace.
 * This configuration ignores all files at the root level, as ESLint is handled
 * independently inside the App/Frontend workspace.
 */
export default [
  {
    ignores: ['**/*'],
  },
]
