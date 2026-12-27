const root = '/api/v1/runs'

export class ApiError extends Error {
  constructor(message, status) {
    super(message)
    this.status = status
  }
}

let publicSession
async function readyPublicSession() {
  if (import.meta.env.VITE_SIAZAR_PUBLIC_DEMO !== 'true') return
  // Establish the browser cookie before concurrent initial history and create calls.
  if (!publicSession) {
    publicSession = fetch(root + '?page_size=1').then(response => {
      if (!response.ok) throw new ApiError('Demo is unavailable. Try again shortly.', response.status)
    }).catch(error => { publicSession = undefined; throw error })
  }
  await publicSession
}

async function request(path = '', { method = 'GET', body, signal } = {}) {
  const multipart = body instanceof FormData
  let response
  try {
    await readyPublicSession()
    response = await fetch(root + path, {
      method,
      signal,
      headers: body && !multipart ? { 'Content-Type': 'application/json' } : undefined,
      body: body && !multipart ? JSON.stringify(body) : body,
    })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new ApiError('Could not reach the local Siazar API. Check that it is running.')
  }
  if (response.status === 204) return
  const data = await response.json().catch(() => null)
  if (!response.ok || !data) {
    throw new ApiError(
      data?.message || 'The local API did not respond as expected. Check that it is running.',
      response.status,
    )
  }
  return data
}

export const api = {
  create: (sample = false) => request('', { method: 'POST', body: { sample } }),
  history: (page = 1, pageSize = 10, signal) =>
    request(`?page=${page}&page_size=${pageSize}`, { signal }),
  get: (id) => request(`/${id}?include_previews=true`),
  upload: (id, kind, file, revision) => {
    const body = new FormData()
    body.set('file', file)
    return request(`/${id}/files/${kind}?revision=${revision}`, { method: 'PUT', body })
  },
  mapping: (id, revision, mappings) =>
    request(`/${id}/mapping`, { method: 'PUT', body: { revision, ...mappings } }),
  compare: (id, revision) =>
    request(`/${id}/compare`, { method: 'POST', body: { revision } }),
  items: (id, params, signal) =>
    request(`/${id}/items?${new URLSearchParams(params)}`, { signal }),
  decisions: (id, revision, decisions) =>
    request(`/${id}/decisions`, { method: 'PUT', body: { revision, decisions } }),
  finalize: (id, revision) =>
    request(`/${id}/finalize`, { method: 'POST', body: { revision } }),
  remove: (id) => request(`/${id}`, { method: 'DELETE' }),
  download: (id, kind) => `${root}/${id}/export/${kind}`,
}

const selectAllPageSize = 100

export async function getUnapprovedChanges(runId) {
  const pending = []
  let page = 1
  let total
  do {
    const result = await api.items(runId, { classification: 'changed', page, page_size: selectAllPageSize })
    total = result.total
    for (const item of result.items) {
      if (item.decision !== 'approve') pending.push({ item_id: item.id, decision: 'approve' })
    }
    page += 1
  } while ((page - 1) * selectAllPageSize < total)
  return pending
}
