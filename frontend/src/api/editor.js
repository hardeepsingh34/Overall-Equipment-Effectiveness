import { ApiError, request } from './client.js'

const base = (slug) => `/displays/${encodeURIComponent(slug)}`

export const openEditor = (slug) => request(`${base(slug)}/editor`)
export const getVersion = (slug, number) => request(`${base(slug)}/versions/${number}`)
export const saveDraft = (slug, layout, mark) =>
  request(`${base(slug)}/draft`, { method: 'PUT', body: { layout, base: mark } })
export const discardDraft = (slug) => request(`${base(slug)}/draft`, { method: 'DELETE' })
export const publish = (slug, mark) => request(`${base(slug)}/publish`, { method: 'POST', body: { base: mark } })
export const readAddress = (plcId, address, data_type) =>
  request(`/plcs/${plcId}/read-address`, { method: 'POST', body: { address, data_type } })

export const listImages = () => request('/images')
export const deleteImage = (id) => request(`/images/${id}`, { method: 'DELETE' })
export const addImage = (file) => {
  if (file.size > 2000000) throw new ApiError('The picture is larger than 2 MB.', 400)
  return request(`/images?name=${encodeURIComponent(file.name)}`, { method: 'POST', file })
}
