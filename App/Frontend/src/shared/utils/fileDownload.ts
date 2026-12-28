/**
 * Browser file-download helpers shared by every export/QR download.
 */

/**
 * Extracts the filename a server suggested via a `Content-Disposition` header.
 * @param contentDisposition - The raw header value, if any.
 * @returns The decoded filename, or `null` if the header names none.
 */
export function getFilenameFromContentDisposition(contentDisposition?: string): string | null {
  if (!contentDisposition) return null
  const match = /filename\*=UTF-8''([^;\n]+)|filename="?([^";\n]+)"?/.exec(contentDisposition)
  if (!match) return null
  return decodeURIComponent((match[1] || match[2]) as string)
}

/**
 * Saves a Blob to the user's disk by clicking a temporary object-URL link.
 * @param blob - The file content.
 * @param filename - The name to save it under.
 */
export function saveBlob(blob: Blob, filename: string): void {
  const url = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.URL.revokeObjectURL(url)
}
