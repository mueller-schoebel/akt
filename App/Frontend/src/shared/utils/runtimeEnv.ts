/**
 * Returns the `VITE_*` environment of the running app: the build environment, overridden by the
 * values the container wrote to `/runtime-config.js` at start (#72). Published images are built
 * without environment-specific values, so there only the runtime values count.
 * @returns The merged environment.
 */
export const getRuntimeEnv = (): ImportMetaEnv => ({
  ...import.meta.env,
  ...window.__RUNTIME_CONFIG__,
})
