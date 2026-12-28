/**
 * Person export service — downloads the per-person GDPR export (AT-207, Art. 15/20 DSGVO).
 */

import apiService from '@shared/services/api/apiService'
import { EXPORTS_PERSON_CUSTOMER, EXPORTS_PERSON_DONOR } from '@shared/constants/api'
import { saveBlob } from '@shared/utils'

/** Kind of person the export is generated for. */
export type PersonExportKind = 'customer' | 'donor'

/**
 * Download the JSON export of everything stored about one customer or donor.
 * @param kind - Whether the person is a customer or a donor.
 * @param personId - The customer's or donor's id.
 * @throws {ApiError} E.g. `customer.not_found`, `donator.not_found`, or 403/429 without error code.
 */
export async function downloadPersonExport(kind: PersonExportKind, personId: number): Promise<void> {
  const url = kind === 'customer' ? EXPORTS_PERSON_CUSTOMER(personId) : EXPORTS_PERSON_DONOR(personId)
  const { blob, filename } = await apiService.getBlob(url)
  saveBlob(blob, filename ?? `${kind}_${personId}_export.json`)
}

export default { downloadPersonExport }
