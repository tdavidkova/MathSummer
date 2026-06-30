const BASE = '/api'

async function jget(path) {
  const r = await fetch(`${BASE}${path}`)
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText)
  return r.json()
}

async function jpost(path, body) {
  const r = await fetch(`${BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText)
  return r.json()
}

async function jput(path, body) {
  const r = await fetch(`${BASE}${path}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText)
  return r.json()
}

export const api = {
  status: () => jget('/status'),
  ingest: () => jpost('/ingest'),
  discover: (force = false) => jpost(`/discover?force=${force}`),
  getCategories: () => jget('/categories'),
  putCategories: (cs) => jput('/categories', cs),
  classify: () => jpost('/classify'),
  problems: () => jget('/problems'),
  generate: (req) => jpost('/generate', req),
  async generateDocx(req) {
    const r = await fetch(`${BASE}/generate/docx`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(req),
    })
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText)
    return r.blob()
  },
  async generateDocxFrom(req) {
    const r = await fetch(`${BASE}/generate/docx-from`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(req),
    })
    if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail || r.statusText)
    return r.blob()
  },
}
