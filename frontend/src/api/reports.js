import { request } from './client.js'

const query = ({ first, last, machine }) =>
  new URLSearchParams({ first, last, ...(machine && { machine }) }).toString()

export const getReport = (filter) => request(`/reports?${query(filter)}`)
export const excelUrl = (filter) => `/api/reports/excel?${query(filter)}`
export const pdfUrl = (filter) => `/api/reports/pdf?${query(filter)}`
