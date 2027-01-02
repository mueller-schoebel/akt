import { readFileSync } from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'

const css = readFileSync(path.resolve(__dirname, 'fonts.css'), 'utf8')
const faces = css.match(/@font-face\s*{[^}]*}/g) ?? []

describe('fonts.css', () => {
  // Without a range the browser downloads the latin-ext files on every page (#64).
  it('restricts every font face to a unicode range', () => {
    expect(faces).toHaveLength(12)
    expect(faces.filter((face) => !face.includes('unicode-range:'))).toEqual([])
  })

  // A per-subset stylesheet of fontsource would bring back a face without a range.
  it('imports no fontsource stylesheet', () => {
    expect(css).not.toContain('@import')
  })
})
