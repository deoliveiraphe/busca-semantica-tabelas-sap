import { useEffect, useMemo, useState } from 'react'
import styles from './DatasetManager.module.css'
import {
  deleteDataset,
  fetchDatasets,
  reprocessDataset,
  uploadDataset,
} from '../api.js'

function formatTimestamp(ts) {
  if (!ts) return '—'
  try {
    const date = new Date(ts * 1000)
    return date.toLocaleString('pt-BR')
  } catch {
    return '—'
  }
}

export default function DatasetManager() {
  const [tableName, setTableName] = useState('')
  const [file, setFile] = useState(null)
  const [datasets, setDatasets] = useState([])
  const [loadingList, setLoadingList] = useState(false)
  const [uploading, setUploading] = useState(false)
  const [busyDataset, setBusyDataset] = useState('')
  const [status, setStatus] = useState('idle') // idle | success | error
  const [message, setMessage] = useState('')

  useEffect(() => {
    loadDatasets()
  }, [])

  async function loadDatasets() {
    setLoadingList(true)
    try {
      const data = await fetchDatasets()
      setDatasets(data)
    } catch (err) {
      setStatus('error')
      setMessage(err.message || 'Erro ao carregar datasets.')
    } finally {
      setLoadingList(false)
    }
  }

  async function handleUpload(e) {
    e.preventDefault()
    const table = tableName.trim().toUpperCase()
    if (!table || !file) return

    setUploading(true)
    setStatus('idle')
    setMessage('')

    try {
      const res = await uploadDataset(table, file)
      setStatus('success')
      setMessage(
        `Upload concluído para ${res.table_name}: ${res.indexed} campos indexados (${res.ai_enriched} enriquecidos por IA).`
      )
      setTableName('')
      setFile(null)
      loadDatasets()
    } catch (err) {
      setStatus('error')
      setMessage(err.message || 'Erro no upload do dataset.')
    } finally {
      setUploading(false)
    }
  }

  async function handleReprocess(datasetId) {
    setBusyDataset(datasetId)
    setStatus('idle')
    setMessage('')
    try {
      const res = await reprocessDataset(datasetId)
      setStatus('success')
      setMessage(`Dataset ${datasetId} reprocessado com sucesso (${res.document_count} documentos).`)
      loadDatasets()
    } catch (err) {
      setStatus('error')
      setMessage(err.message || 'Erro ao reprocessar dataset.')
    } finally {
      setBusyDataset('')
    }
  }

  async function handleDelete(datasetId) {
    const confirmed = window.confirm(`Remover dataset ${datasetId}? Esta ação não pode ser desfeita.`)
    if (!confirmed) return

    setBusyDataset(datasetId)
    setStatus('idle')
    setMessage('')
    try {
      const res = await deleteDataset(datasetId)
      setStatus('success')
      setMessage(`Dataset removido. ${res.removed_documents} documentos apagados.`)
      loadDatasets()
    } catch (err) {
      setStatus('error')
      setMessage(err.message || 'Erro ao remover dataset.')
    } finally {
      setBusyDataset('')
    }
  }

  const isActionLocked = useMemo(() => uploading || busyDataset !== '', [uploading, busyDataset])

  return (
    <div className={styles.wrapper}>
      <section className={styles.card}>
        <h3 className={styles.title}>Upload de Amostra Real (CSV)</h3>
        <p className={styles.hint}>
          Envie um CSV com resultado de SELECT * para indexar schema real da tabela.
        </p>

        <form className={styles.form} onSubmit={handleUpload}>
          <div className={styles.row}>
            <label htmlFor="upload-table">Tabela SAP</label>
            <input
              id="upload-table"
              className={styles.input}
              value={tableName}
              onChange={(e) => setTableName(e.target.value.toUpperCase())}
              placeholder="QMEL"
              disabled={isActionLocked}
            />
          </div>

          <div className={styles.row}>
            <label htmlFor="upload-file">Arquivo CSV</label>
            <input
              id="upload-file"
              type="file"
              accept=".csv,text/csv"
              className={styles.fileInput}
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              disabled={isActionLocked}
            />
          </div>

          <button
            className={styles.primaryBtn}
            type="submit"
            disabled={isActionLocked || !tableName.trim() || !file}
          >
            {uploading ? 'Enviando...' : 'Enviar Dataset'}
          </button>
        </form>
      </section>

      {message && (
        <div className={`${styles.alert} ${status === 'success' ? styles.success : styles.error}`}>
          {message}
        </div>
      )}

      <section className={styles.card}>
        <div className={styles.tableHead}>
          <h3 className={styles.title}>Datasets Enviados</h3>
          <button className={styles.ghostBtn} onClick={loadDatasets} disabled={loadingList || isActionLocked}>
            Atualizar
          </button>
        </div>

        {loadingList ? (
          <p className={styles.hint}>Carregando datasets...</p>
        ) : datasets.length === 0 ? (
          <p className={styles.hint}>Nenhum dataset enviado ainda.</p>
        ) : (
          <div className={styles.tableWrap}>
            <table className={styles.table}>
              <thead>
                <tr>
                  <th>Dataset</th>
                  <th>Tabelas</th>
                  <th>Campos</th>
                  <th>IA</th>
                  <th>Upload</th>
                  <th>Ações</th>
                </tr>
              </thead>
              <tbody>
                {datasets.map((d) => {
                  const locked = busyDataset === d.id
                  return (
                    <tr key={d.id}>
                      <td>
                        <div className={styles.datasetCell}>
                          <span className={styles.datasetId}>{d.id}</span>
                          <span className={styles.filename}>{d.filename}</span>
                        </div>
                      </td>
                      <td>{d.tables.join(', ') || '—'}</td>
                      <td>{d.total_fields}</td>
                      <td>{d.ai_enriched}</td>
                      <td>{formatTimestamp(d.upload_timestamp)}</td>
                      <td>
                        <div className={styles.actions}>
                          <button
                            className={styles.actionBtn}
                            onClick={() => handleReprocess(d.id)}
                            disabled={isActionLocked}
                          >
                            {locked ? '...' : 'Reprocessar'}
                          </button>
                          <button
                            className={`${styles.actionBtn} ${styles.danger}`}
                            onClick={() => handleDelete(d.id)}
                            disabled={isActionLocked}
                          >
                            Remover
                          </button>
                        </div>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}
