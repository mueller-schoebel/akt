import { describe, expect, it } from 'vitest'
import { getSafeHttpUrl } from './safeUrl'

describe('getSafeHttpUrl', () => {
  it.each([
    ['https://example.de', 'https://example.de'],
    ['http://example.de/pfad?x=1', 'http://example.de/pfad?x=1'],
    ['  HTTPS://Example.DE/a  ', 'HTTPS://Example.DE/a'],
  ])('returns an http(s) URL %s as a link target', (value, expected) => {
    expect(getSafeHttpUrl(value)).toBe(expected)
  })

  it.each([
    ['javascript', 'javascript:alert(1)'],
    ['mixed-case javascript', 'JaVaScRiPt:alert(1)'],
    ['javascript with a tab', 'java\tscript:alert(1)'],
    ['data', 'data:text/html,<script>alert(1)</script>'],
    ['vbscript', 'vbscript:msgbox(1)'],
    ['ftp', 'ftp://example.de'],
    ['no scheme', 'www.example.de'],
    ['protocol-relative', '//example.de'],
    ['empty', ''],
    ['null', null],
    ['undefined', undefined],
  ])('returns undefined for %s', (_label, value) => {
    expect(getSafeHttpUrl(value)).toBeUndefined()
  })
})
