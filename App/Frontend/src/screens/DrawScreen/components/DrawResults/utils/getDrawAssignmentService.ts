/* eslint-disable jsdoc/require-jsdoc */
import type { DrawAssignment } from '@shared/types/draw'
import type { EntityListService } from '@components/EntityList/EntityList.types'

export function getDrawAssignmentService(
  filteredAssignments: DrawAssignment[],
  deleteErrorMsg: string
): EntityListService<DrawAssignment> {
  return {
    getAll: async (page, perPage, search) => {
      let assignments = filteredAssignments
      if (search) {
        const term = search.toLowerCase()
        assignments = assignments.filter(
          (a) =>
            a.item_name.toLowerCase().includes(term) ||
            (a.customer_name && a.customer_name.toLowerCase().includes(term)) ||
            (a.customer_address && a.customer_address.toLowerCase().includes(term)) ||
            (a.notes && a.notes.toLowerCase().includes(term)) ||
            a.winning_number?.toString().includes(term)
        )
      }
      const start = (page - 1) * perPage
      return {
        assignments: assignments.slice(start, start + perPage),
        total: assignments.length,
        page,
        per_page: perPage,
        total_pages: Math.ceil(assignments.length / perPage),
      }
    },
    delete: async () => {
      throw new Error(deleteErrorMsg)
    },
  }
}
