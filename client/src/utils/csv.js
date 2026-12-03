// CSV building and download helpers

// Excel assumes a legacy code page unless the file starts with a UTF-8 byte order mark,
// which would garble Japanese text
const BOM = '﻿'
const LINE_END = '\r\n'

// Spreadsheet apps may evaluate a cell that starts with one of these as a formula
const FORMULA_PREFIX = /^[=+\-@\t\r]/

// A number written with a fixed number of decimals. toFixed() returns a string, so the type
// marks it as numeric; otherwise a negative amount would be treated as a possible formula.
class FixedDecimal {
  constructor(value, places) {
    this.text = value.toFixed(places)
  }
}

export function fixedDecimal(value, places = 2) {
  return new FixedDecimal(value, places)
}

function toCell(value) {
  if (value === null || value === undefined) return ''
  if (value instanceof FixedDecimal) return value.text

  let text = String(value)
  // Only strings are neutralized (with a leading apostrophe) so that numbers stay numeric
  if (typeof value === 'string' && FORMULA_PREFIX.test(text)) {
    text = `'${text}`
  }
  // RFC 4180: quote fields containing a delimiter, quote or line break, and double any quotes
  return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text
}

export function buildCsv(headers, rows) {
  return BOM + [headers, ...rows].map((row) => row.map(toCell).join(',') + LINE_END).join('')
}

// YYYY-MM-DD in the user's time zone (toISOString() would give the UTC date)
export function formatLocalDate(date = new Date()) {
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${month}-${day}`
}

export function downloadCsv(filename, csv) {
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  // Revoke on the next tick: revoking synchronously can cancel the download in some browsers
  setTimeout(() => URL.revokeObjectURL(url), 0)
}
