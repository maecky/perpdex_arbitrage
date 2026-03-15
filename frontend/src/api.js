const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api'

function buildUrl(path, params = {}) {
  const url = new URL(`${API_BASE_URL}${path}`, window.location.origin)

  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      url.searchParams.set(key, value)
    }
  })

  return `${url.pathname}${url.search}`
}

async function request(path, params) {
  const response = await fetch(buildUrl(path, params))

  if (!response.ok) {
    throw new Error(`Request failed: ${response.status} ${response.statusText}`)
  }

  return response.json()
}

export function getExchanges() {
  return request('/exchanges')
}

export function getFundingLatest(params = {}) {
  return request('/funding/latest', params)
}

export function getFundingHistory(params) {
  return request('/funding/history', params)
}

export function getInstruments(params = {}) {
  return request('/instruments', params)
}
