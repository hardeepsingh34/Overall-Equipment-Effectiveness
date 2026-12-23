import { request } from './client.js'

export const getMachines = () => request('/operator/machines')
export const getMachineShift = (id, shift) => request(`/operator/machines/${id}?shift=${shift}`)
export const setBreakdownReason = (id, reason_id) =>
  request(`/operator/breakdowns/${id}`, { method: 'PUT', body: { reason_id } })
export const addReject = (id, body) => request(`/operator/machines/${id}/rejects`, { method: 'POST', body })
export const deleteReject = (id) => request(`/operator/rejects/${id}`, { method: 'DELETE' })
