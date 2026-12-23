import { request } from './client.js'

const post = (path, body) => request(path, { method: 'POST', body })
const put = (path, body) => request(path, { method: 'PUT', body })

export const PORTS = { s7: 102, modbus: 502 }

export const listPlcs = () => request('/plcs')
export const getPlc = (id) => request(`/plcs/${id}`)
export const createPlc = (plc) => post('/plcs', plc)
export const updatePlc = (id, plc) => put(`/plcs/${id}`, plc)
export const deletePlc = (id) => request(`/plcs/${id}`, { method: 'DELETE' })
export const testPlc = (plc) => post('/plcs/test', plc)
export const getNetworks = () => request('/plcs/networks')
export const scanNetwork = (network, protocol) => post('/plcs/scan', { network, protocol, port: PORTS[protocol] })

export const getMapping = (id) => request(`/plcs/${id}/mapping`)
export const saveMapping = (id, rows) => put(`/plcs/${id}/mapping`, rows)
export const readValues = (id, rows) => post(`/plcs/${id}/mapping/read`, rows)
export const importSource = (id, db_number, source) =>
  post(`/plcs/${id}/mapping/import`, { db_number, source })
export const searchBlocks = (id, first, last) => post(`/plcs/${id}/blocks/search`, { first, last })
export const viewBlock = (id, db, start) => request(`/plcs/${id}/blocks/${db}?start=${start}`)
