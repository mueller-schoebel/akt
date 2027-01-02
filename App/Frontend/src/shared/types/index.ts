/**
 * Central type export module for the Adventskalender Tombola frontend.
 *
 * This module aggregates and re-exports all type definitions for domain models,
 * API responses, forms, and application configuration used throughout the app.
 */

/**
 * Generic API response wrapper type.
 *
 * Standard wrapper for all successful API responses containing typed data payload.
 * @template T - The type of data contained in the response
 */
export interface ApiResponse<T> {
  data: T
  message: string
  success: boolean
  timestamp: string
}

/**
 * Standardized API error response format.
 *
 * Used when API returns an error condition.
 */
export class ApiError extends Error {
  code: string
  errorCode?: string
  details?: Record<string, unknown>

  /**
   * Creates an instance of ApiError.
   * @param message - The error message.
   * @param code - The HTTP status code (as a string).
   * @param details - Optional error details.
   * @param errorCode - Stable, machine-readable domain error code (e.g. "user.username_exists")
   *   used to look up a translated message. Absent for network errors or unmapped backend errors.
   */
  constructor(
    message: string,
    code: string,
    details?: Record<string, unknown>,
    errorCode?: string
  ) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.details = details
    this.errorCode = errorCode
    Object.setPrototypeOf(this, new.target.prototype)
  }
}

// Re-export auth types
export type {
  User,
  SuperAdminPrincipal,
  Principal,
  AuthResponse,
  LoginCredentials,
  RegisterData,
  AuthTokens,
  AuthContextType,
  UserListResponse,
  UserFormData,
} from './auth'
export { isSuperAdmin } from './auth'
export type {
  Customer,
  CustomerFormData,
  WinningNumber,
  WinningNumberFormData,
  CustomerListResponse,
  WinningNumberStatus,
  CustomerDataOrigin,
  QrCodeFormat,
  WinningNumberListItem,
  WinningNumberListResponse,
  CustomerDeletionPreview,
} from './customer'
export type { Donator, DonatorFormData, DonatorListResponse } from './donator'
export type {
  Organization,
  OrganizationStats,
  OrganizationFormData,
  OrganizationCreateResponse,
  OrganizationStates,
  PlatformStats,
  UsageStats,
  UsageStatsDrawsPerMonth,
} from './organization'
export type { MetricSeries, OrganizationMetrics, OrganizationMetricsResponse } from './metrics'
export type { ClamavState, ClamavReason, ClamavStatus, SystemCapabilities } from './systemHealth'
export type { Item, ItemFormData, ItemListResponse } from './item'
export type { Block, BlockFormData, BlockListResponse, ItemBlockAssignment } from './block'
export type {
  YearMetadata,
  YearMetadataFormData,
  YearMetadataValidationErrors,
} from './yearMetadata'
export type {
  AssignmentStatus,
  DashboardDeliveryByDay,
  DashboardProgress,
  DashboardStats,
  DeliveryDay,
  RegistrationBreakdown,
} from './dashboard'
export type {
  DrawAssignment,
  DrawStatistics,
  DrawResultsDetail,
  DrawResult,
  DrawRequest,
} from './draw'

/**
 * Application environment configuration.
 *
 * Holds deployment and runtime configuration settings.
 */
export interface EnvConfig {
  apiBaseUrl: string
  apiTimeout: number
  appName: string
  appVersion: string
  /** Absolute URL of the production system; set only on non-production deployments. */
  productionUrl: string
}

/**
 * Application-wide event structure.
 *
 * Used for event emitting and handling within the application.
 */
export interface AppEvent {
  type: string
  payload?: unknown
  timestamp: Date
}

/**
 * Single form field state/metadata.
 *
 * Represents the state of one field in a form.
 */
export interface FormField {
  name: string
  value: unknown
  error?: string
  isValid: boolean
}

/**
 * Complete form state management structure.
 *
 * Represents the state of entire form including all fields and submission status.
 */
export interface FormState {
  fields: Record<string, FormField>
  isSubmitting: boolean
  hasErrors: boolean
}

// Re-export types
export * from './draw'
