// Currency conversion utility
// Every amount passed in is in USD (the API's currency). Conversion happens here and only
// here, so callers must never pass an already converted value.
// USD to JPY exchange rate (approximate)
const USD_TO_JPY = 150

const SYMBOLS = { USD: '$', JPY: '¥' }

// Constructing Intl.NumberFormat is comparatively expensive and tables format hundreds of
// amounts per render, so one instance is kept per distinct set of options
const formatters = new Map()

function getFormatter(locale, options) {
  const key = `${locale}|${JSON.stringify(options)}`
  let formatter = formatters.get(key)
  if (!formatter) {
    formatter = new Intl.NumberFormat(locale, options)
    formatters.set(key, formatter)
  }
  return formatter
}

export function convertAmount(amount, currency = 'USD') {
  if (currency === 'JPY') {
    return Math.round(amount * USD_TO_JPY)
  }
  return amount
}

export function formatCurrency(amount, currency = 'USD') {
  return formatCurrencyWithDecimals(amount, currency, 0)
}

export function formatCurrencyWithDecimals(amount, currency = 'USD', decimals = 0) {
  const code = currency === 'JPY' ? 'JPY' : 'USD'
  // The yen has no minor unit, so the requested decimals only apply to dollars
  const places = code === 'JPY' ? 0 : decimals
  // The en-US locale is used for both so that yen is written with the half-width symbol
  return getFormatter('en-US', {
    style: 'currency',
    currency: code,
    minimumFractionDigits: places,
    maximumFractionDigits: places
  }).format(convertAmount(amount, code))
}

// Short form for chart labels, e.g. $1.5M or, in Japanese units, ¥2.25億
export function formatCompactCurrency(amount, currency = 'USD', maxDecimals = 1) {
  const code = currency === 'JPY' ? 'JPY' : 'USD'
  const converted = convertAmount(amount, code)
  const text = getFormatter(code === 'JPY' ? 'ja-JP' : 'en-US', {
    notation: 'compact',
    minimumFractionDigits: 0,
    maximumFractionDigits: maxDecimals
  }).format(Math.abs(converted))
  return `${converted < 0 ? '-' : ''}${SYMBOLS[code]}${text}`
}
