import { request } from './client.js'

export const getParts = () => request('/planning/parts')
export const addPart = (body) => request('/planning/parts', { method: 'POST', body })
export const updatePart = (id, body) => request(`/planning/parts/${id}`, { method: 'PUT', body })
export const deletePart = (id) => request(`/planning/parts/${id}`, { method: 'DELETE' })
export const getPlan = (day) => request(`/planning/plan/${day}`)
export const getLastPlan = (day) => request(`/planning/plan/${day}/last`)
export const savePlan = (day, rows) => request(`/planning/plan/${day}`, { method: 'PUT', body: { rows } })
