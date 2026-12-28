let csrfToken = ''
let unauthorizedHandler: ((reason: string) => void) | null = null

export function setCsrfToken(token: string) {
  csrfToken = token
}

export function setUnauthorizedHandler(fn: ((reason: string) => void) | null) {
  unauthorizedHandler = fn
}

export async function apiFetch<T>(
  path: string,
  init: RequestInit & { timeoutMs?: number } = {},
): Promise<T> {
  const { timeoutMs, ...fetchInit } = init
  const headers = new Headers(fetchInit.headers)
  const method = (fetchInit.method || 'GET').toUpperCase()
  if (csrfToken && ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
    headers.set('X-CSRF-Token', csrfToken)
  }
  if (fetchInit.body && !(fetchInit.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  const controller = timeoutMs && timeoutMs > 0 ? new AbortController() : null
  const timer = controller ? window.setTimeout(() => controller.abort(), timeoutMs) : null
  let resp: Response
  try {
    resp = await fetch(path, {
      ...fetchInit,
      headers,
      credentials: 'include',
      signal: controller?.signal ?? fetchInit.signal,
    })
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new Error('Request timed out while waiting for the server. Please check server status and retry.')
    }
    throw err
  } finally {
    if (timer !== null) window.clearTimeout(timer)
  }
  const ct = resp.headers.get('content-type') || ''
  const data = ct.includes('application/json') ? await resp.json() : await resp.text()
  if (!resp.ok) {
    const msg =
      typeof data === 'object' && data !== null
        ? (data as { message?: string; detail?: string }).message ||
          (data as { detail?: string }).detail ||
          `HTTP ${resp.status}`
        : `HTTP ${resp.status}`
    // Automatically redirect to Sign In if session expired or server restarted (except auth check/login itself)
    if (
      resp.status === 401 &&
      !path.startsWith('/api/auth/login') &&
      !path.startsWith('/api/auth/register') &&
      !path.startsWith('/api/auth/me')
    ) {
      csrfToken = ''
      unauthorizedHandler?.('Your session expired or the server restarted. Please sign in again to continue.')
    }
    throw new Error(msg)
  }
  return data as T
}

export function badgeForStatus(status: string): { label: string; cls: string } {
  switch (status) {
    case 'ENACTED_COMMENCED':
      return { label: 'Commenced', cls: 'bg-emerald-50 text-emerald-800 border-emerald-200' }
    case 'PARTIALLY_COMMENCED':
      return { label: 'Partially Commenced', cls: 'bg-amber-50 text-amber-800 border-amber-200' }
    case 'ENACTED_PENDING_COMMENCEMENT':
      return { label: 'Pending Commencement', cls: 'bg-orange-50 text-orange-800 border-orange-200' }
    case 'DRAFT':
      return { label: 'Draft — Not Enforceable', cls: 'bg-rose-50 text-rose-800 border-rose-200' }
    case 'SUPERSEDED':
      return { label: 'Superseded', cls: 'bg-slate-100 text-slate-700 border-slate-300' }
    default:
      return { label: 'Unverified Upload', cls: 'bg-slate-100 text-slate-700 border-slate-300' }
  }
}
