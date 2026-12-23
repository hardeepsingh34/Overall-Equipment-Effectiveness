const OFFLINE = 'Cannot reach the server. Check that it is running.'

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

export async function request(path, { method = 'GET', body, file } = {}) {
  let response
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: body ? { 'Content-Type': 'application/json' } : undefined,
      body: file ?? (body && JSON.stringify(body)),
    })
  } catch {
    throw new ApiError(OFFLINE, 0)
  }
  if (response.status === 204) return null
  const data = await response.json().catch(() => null)
  if (response.ok) return data
  const detail = Array.isArray(data?.detail)
    ? data.detail.map((d) => d.msg.replace('Value error, ', '')).join('. ')
    : data?.detail
  throw new ApiError(detail || OFFLINE, response.status)
}
