import { request } from './client.js'

export const getStatus = () => request('/system/status')
export const makeBackup = () => request('/system/backup', { method: 'POST' })
