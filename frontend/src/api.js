const BASE = '/api';

async function req(path, opts = {}) {
  const res = await fetch(`${BASE}${path}`, opts);
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || res.statusText);
  }
  if (res.status === 204) return null;
  return res.json();
}

export const api = {
  health: () => fetch('/health').then(async (res) => { if (!res.ok) throw new Error((await res.text()) || res.statusText); return res.json(); }),
  listDocuments: () => req('/v1/documents'),
  uploadDocument: (file) => {
    const fd = new FormData();
    fd.append('file', file);
    return req('/v1/documents/upload', { method: 'POST', body: fd });
  },
  deleteDocument: (id) => req(`/v1/documents/${id}`, { method: 'DELETE' }),
  queryRag: (body) => req('/v1/rag/query', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(body) }),
  listAttackCases: () => req('/v1/attacks/cases'),
  simulateAttack: (body) => req('/v1/attacks/simulate', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(body) }),
  seedPoisonedDoc: () => req('/v1/attacks/seed-poisoned-document', { method: 'POST' }),
  listHistory: () => req('/v1/history/'),
  saveHistory: (body) => req('/v1/history/', { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(body) }),
  deleteHistory: (id) => req(`/v1/history/${id}`, { method: 'DELETE' }),
};
