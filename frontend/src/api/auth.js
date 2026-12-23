import { request } from './client.js'

export const getMe = () => request('/auth/me')
export const login = (username, password) =>
  request('/auth/login', { method: 'POST', body: { username, password } })
export const logout = () => request('/auth/logout', { method: 'POST' })
export const changePassword = (current_password, new_password) =>
  request('/auth/password', { method: 'POST', body: { current_password, new_password } })
