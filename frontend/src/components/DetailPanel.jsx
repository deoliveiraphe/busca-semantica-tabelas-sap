import { useEffect, useState } from 'react'
import styles from './DetailPanel.module.css'

export default function DetailPanel({ item, onClose }) {
  const [fields, setFields] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [sourceFilter, setSourceFilter] = useState('all') // all | uploaded | sap-doc

  // Fetch table fields when item changes
  useEffect(() => {
    if (!item) return

    let cancelled = false
    setFields(null)
    setError(null)
    setLoading(true)
    setSourceFilter('all')

    async function load() {
      try {
        const { fetchTable } = await import('../api.js')
        const data = await fetchTable(item.table)
        if (!cancelled) setFields(data)
      } catch (err) {
        if (!cancelled) setError(err.message || 'Erro ao carregar campos.')
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    load()
    return () => { cancelled = true }
  }, [item?.table])

  /* No table selected */
  if (!item) {
    return (
      <section className={styles.panel} aria-label="Detalhes da tabela">
        <div className={styles.emptyState}>
          <div className={styles.emptyIcon} aria-hidden="true">📋</div>
          <h2 className={styles.emptyTitle}>Nenhuma tabela selecionada</h2>
          <p className={styles.emptyText}>
            Clique em um resultado para ver todos os campos da tabela
          </p>
        </div>
      </section>
    )
  }

  const sourceStats = (fields || []).reduce(
    (acc, f) => {
      if (f.data_source === 'uploaded') acc.uploaded += 1
      else if (f.data_source === 'sap-doc') acc.sapDoc += 1
      else acc.other += 1
      return acc
    },
    { uploaded: 0, sapDoc: 0, other: 0 }
  )

  const filteredFields = (fields || []).filter((f) => {
    if (sourceFilter === 'all') return true
    return f.data_source === sourceFilter
  })

  const headerSource = item?.data_source === 'uploaded'
    ? 'Uploaded'
    : item?.data_source === 'mixed'
      ? 'Misto'
      : 'SAP-Doc'

  return (
    <section
      className={styles.panel}
      aria-label={`Detalhes da tabela ${item.table}`}
    >
      {/* Header */}
      <div className={styles.header}>
        <div className={styles.headerMeta}>
          <span className={styles.headerLabel}>Tabela SAP</span>
          <div className={styles.headerNames}>
            <span className={styles.tableName}>{item.table}</span>
            {item.description && (
              <span className={styles.tableDesc}>{item.description}</span>
            )}
          </div>
        </div>

        <div className={styles.headerActions}>
          <div className={[styles.sourceBadge, styles[`source${headerSource === 'Uploaded' ? 'uploaded' : headerSource === 'Misto' ? 'mixed' : 'sapdoc'}`]].join(' ')}>
            {headerSource}
          </div>
          <div className={styles.fieldBadge}>
            {item.field}
          </div>
          <button
            id="detail-close-btn"
            className={styles.closeBtn}
            onClick={onClose}
            aria-label="Fechar painel de detalhes"
            title="Fechar"
          >
            ✕
          </button>
        </div>
      </div>

      {/* Body */}
      <div className={styles.body}>
        {/* Loading */}
        {loading && (
          <div className={styles.loadingState} role="status" aria-label="Carregando campos">
            <div className={styles.spinner} aria-hidden="true" />
            <span>Carregando campos da tabela…</span>
          </div>
        )}

        {/* Error */}
        {error && (
          <div className={styles.errorBox} role="alert">
            <span>⚠</span>
            Não foi possível carregar os campos: {error}
          </div>
        )}

        {/* Fields table */}
        {fields && !loading && (
          <>
            <div className={styles.tableHeader}>
              <p className={styles.fieldsCount}>
                <strong>{filteredFields.length}</strong> campo{filteredFields.length !== 1 ? 's' : ''} encontrado{filteredFields.length !== 1 ? 's' : ''}
              </p>
              <div className={styles.filters}>
                <button
                  type="button"
                  className={`${styles.filterBtn} ${sourceFilter === 'all' ? styles.filterActive : ''}`}
                  onClick={() => setSourceFilter('all')}
                >
                  Todos ({fields.length})
                </button>
                <button
                  type="button"
                  className={`${styles.filterBtn} ${sourceFilter === 'uploaded' ? styles.filterActive : ''}`}
                  onClick={() => setSourceFilter('uploaded')}
                  disabled={sourceStats.uploaded === 0}
                >
                  Uploaded ({sourceStats.uploaded})
                </button>
                <button
                  type="button"
                  className={`${styles.filterBtn} ${sourceFilter === 'sap-doc' ? styles.filterActive : ''}`}
                  onClick={() => setSourceFilter('sap-doc')}
                  disabled={sourceStats.sapDoc === 0}
                >
                  SAP-Doc ({sourceStats.sapDoc})
                </button>
              </div>
            </div>

            <div className={styles.tableWrap}>
              <table className={styles.table} aria-label={`Campos da tabela ${item.table}`}>
                <thead>
                  <tr>
                    <th scope="col">Campo</th>
                    <th scope="col">Tipo</th>
                    <th scope="col" className={styles.thRight}>Tam.</th>
                    <th scope="col">Descrição</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredFields.map((f, i) => (
                    <tr
                      key={`${f.field}-${i}`}
                      className={f.field === item.field ? styles.highlightRow : ''}
                    >
                      <td className={styles.tdField}>{f.field}</td>
                      <td className={styles.tdType}>{f.datatype}</td>
                      <td className={styles.tdLen}>{f.length ?? '—'}</td>
                      <td className={styles.tdDesc}>
                        <div className={styles.descWrap}>
                          <span className={!f.description ? styles.emptyDesc : ''}>
                            {f.description || 'Sem descrição disponível'}
                          </span>
                          {f.description_source?.startsWith('ai-') && (
                            <span
                              className={styles.descBadge}
                              title={`Descrição gerada por IA (confiança ${(Number(f.description_confidence || 0) * 100).toFixed(0)}%)`}
                            >
                              IA {(Number(f.description_confidence || 0) * 100).toFixed(0)}%
                            </span>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </section>
  )
}
