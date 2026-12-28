/* eslint-disable jsdoc/require-jsdoc */
import { useMemo } from 'react'
import { userService } from '@shared/services/user/userService'
import type { RoleFilter, ActiveFilter } from '@screens/UserManagementScreen/components'

/**
 * Builds the `EntityList` service adapter for the user list (AT-148).
 *
 * Wraps `userService.getAllUsers` to match `EntityList`'s `getAll` shape
 * and to close over the current role/active filters — a new object is
 * returned whenever either filter changes, which is what tells
 * `useEntityListData` to refetch.
 * @param roleFilter - Currently selected role filter.
 * @param activeFilter - Currently selected active-status filter.
 * @returns The `{ getAll, delete }` service object for `<EntityList />`.
 */
export function useUserEntityService(roleFilter: RoleFilter, activeFilter: ActiveFilter) {
  return useMemo(
    () => ({
      getAll: async (
        page: number,
        perPage: number,
        search?: string,
        _year?: number,
        sortBy?: string,
        sortOrder?: 'asc' | 'desc'
      ) => {
        const response = await userService.getAllUsers(
          page,
          perPage,
          search,
          undefined,
          sortBy,
          sortOrder,
          roleFilter,
          activeFilter
        )
        return {
          total: response.pagination?.total ?? response.users.length,
          page: response.pagination?.page ?? page,
          per_page: response.pagination?.per_page ?? perPage,
          total_pages: response.pagination?.pages ?? 1,
          users: response.users,
        }
      },
      delete: async (id: number) => {
        await userService.deleteUser(id)
      },
    }),
    [roleFilter, activeFilter]
  )
}
