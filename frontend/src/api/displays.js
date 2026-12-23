import { request } from './client.js'

export const getDisplay = (slug) => request(`/displays/${encodeURIComponent(slug)}`)
export const listDisplays = () => request('/displays')
export const updateDisplay = (slug, body) => request(`/displays/${slug}`, { method: 'PUT', body })
