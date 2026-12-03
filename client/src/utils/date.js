// Parses the leading YYYY-MM-DD as a local calendar date. new Date('YYYY-MM-DD')
// would read it as UTC midnight, which displays as the previous day west of UTC.
// Returns null for malformed or impossible dates (e.g. 2026-02-31).
export function parseLocalDate(value) {
  const match = /^(\d{4})-(\d{2})-(\d{2})(?:$|T)/.exec(value || '')
  if (!match) return null
  const [year, month, day] = match.slice(1).map(Number)
  const date = new Date(year, month - 1, day)
  // Date silently rolls out-of-range parts over, so compare them back
  if (date.getFullYear() !== year || date.getMonth() !== month - 1 || date.getDate() !== day) return null
  return date
}

// Whole calendar days from today to the given local-midnight date. Rounded rather than
// ceiled because a day that crosses a daylight saving change lasts 23 or 25 hours.
export function daysFromToday(date, now = new Date()) {
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  return Math.round((date - today) / (1000 * 60 * 60 * 24))
}
