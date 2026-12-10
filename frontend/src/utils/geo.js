/** 距离展示：<1000m 显示 800m，≥1000m 显示 1.2km。 */
export function formatDistance(meters) {
  const value = Number(meters)
  if (!Number.isFinite(value) || value <= 0) return '0m'
  if (value < 1000) return `${Math.round(value)}m`
  return `${(value / 1000).toFixed(1)}km`
}

/**
 * 过滤高德 POI：健身房 typecode 前 4 位 0801，公园本体 1101（1102 是园内景点）。
 * JS API 的 searchNearBy 结果常常不带 typecode，因此用 type 文本兜底：
 * 公园本体最后一段是「公园」，健身房属于「体育休闲服务」。
 * 过滤后为空时回退原始列表，避免误杀导致空态。
 */
export function filterPois(list, kind) {
  const source = Array.isArray(list) ? list : []
  const prefix = kind === 'gym' ? '0801' : '1101'

  const filtered = source.filter((poi) => {
    const typecode = String(poi?.typecode || '')
    if (typecode) return typecode.slice(0, 4) === prefix

    const segments = String(poi?.type || '')
      .split(';')
      .map((item) => item.trim())
      .filter(Boolean)
    if (kind === 'gym') {
      return segments[0] === '体育休闲服务' || segments.includes('健身中心')
    }
    return segments[segments.length - 1] === '公园'
  })

  return filtered.length ? filtered : source
}

