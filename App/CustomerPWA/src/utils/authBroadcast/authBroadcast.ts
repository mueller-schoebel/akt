/**
 * Cross-tab session messages of the customer PWA (#996).
 *
 * Each tab holds its own in-memory access token, so the `storage` event no
 * longer carries logins/logouts between tabs. A `BroadcastChannel` does:
 * `login` makes other tabs restore via the refresh cookie, `logout` makes them
 * drop their in-memory session. A missing BroadcastChannel only delays this:
 * the other tab's next request gets 401 and its refresh fails.
 */

const CHANNEL_NAME = 'customer-pwa:auth'

/** Message sent to the other tabs. */
export type AuthBroadcastMessage = 'login' | 'logout'

let channel: BroadcastChannel | null | undefined

/**
 * The shared channel, created on first use; null where unsupported.
 * @returns The channel, or null.
 */
function getChannel(): BroadcastChannel | null {
  if (channel === undefined) {
    channel = typeof BroadcastChannel === 'undefined' ? null : new BroadcastChannel(CHANNEL_NAME)
  }
  return channel
}

/**
 * Tells the other tabs about a login or logout in this tab.
 * @param message - What happened.
 */
export function broadcastAuth(message: AuthBroadcastMessage): void {
  getChannel()?.postMessage(message)
}

/**
 * Listens for logins/logouts in other tabs (a channel never receives its own messages).
 * @param handler - Called with each message.
 * @returns Unsubscribe function.
 */
export function listenAuthBroadcast(handler: (message: AuthBroadcastMessage) => void): () => void {
  const current = getChannel()
  if (!current) return () => {}
  /**
   * Forwards known messages to the handler.
   * @param event - The channel message.
   */
  const listener = (event: MessageEvent) => {
    if (event.data === 'login' || event.data === 'logout') handler(event.data)
  }
  current.addEventListener('message', listener)
  return () => current.removeEventListener('message', listener)
}

/** Test-only: close and forget the channel. */
export function resetAuthBroadcastForTests(): void {
  channel?.close()
  channel = undefined
}
