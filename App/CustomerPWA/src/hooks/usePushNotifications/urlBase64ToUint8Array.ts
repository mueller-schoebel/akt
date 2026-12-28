/**
 * Converts a base64url-encoded VAPID public key into the Uint8Array shape
 * `PushManager.subscribe()`'s `applicationServerKey` option requires.
 * @param base64String - The base64url-encoded key (no padding).
 * @returns The decoded key bytes.
 */
export function urlBase64ToUint8Array(base64String: string): Uint8Array<ArrayBuffer> {
  const padding = '='.repeat((4 - (base64String.length % 4)) % 4)
  const base64 = (base64String + padding).replace(/-/g, '+').replace(/_/g, '/')
  const rawData = atob(base64)
  const bytes = new Uint8Array(rawData.length)
  for (let i = 0; i < rawData.length; i++) {
    bytes[i] = rawData.charCodeAt(i)
  }
  return bytes
}
