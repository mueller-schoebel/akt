/**
 * Grid span assignments for the Advent calendar's door archive.
 *
 * A real printed Advent calendar never has an even grid — the irregularity
 * is the whole form. This app used to render `repeat(6, 1fr)` with 24
 * identical squares, which on a phone reads as a seat picker.
 *
 * The rules that produced this particular layout:
 *
 * 1. **Days must never reorder.** An earlier version mixed column and row
 *    spans with `grid-auto-flow: dense`, which packs holes by pulling later
 *    items forward — and rendered day 12 before day 11. In a calendar that
 *    is a bug, not a quirk. So: column spans only, plain row flow, and
 *    every row's spans sum to exactly four columns. Nothing reorders and
 *    nothing leaves a hole.
 * 2. **A door's size means nothing about its contents.** The wide days are
 *    a fixed rhythm, not a signal, so the calendar looks the same every
 *    time someone opens it.
 *
 * Each row below is one grid row: `1 + 2 + 1`, `1 + 1 + 2`, and so on.
 */

/** How many grid columns one door occupies. */
export interface DoorSpan {
  columns: number
}

/** Days rendered two columns wide; every other day is a single column. */
const WIDE_DAYS: ReadonlySet<number> = new Set([
  2, // row 1: 1 · [2] · 3
  6, // row 2: 4 · 5 · [6]
  8, // row 3: 7 · [8] · 9
  10, // row 4: [10] · 11 · 12
  15, // row 5: 13 · 14 · [15]
  16, // row 6: [16] · 17 · 18
  20, // row 7: 19 · [20] · 21
  24, // row 8: 22 · 23 · [24]
])

/**
 * Return the grid span for a given day.
 * @param day - The door's day number (1-24).
 * @returns The door's column span; `{columns: 1}` for most days.
 */
export function getDoorSpan(day: number): DoorSpan {
  return { columns: WIDE_DAYS.has(day) ? 2 : 1 }
}

/**
 * Whether a door is wide enough to show a sliver of its contents.
 *
 * A single-column tile is roughly 80px wide on a 360px phone — enough for
 * the day number and nothing else. Only the double-width days carry text;
 * anything narrower clipped words mid-syllable.
 * @param day - The door's day number (1-24).
 * @returns True when the door can legibly carry a line of text.
 */
export function fitsContentSliver(day: number): boolean {
  return getDoorSpan(day).columns > 1
}

/**
 * Build the one-line content sliver shown inside a wide, opened door.
 *
 * Deduplicates prize names and keeps at most two: a day whose prizes are
 * four identical "Fitness-Set" entries should read as one item, not repeat
 * itself until it is clipped.
 * @param itemNames - The prize names drawn for that door, in API order.
 * @returns A short summary line, or `null` when there is nothing to show.
 */
export function buildContentSliver(itemNames: string[]): string | null {
  const unique = [...new Set(itemNames.map((name) => name.trim()).filter(Boolean))]
  if (unique.length === 0) return null
  if (unique.length <= 2) return unique.join(' · ')
  return `${unique.slice(0, 2).join(' · ')} +${unique.length - 2}`
}
