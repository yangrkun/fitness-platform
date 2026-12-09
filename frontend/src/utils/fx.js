/** 价格展示：0 或非法值显示「免费」，其余去掉末尾多余的 0（19.90 → ¥19.9）。 */
export function fxPrice(value) {
  const price = Number(value)
  if (!Number.isFinite(price) || price <= 0) return '免费'
  return `¥${Number(price.toFixed(2))}`
}

/** 周次展示：2026-12-07 → 12/07-12/13。 */
export function fxWeekRange(value) {
  if (!value) return ''
  const [year, month, day] = String(value).split('-').map(Number)
  if (!year || !month || !day) return ''
  const start = new Date(year, month - 1, day)
  const end = new Date(year, month - 1, day + 6)
  const fmt = (date) =>
    `${String(date.getMonth() + 1).padStart(2, '0')}/${String(date.getDate()).padStart(2, '0')}`
  return `${fmt(start)}-${fmt(end)}`
}
