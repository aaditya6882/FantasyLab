const numberFormat = new Intl.NumberFormat(undefined, { maximumFractionDigits: 1 })

export function formatNumber(value: number) {
  return numberFormat.format(value)
}
