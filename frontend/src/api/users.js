import { request } from './client.js'

export const listUsers = () => request('/users')
export const addUser = (body) => request('/users', { method: 'POST', body })
export const updateUser = (id, body) => request(`/users/${id}`, { method: 'PUT', body })
export const resetPassword = (id, password) =>
  request(`/users/${id}/password`, { method: 'POST', body: { password } })
