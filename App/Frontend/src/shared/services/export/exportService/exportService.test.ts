import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import apiService from '@shared/services/api/apiService'
import {
  downloadDrawExports,
  downloadIndividualExport,
  downloadPrintShopExport,
  downloadPrintShopQrZip,
} from './exportService'

describe('export downloads', () => {
  beforeEach(() => {
    URL.createObjectURL = vi.fn(() => 'blob:export')
    URL.revokeObjectURL = vi.fn()
  })
  afterEach(() => vi.restoreAllMocks())

  it.each([
    ['draws ZIP', () => downloadDrawExports(2026), '/api/exports/draws/2026'],
    [
      'single sheet',
      () => downloadIndividualExport(2026, 'shipping', 'de'),
      '/api/exports/draws/2026/shipping?lang=de',
    ],
    ['print-shop sheet', () => downloadPrintShopExport(2026), '/api/exports/print-shop/2026'],
    ['QR ZIP', () => downloadPrintShopQrZip(2026), '/api/exports/print-shop/2026/qr-zip'],
  ])('requests the %s without the default API timeout', async (_name, download, url) => {
    const getBlob = vi
      .spyOn(apiService, 'getBlob')
      .mockResolvedValue({ blob: new Blob(['x']), filename: 'file' })

    await download()

    expect(getBlob).toHaveBeenCalledWith(url, { timeout: 0 })
  })
})
