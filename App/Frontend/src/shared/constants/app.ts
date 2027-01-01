export const APP_NAME = 'AdventskalenderTombola' as const
export const APP_VERSION = '1.0.0' as const
export const API_TIMEOUT_MS = 10000 as const
export const DEV_SERVER_PORT = 5173 as const
export const DEV_SERVER_HOST = '0.0.0.0' as const
export const DEV_ALLOWED_HOSTS = 'localhost,127.0.0.1,0.0.0.0' as const
export const DEFAULT_PAGE_SIZE = 50 as const
export const YEAR_QUERY_PARAM = 'aktuelles_jahr' as const

export const DELIVERY_METHOD_SHIPPING = 'Versand' as const
export const DELIVERY_METHOD_PICKUP = 'Abholung' as const
export const DEFAULT_DELIVERY_METHODS = [DELIVERY_METHOD_SHIPPING, DELIVERY_METHOD_PICKUP] as const

/** Seconds an error toast stays when its text explains how to fix the problem (default: 3). */
export const LONG_ERROR_SECONDS = 10
