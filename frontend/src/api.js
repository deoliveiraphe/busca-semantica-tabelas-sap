const BASE_URL = import.meta.env.VITE_API_URL || `http://${window.location.hostname}:8000`

export async function fetchHealth() {
  const res = await fetch(`${BASE_URL}/health`, {
    signal: AbortSignal.timeout(5000),
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return res.json()
}

export async function fetchSearch(query, topK = 10) {
  const url = `${BASE_URL}/search?q=${encodeURIComponent(query)}&top_k=${topK}`
  const res = await fetch(url, { signal: AbortSignal.timeout(15000) })
  if (!res.ok) throw new Error(`Erro na API: HTTP ${res.status}`)
  return res.json()
}

export async function fetchTable(name) {
  const res = await fetch(`${BASE_URL}/table/${encodeURIComponent(name)}`, {
    signal: AbortSignal.timeout(10000),
  })
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return res.json()
}

export async function fetchIngest(tablesList) {
  const res = await fetch(`${BASE_URL}/ingest`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ tables: tablesList })
  })
  if (!res.ok) {
    let detail = ''
    try {
      const data = await res.json()
      detail = data?.detail || ''
    } catch {
      // ignore JSON parse errors
    }
    throw new Error(detail ? `Falha ao ingerir dados: ${detail}` : `Falha ao ingerir dados (HTTP ${res.status}).`)
  }
  return res.json()
}

export async function fetchChat(query, context) {
  const res = await fetch(`${BASE_URL}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ query, context })
  })
  if (!res.ok) throw new Error('Falha ao gerar resposta do RAG.')
  return res.json()
}

export async function fetchTables() {
  const res = await fetch(`${BASE_URL}/tables`)
  if (!res.ok) throw new Error('Falha ao carregar lista de tabelas.')
  return res.json()
}

export async function uploadDataset(tableName, file) {
  const formData = new FormData()
  formData.append('table_name', tableName)
  formData.append('file', file)

  const res = await fetch(`${BASE_URL}/datasets`, {
    method: 'POST',
    body: formData,
  })

  if (!res.ok) {
    let detail = ''
    try {
      const data = await res.json()
      detail = data?.detail || ''
    } catch {
      // ignore parse errors
    }
    throw new Error(detail ? `Falha no upload: ${detail}` : `Falha no upload (HTTP ${res.status}).`)
  }

  return res.json()
}

export async function fetchDatasets() {
  const res = await fetch(`${BASE_URL}/datasets`)
  if (!res.ok) throw new Error('Falha ao listar datasets.')
  return res.json()
}

export async function deleteDataset(datasetId) {
  const res = await fetch(`${BASE_URL}/datasets/${encodeURIComponent(datasetId)}`, {
    method: 'DELETE',
  })
  if (!res.ok) throw new Error('Falha ao remover dataset.')
  return res.json()
}

export async function reprocessDataset(datasetId) {
  const res = await fetch(`${BASE_URL}/datasets/${encodeURIComponent(datasetId)}/reprocess`, {
    method: 'POST',
  })
  if (!res.ok) throw new Error('Falha ao reprocessar dataset.')
  return res.json()
}

export async function fetchTableManagement() {
  const res = await fetch(`${BASE_URL}/management/tables`)
  if (!res.ok) throw new Error('Falha ao carregar gestão de tabelas.')
  return res.json()
}

export async function deleteTableRecords(tableName, source = 'all') {
  const params = new URLSearchParams({ source })
  const res = await fetch(
    `${BASE_URL}/management/tables/${encodeURIComponent(tableName)}?${params.toString()}`,
    { method: 'DELETE' }
  )

  if (!res.ok) {
    let detail = ''
    try {
      const data = await res.json()
      detail = data?.detail || ''
    } catch {
      // ignore parse errors
    }
    throw new Error(detail ? `Falha ao remover tabela: ${detail}` : 'Falha ao remover tabela.')
  }

  return res.json()
}
