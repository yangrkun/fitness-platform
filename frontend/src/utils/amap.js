const AMAP_KEY = import.meta.env.VITE_AMAP_KEY
const AMAP_SECURITY = import.meta.env.VITE_AMAP_SECURITY

export const hasAmapKey = Boolean(AMAP_KEY)

let amapPromise = null

/** 动态加载高德 JS API；无 Key 直接 reject，不插入 script。 */
export function loadAmap() {
  if (!hasAmapKey) {
    return Promise.reject(new Error('AMAP_KEY_MISSING'))
  }
  if (window.AMap) {
    return Promise.resolve(window.AMap)
  }
  if (amapPromise) {
    return amapPromise
  }

  amapPromise = new Promise((resolve, reject) => {
    // 安全密钥必须在脚本加载前设置
    window._AMapSecurityConfig = { securityJsCode: AMAP_SECURITY || '' }

    const script = document.createElement('script')
    script.src =
      'https://webapi.amap.com/maps?v=2.0' +
      `&key=${encodeURIComponent(AMAP_KEY)}` +
      '&plugin=AMap.PlaceSearch,AMap.Geolocation'
    script.async = true

    const timer = window.setTimeout(() => {
      cleanup()
      reject(new Error('AMAP_LOAD_TIMEOUT'))
    }, 10000)

    function cleanup() {
      window.clearTimeout(timer)
      script.onload = null
      script.onerror = null
    }

    script.onload = () => {
      cleanup()
      if (window.AMap) resolve(window.AMap)
      else reject(new Error('AMAP_LOAD_FAILED'))
    }
    script.onerror = () => {
      cleanup()
      reject(new Error('AMAP_LOAD_FAILED'))
    }

    document.head.appendChild(script)
  })

  return amapPromise
}
