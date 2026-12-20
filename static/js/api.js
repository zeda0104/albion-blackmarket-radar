// 集中管理所有後端 REST API 呼叫，支援可選 X-Access-Token 標頭

export async function apiFetch(url, options = {}) {
  const headers = { ...(options.headers || {}) };
  const token = (localStorage.getItem('albion_access_token') || '').trim();
  if (token) {
    headers['X-Access-Token'] = token;
  }
  return fetch(url, { ...options, headers });
}

export function apiGetSpecs() {
  return apiFetch('/api/specs', { cache: 'no-store' });
}

export function apiSaveSpecs(payload) {
  return apiFetch('/api/specs', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    cache: 'no-store',
    body: JSON.stringify(payload),
  });
}

export function apiGetRadar() {
  return apiFetch('/api/radar', { cache: 'no-store' });
}

export function apiTriggerScan() {
  return apiFetch('/api/scan', { method: 'POST' });
}

export function apiSaveConfig(payload) {
  return apiFetch('/api/config', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function apiRefreshMaterials() {
  return apiFetch('/api/materials/refresh', { method: 'POST', cache: 'no-store' });
}

export function apiSaveManualMaterialPrice(payload) {
  return apiFetch('/api/materials/manual-price', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function apiRefreshArtifacts() {
  return apiFetch('/api/artifacts/refresh', { method: 'POST', cache: 'no-store' });
}

export function apiSaveManualArtifactPrice(payload) {
  return apiFetch('/api/artifacts/manual-price', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function apiGetRefining() {
  return apiFetch('/api/refining', { cache: 'no-store' });
}

export function apiRefreshRefining() {
  return apiFetch('/api/refining/refresh', { method: 'POST', cache: 'no-store' });
}

export function apiSaveManualRefiningPrice(payload) {
  return apiFetch('/api/refining/manual-price', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function apiFetchMarketDepth(payload) {
  return apiFetch('/api/market-depth', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function apiGetLedger() {
  return apiFetch('/api/ledger');
}

export function apiAddLedger(payload) {
  return apiFetch('/api/ledger', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
}

export function apiDeleteLedger(id) {
  return apiFetch(`/api/ledger/${id}`, { method: 'DELETE' });
}

export function apiRestoreLedger(records) {
  return apiFetch('/api/ledger/restore', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(records),
  });
}
