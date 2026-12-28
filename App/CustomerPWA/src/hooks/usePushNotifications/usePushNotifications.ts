/**
 * Push notification opt-in (HAP-27): permission request, subscription
 * capture, and removal, backed by the browser's PushManager and the
 * push-subscription API service.
 */

import { useCallback, useRef, useState } from 'react'
import { pushSubscriptionService, PushSubscriptionApiError } from '../../services/pushSubscriptionService'
import { urlBase64ToUint8Array } from './urlBase64ToUint8Array'

const OWNED_BY_OTHER_ACCOUNT = 'push_subscription.owned_by_other_account'

/** Notification permission state, plus "unsupported" for browsers without the Push API. */
export type PushPermissionState = NotificationPermission | 'unsupported'

/** Return shape of {@link usePushNotifications}. */
export interface UsePushNotificationsResult {
  permission: PushPermissionState
  subscribed: boolean
  enabling: boolean
  errorCode: string | null
  enable: () => Promise<void>
  disable: () => Promise<void>
}

/**
 * Checks whether the browser supports the Push API at all.
 * @returns Whether Notification/serviceWorker/PushManager are all available.
 */
function isPushSupported(): boolean {
  return (
    typeof window !== 'undefined' &&
    'Notification' in window &&
    'serviceWorker' in navigator &&
    'PushManager' in window
  )
}

/**
 * Manages the opt-in flow for browser push notifications.
 * @param accessToken - The authenticated account's JWT access token, or null if not logged in.
 * @returns Permission/subscription state and the enable/disable actions.
 */
export function usePushNotifications(accessToken: string | null): UsePushNotificationsResult {
  const supported = isPushSupported()
  const [permission, setPermission] = useState<PushPermissionState>(() =>
    supported ? Notification.permission : 'unsupported'
  )
  const [subscribed, setSubscribed] = useState(false)
  const [enabling, setEnabling] = useState(false)
  const [errorCode, setErrorCode] = useState<string | null>(null)
  // Guards against a fast double-click starting two concurrent subscribe
  // flows: `setEnabling(true)` doesn't take effect until the next render,
  // so the `enabling` state alone can't prevent re-entrancy within the
  // same event-loop tick.
  const inFlightRef = useRef(false)

  const enable = useCallback(async () => {
    if (!supported || !accessToken || inFlightRef.current) return
    inFlightRef.current = true
    setEnabling(true)
    setErrorCode(null)
    try {
      const result = await Notification.requestPermission()
      setPermission(result)
      if (result !== 'granted') return

      const registration = await navigator.serviceWorker.ready
      const publicKey = await pushSubscriptionService.getVapidPublicKey()
      /**
       * Creates (or reuses) the browser subscription and registers it for this account.
       * @returns Nothing; throws on any failure.
       */
      const subscribeDevice = async () => {
        const subscription = await registration.pushManager.subscribe({
          userVisibleOnly: true,
          applicationServerKey: urlBase64ToUint8Array(publicKey),
        })
        const json = subscription.toJSON()
        if (!json.endpoint || !json.keys?.p256dh || !json.keys?.auth) {
          throw new Error('Incomplete push subscription from the browser')
        }
        await pushSubscriptionService.subscribe(
          json.endpoint,
          json.keys.p256dh,
          json.keys.auth,
          accessToken
        )
      }

      try {
        await subscribeDevice()
      } catch (error: unknown) {
        // Shared device (#993, F-11): the browser still holds a subscription
        // another account registered, which the backend refuses to move.
        // Drop it and register a fresh endpoint for this account, once.
        if (!(error instanceof PushSubscriptionApiError) || error.errorCode !== OWNED_BY_OTHER_ACCOUNT) {
          throw error
        }
        const stale = await registration.pushManager.getSubscription()
        await stale?.unsubscribe()
        await subscribeDevice()
      }
      setSubscribed(true)
    } catch (error: unknown) {
      setErrorCode(error instanceof PushSubscriptionApiError ? error.errorCode : 'generic')
    } finally {
      inFlightRef.current = false
      setEnabling(false)
    }
  }, [supported, accessToken])

  const disable = useCallback(async () => {
    if (!supported || !accessToken) return
    try {
      const registration = await navigator.serviceWorker.ready
      const subscription = await registration.pushManager.getSubscription()
      if (subscription) {
        await pushSubscriptionService.unsubscribe(subscription.endpoint, accessToken)
        await subscription.unsubscribe()
      }
      setSubscribed(false)
    } catch (error: unknown) {
      setErrorCode(error instanceof PushSubscriptionApiError ? error.errorCode : 'generic')
    }
  }, [supported, accessToken])

  return { permission, subscribed, enabling, errorCode, enable, disable }
}
