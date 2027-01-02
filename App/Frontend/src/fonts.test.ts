import { readFileSync } from 'node:fs'
import { createRequire } from 'node:module'
import path from 'node:path'
import { describe, expect, it } from 'vitest'

const resolve = createRequire(import.meta.url).resolve
const css = readFileSync(path.resolve(__dirname, 'fonts.css'), 'utf8')
const faces = css.match(/@font-face\s*{[^}]*}/g) ?? []

/**
 * The `unicode-range` of a font face without whitespace.
 * @param face - CSS of one `@font-face` rule.
 * @returns The range list, or undefined when the rule has none.
 */
const rangeOf = (face: string) => /unicode-range:([^;]+);/.exec(face)?.[1].replace(/\s/g, '')

describe('fonts.css', () => {
  // Without a range the browser downloads the latin-ext files on every page (#64).
  it("gives every font face the package's unicode range", () => {
    expect(faces).toHaveLength(12)
    for (const face of faces) {
      const [, family, name, weight] =
        /files\/(inter|space-grotesk)-((?:latin|latin-ext)-(\d+)-normal)\.woff2/.exec(face) ?? []
      const source = readFileSync(resolve(`@fontsource/${family}/${weight}.css`), 'utf8')
      const original = (source.match(/@font-face\s*{[^}]*}/g) ?? []).find((rule) =>
        rule.includes(`${family}-${name}.woff2`)
      )
      expect(rangeOf(face)).toBeDefined()
      expect(rangeOf(face)).toBe(rangeOf(original ?? ''))
    }
  })

  // A per-subset stylesheet of fontsource would bring back a face without a range.
  it('imports no fontsource stylesheet', () => {
    expect(css).not.toContain('@import')
  })
})
