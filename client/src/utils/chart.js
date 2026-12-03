// Y axis scale for charts that start at zero: a rounded maximum that covers the data, plus
// evenly spaced tick values listed from top to bottom
export function buildAxisScale(values, intervals) {
  // Falls back to 1 so that bar heights never divide by zero when there is no data
  const dataMax = Math.max(0, ...values) || 1
  const roughStep = dataMax / intervals
  const magnitude = 10 ** Math.floor(Math.log10(roughStep))
  // Round the step up to the next "readable" multiple of its power of ten
  const step = [1, 2, 2.5, 5, 10].find((factor) => factor * magnitude >= roughStep) * magnitude
  const ticks = Array.from({ length: intervals + 1 }, (_, i) => step * (intervals - i))
  return { max: ticks[0], ticks }
}
