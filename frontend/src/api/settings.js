import { request } from './client.js'

export const getOeeSettings = () => request('/settings/oee')
export const saveOeeSettings = (body) => request('/settings/oee', { method: 'PUT', body })
export const getShifts = () => request('/settings/shifts')
export const saveShifts = (body) => request('/settings/shifts', { method: 'PUT', body })
export const deleteShifts = (id) => request(`/settings/shifts/${id}`, { method: 'DELETE' })
export const getReasons = () => request('/settings/reasons')
export const addReason = (body) => request('/settings/reasons', { method: 'POST', body })
export const updateReason = (id, body) => request(`/settings/reasons/${id}`, { method: 'PUT', body })
export const deleteReason = (id) => request(`/settings/reasons/${id}`, { method: 'DELETE' })
export const getMail = () => request('/settings/mail')
export const saveMail = (body) => request('/settings/mail', { method: 'PUT', body })
export const sendMail = () => request('/settings/mail/send', { method: 'POST' })
