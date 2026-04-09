import { useState, useEffect } from 'react'
import styles from './AdminIngest.module.css'
import { fetchIngest, fetchTables } from '../api.js'
import DatasetManager from './DatasetManager.jsx'
import TableDocumentManager from './TableDocumentManager.jsx'

export default function AdminIngest({ onClose }) {
  const [activeTab, setActiveTab] = useState('ingest') // ingest | datasets | management
  const [tablesInput, setTablesInput] = useState('')
  const [status, setStatus] = useState('idle') // idle, loading, success, error
  const [message, setMessage] = useState('')
  const [indexedTables, setIndexedTables] = useState([])

  useEffect(() => {
    loadTables()
  }, [])

  async function loadTables() {
    try {
      const data = await fetchTables()
      setIndexedTables(data)
    } catch (err) {
      console.error(err)
    }
  }

  async function handleSubmit(e) {
    e.preventDefault()
    if (!tablesInput.trim()) return

    const tablesList = tablesInput
      .split(/[\s,]+/)
      .map(t => t.trim().toUpperCase())
      .filter(t => t)

    if (tablesList.length === 0) return

    setStatus('loading')
    setMessage(`Ingerindo ${tablesList.length} tabelas, aguarde... (isso pode levar alguns segundos devido ao web scraping e embedding local)`)

    try {
      const res = await fetchIngest(tablesList)
      setStatus('success')
      const aiEnriched = typeof res.ai_enriched === 'number' ? res.ai_enriched : 0
      const uploadedUsed = typeof res.uploaded_used === 'number' ? res.uploaded_used : 0
      setMessage(`Sucesso! ${res.indexed} documentos indexados (${aiEnriched} descrições enriquecidas por IA). Tabelas via upload: ${uploadedUsed}. Falhas: ${res.failed.join(', ') || 'nenhuma'}. Total no banco: ${res.doc_count}`)
      setTablesInput('')
      loadTables()
    } catch (err) {
      setStatus('error')
      setMessage(err.message || 'Erro inesperado ao ingerir dados.')
    }
  }

  return (
    <div className={styles.overlay} onClick={onClose} role="dialog" aria-modal="true">
      <div className={styles.modal} onClick={e => e.stopPropagation()}>
        <header className={styles.header}>
          <h2>Painel Administrativo</h2>
          <button className={styles.closeBtn} onClick={onClose} aria-label="Fechar painel">✕</button>
        </header>

        <div className={styles.tabs}>
          <button
            className={`${styles.tabBtn} ${activeTab === 'ingest' ? styles.tabActive : ''}`}
            onClick={() => setActiveTab('ingest')}
            type="button"
          >
            Ingest SAP
          </button>
          <button
            className={`${styles.tabBtn} ${activeTab === 'datasets' ? styles.tabActive : ''}`}
            onClick={() => setActiveTab('datasets')}
            type="button"
          >
            Uploads CSV
          </button>
          <button
            className={`${styles.tabBtn} ${activeTab === 'management' ? styles.tabActive : ''}`}
            onClick={() => setActiveTab('management')}
            type="button"
          >
            Gestão Docs/Tabelas
          </button>
        </div>

        <section className={styles.content}>
          {activeTab === 'ingest' ? (
            <>
              <div className={styles.formGroup}>
                <label htmlFor="tables">Ingerir Novas Tabelas SAP</label>
                <p className={styles.hint}>Digite o nome das tabelas separados por vírgula ou espaço (ex: VBAK, VBRK, BKPF).</p>
                <form onSubmit={handleSubmit} className={styles.form}>
                  <textarea
                    id="tables"
                    value={tablesInput}
                    onChange={e => setTablesInput(e.target.value)}
                    placeholder="LIPS KNA1 MARA..."
                    className={styles.textarea}
                    disabled={status === 'loading'}
                  />
                  <button
                    type="submit"
                    className={styles.submitBtn}
                    disabled={status === 'loading' || !tablesInput.trim()}
                  >
                    {status === 'loading' ? 'Processando IA...' : 'Extrair e Vetorizar'}
                  </button>
                </form>
              </div>

              {message && (
                <div className={`${styles.alert} ${styles[status]}`}>
                  {message}
                </div>
              )}

              <div className={styles.listGroup}>
                <h3>Banco Vetorial Atual ({indexedTables.length} Tabelas)</h3>
                <div className={styles.badges}>
                  {indexedTables.length === 0 ? (
                    <span className={styles.empty}>Nenhuma tabela ingerida.</span>
                  ) : (
                    indexedTables.map(t => <span key={t} className={styles.badge}>{t}</span>)
                  )}
                </div>
              </div>
            </>
          ) : activeTab === 'datasets' ? (
            <DatasetManager />
          ) : (
            <TableDocumentManager />
          )}
        </section>
      </div>
    </div>
  )
}
