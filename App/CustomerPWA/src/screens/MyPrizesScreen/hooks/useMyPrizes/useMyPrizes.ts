/**
 * Data/state for MyPrizesScreen: fetching the account's cross-org
 * assignments (HAP-45), their per-(org, year) delivery methods, and saving
 * or withdrawing a delivery-method change — kept out of the screen component to stay
 * under this repo's per-file line limit.
 */

import { useCallback, useEffect, useMemo, useState } from 'react'
import { useTranslation } from 'react-i18next'
import {
  myPrizesService,
  MyPrizesApiError,
  type Assignment,
  type DeliveryMethod,
} from '../../../../services/myPrizesService'

/**
 * Loads and manages an authenticated account's cross-org prize assignments.
 * @param accessToken - The authenticated account's JWT access token, or undefined when logged out.
 * @param fallbackOrgSlug - The org slug from the current URL, used only for
 *   assignments that (for any reason) arrive without their own `organizationSlug`.
 * @returns Assignment state, per-(org, year) delivery methods, any error, and save/withdraw handlers.
 */
export function useMyPrizes(
  accessToken: string | null | undefined,
  fallbackOrgSlug: string | undefined
) {
  const { t } = useTranslation()
  const [assignments, setAssignments] = useState<Assignment[] | null>(null)
  // Keyed by `${organizationSlug}:${year}` — a cross-org history view can
  // hold assignments from different orgs whose delivery-method catalogs
  // differ even for the same year, so a single per-year key would collide.
  const [deliveryMethodsByOrgYear, setDeliveryMethodsByOrgYear] = useState<
    Record<string, DeliveryMethod[]>
  >({})
  const [error, setError] = useState<string | null>(null)

  const resolveError = useCallback(
    (err: unknown) =>
      err instanceof MyPrizesApiError
        ? t(`errors.${err.errorCode}`, t('errors.generic'))
        : t('errors.generic'),
    [t]
  )

  useEffect(() => {
    if (!accessToken) return
    let cancelled = false
    // Cross-org (HAP-45): shows this account's prizes from every org it has
    // ever claimed a number in, not just the org in the current URL —
    // `fallbackOrgSlug` is only a fallback, never a filter.
    myPrizesService
      .listAssignmentsAcrossOrgs(accessToken)
      .then((result) => {
        if (!cancelled) setAssignments(result)
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(resolveError(err))
      })
    return () => {
      cancelled = true
    }
  }, [accessToken, resolveError])

  // Delivery methods are configured per org per Advent-calendar year, and a
  // cross-org history view can have assignments spanning multiple orgs and
  // years — key this off the distinct (org, year) pairs present rather than
  // the whole `assignments` array, so a save (which replaces the array
  // reference without changing any org/year) doesn't trigger a refetch.
  const assignmentOrgYears = useMemo(() => {
    const seen = new Map<string, { orgSlug: string; year: number }>()
    for (const assignment of assignments ?? []) {
      const orgSlug = assignment.organizationSlug ?? fallbackOrgSlug
      if (!orgSlug) continue
      seen.set(`${orgSlug}:${assignment.year}`, { orgSlug, year: assignment.year })
    }
    return [...seen.values()]
  }, [assignments, fallbackOrgSlug])
  const orgYearsKey = useMemo(
    () => assignmentOrgYears.map((oy) => `${oy.orgSlug}:${oy.year}`).join(','),
    [assignmentOrgYears]
  )

  useEffect(() => {
    if (assignmentOrgYears.length === 0) return
    let cancelled = false
    Promise.all(
      assignmentOrgYears.map(({ orgSlug, year }) =>
        myPrizesService
          .listDeliveryMethods(orgSlug, year)
          .then((methods) => [`${orgSlug}:${year}`, methods] as const)
      )
    )
      .then((entries) => {
        if (!cancelled) setDeliveryMethodsByOrgYear(Object.fromEntries(entries))
      })
      .catch(() => {
        if (!cancelled) setDeliveryMethodsByOrgYear({})
      })
    return () => {
      cancelled = true
    }
    // Deliberately depends on `orgYearsKey`, not `assignmentOrgYears` (a
    // new array every render) — see the comment above it.
  }, [orgYearsKey])

  /**
   * Resolves the org slug an assignment belongs to (cross-org view, HAP-45).
   * @param assignmentId - The assignment's id.
   * @returns The org slug, or undefined if it can't be determined.
   */
  const orgSlugFor = useCallback(
    (assignmentId: number) =>
      assignments?.find((a) => a.id === assignmentId)?.organizationSlug ?? fallbackOrgSlug,
    [assignments, fallbackOrgSlug]
  )

  /**
   * Replaces one assignment in state, keeping the org tagging the
   * single-org endpoints don't return.
   * @param updated - The assignment as returned by the backend.
   */
  const replaceAssignment = useCallback((updated: Assignment) => {
    setAssignments(
      (current) =>
        current?.map((a) =>
          a.id === updated.id
            ? { ...updated, organizationName: a.organizationName, organizationSlug: a.organizationSlug }
            : a
        ) ?? null
    )
  }, [])

  const handleSave = useCallback(
    async (assignmentId: number, deliveryMethod: string) => {
      const targetOrgSlug = orgSlugFor(assignmentId)
      if (!accessToken || !targetOrgSlug) return
      setError(null)
      try {
        replaceAssignment(
          await myPrizesService.proposeChange(
            targetOrgSlug,
            assignmentId,
            { deliveryMethod },
            accessToken
          )
        )
      } catch (err) {
        setError(resolveError(err))
        throw err
      }
    },
    [accessToken, orgSlugFor, replaceAssignment, resolveError]
  )

  const handleWithdraw = useCallback(
    async (assignmentId: number) => {
      const targetOrgSlug = orgSlugFor(assignmentId)
      if (!accessToken || !targetOrgSlug) return
      setError(null)
      try {
        replaceAssignment(
          await myPrizesService.withdrawChange(targetOrgSlug, assignmentId, accessToken)
        )
      } catch (err) {
        setError(resolveError(err))
        throw err
      }
    },
    [accessToken, orgSlugFor, replaceAssignment, resolveError]
  )

  return { assignments, deliveryMethodsByOrgYear, error, handleSave, handleWithdraw }
}
