type EventCallback = (...args: unknown[]) => void

interface EventListener {
  callback: EventCallback
  once: boolean
}

/**
 * Simple event bus for pub/sub pattern
 */
class EventBus {
  private listeners: Map<string, EventListener[]> = new Map()

  /**
   * Subscribe to an event
   * @param eventName - Name of the event
   * @param callback - Callback function to execute when event is emitted
   * @returns Unsubscribe function
   */
  on(eventName: string, callback: EventCallback): () => void {
    if (!this.listeners.has(eventName)) {
      this.listeners.set(eventName, [])
    }
    const listener = { callback, once: false }
    this.listeners.get(eventName)!.push(listener)

    return () => this.off(eventName, callback)
  }

  /**
   * Subscribe to an event once
   * @param eventName - Name of the event
   * @param callback - Callback function to execute when event is emitted (only once)
   * @returns Unsubscribe function
   */
  once(eventName: string, callback: EventCallback): () => void {
    if (!this.listeners.has(eventName)) {
      this.listeners.set(eventName, [])
    }
    const listener = { callback, once: true }
    this.listeners.get(eventName)!.push(listener)

    return () => this.off(eventName, callback)
  }

  /**
   * Unsubscribe from an event
   * @param eventName - Name of the event
   * @param callback - Callback function to remove
   */
  off(eventName: string, callback: EventCallback): void {
    const listeners = this.listeners.get(eventName)
    if (!listeners) return

    const index = listeners.findIndex((l) => l.callback === callback)
    if (index !== -1) {
      listeners.splice(index, 1)
    }
  }

  /**
   * Emit an event to all subscribers
   * @param eventName - Name of the event
   * @param args - Arguments to pass to callbacks
   */
  emit(eventName: string, ...args: unknown[]): void {
    const listeners = this.listeners.get(eventName)
    if (!listeners) return

    listeners.forEach((listener) => {
      listener.callback(...args)
      if (listener.once) {
        this.off(eventName, listener.callback)
      }
    })
  }

  /**
   * Clear all event listeners
   */
  clear(): void {
    this.listeners.clear()
  }
}

export const eventBus = new EventBus()

export const EVENTS = {
  WINNING_NUMBER_ADDED: 'winning_number_added',
  WINNING_NUMBER_REMOVED: 'winning_number_removed',
  DRAW_UPDATED: 'draw_updated',
  YEAR_METADATA_UPDATED: 'year_metadata_updated',
  SHOW_PENDING_CHANGE_REQUESTS: 'show_pending_change_requests',
}

// Sticky flag behind requestPendingChangeRequestsView: the draw tab's
// results may not be mounted yet when the request is emitted (Ant Design
// Tabs render a pane only once it's first activated), so a plain event
// alone would be lost — whoever mounts or listens first consumes it.
let pendingChangeRequestsViewRequested = false

/**
 * Asks the app to open the draw tab filtered to open change requests (HAP-44).
 */
export function requestPendingChangeRequestsView(): void {
  pendingChangeRequestsViewRequested = true
  eventBus.emit(EVENTS.SHOW_PENDING_CHANGE_REQUESTS)
}

/**
 * Consumes a pending {@link requestPendingChangeRequestsView} request.
 * @returns Whether a request was pending (and is now cleared).
 */
export function consumePendingChangeRequestsView(): boolean {
  const requested = pendingChangeRequestsViewRequested
  pendingChangeRequestsViewRequested = false
  return requested
}
