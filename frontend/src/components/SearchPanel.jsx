import { useState, useRef, useEffect } from 'react'
import styles from './SearchPanel.module.css'
import ResultCard from './ResultCard.jsx'

export default function SearchPanel({ onSelect, selectedTable, onSearchComplete }) {
  const [query,   setQuery]   = useState('')
  const [results, setResults] = useState(null)   // null = pristine
  const [loading, setLoading] = useState(false)
  const [error,   setError]   = useState(null)
  const [sourceFilter, setSourceFilter] = useState('all') // all | uploaded | sap-doc
  const inputRef = useRef(null)

  // Focus on mount
  useEffect(() => { inputRef.current?.focus() }, [])

  async function handleSearch(e) {
    e.preventDefault()
    const q = query.trim()
    if (!q) return

    setLoading(true)
    setError(null)
    setResults(null)

    try {
      const { fetchSearch } = await import('../api.js')
      const data = await fetchSearch(q)
      
      // Group by table
      const groups = data.reduce((acc, item) => {
        if (!acc[item.table]) acc[item.table] = []
        acc[item.table].push(item)
        return acc
      }, {})

      const groupedResults = Object.keys(groups).map(tableName => {
        const fields = groups[tableName]
        const maxScore = Math.max(...fields.map(f => f.score))
        const uploadedCount = fields.filter(f => f.data_source === 'uploaded').length
        const sapCount = fields.filter(f => f.data_source === 'sap-doc').length
        let source = 'sap-doc'
        if (uploadedCount > 0 && sapCount > 0) source = 'mixed'
        else if (uploadedCount > 0) source = 'uploaded'

        return {
          table: tableName,
          fields,
          maxScore,
          source,
          sourceCounts: {
            uploaded: uploadedCount,
            sapDoc: sapCount,
          },
          // Use the first field's description for the card if it's the only one
          description: fields.length === 1 ? fields[0].description : `${fields.length} campos encontrados para esta busca.`
        }
      }).sort((a, b) => b.maxScore - a.maxScore)

      setResults(groupedResults)
      // Send raw results back to parent for RAG context
      if (onSearchComplete) onSearchComplete(q, data)
    } catch (err) {
      setError(err.message || 'Não foi possível conectar à API.')
    } finally {
      setLoading(false)
    }
  }

  const isPristine = results === null && !error && !loading
  const filteredResults = results === null
    ? null
    : results.filter((r) => {
      if (sourceFilter === 'all') return true
      if (sourceFilter === 'uploaded') return r.sourceCounts.uploaded > 0
      if (sourceFilter === 'sap-doc') return r.sourceCounts.sapDoc > 0
      return true
    })

  const sourceStats = (results || []).reduce(
    (acc, r) => {
      if (r.sourceCounts.uploaded > 0) acc.uploaded += 1
      if (r.sourceCounts.sapDoc > 0) acc.sapDoc += 1
      return acc
    },
    { uploaded: 0, sapDoc: 0 }
  )

  return (
    <section className={styles.panel} aria-label="Busca e resultados">
      {/* Search form */}
      <div className={styles.searchArea}>
        <form
          className={styles.form}
          onSubmit={handleSearch}
          role="search"
          aria-label="Busca semântica de tabelas SAP"
        >
          <input
            ref={inputRef}
            id="search-input"
            className={styles.input}
            type="search"
            autoComplete="off"
            spellCheck={false}
            value={query}
            onChange={e => setQuery(e.target.value)}
            placeholder="ex: tabela que guarda notificações de qualidade"
            aria-label="Consulta de busca semântica"
          />
          <button
            id="search-btn"
            className={styles.btn}
            type="submit"
            disabled={loading || !query.trim()}
            aria-label="Buscar"
          >
            {loading ? (
              <>
                <span className={styles.btnSpinner} aria-hidden="true" />
                Buscando…
              </>
            ) : 'Buscar'}
          </button>
        </form>
      </div>

      {/* Results area */}
      <div className={styles.results} aria-live="polite" aria-atomic="false">
        {/* Pristine state */}
        {isPristine && (
          <div className={styles.emptyState}>
            <div className={styles.emptyIcon} aria-hidden="true">🗂️</div>
            <p>Digite uma busca para explorar as tabelas SAP</p>
          </div>
        )}

        {/* Loading skeleton */}
        {loading && (
          <div className={styles.skeletonList} role="status" aria-label="Carregando resultados">
            {[...Array(5)].map((_, i) => (
              <div key={i} className={styles.skeleton} style={{ animationDelay: `${i * 80}ms` }} />
            ))}
          </div>
        )}

        {/* Error */}
        {error && (
          <div className={styles.errorBox} role="alert">
            <span className={styles.errorIcon}>⚠</span>
            {error}
          </div>
        )}

        {/* Results */}
        {results !== null && !loading && (
          <>
            {results.length > 0 && (
              <div className={styles.sourceFilters}>
                <span className={styles.filterLabel}>Origem:</span>
                <button
                  type="button"
                  className={`${styles.filterBtn} ${sourceFilter === 'all' ? styles.filterActive : ''}`}
                  onClick={() => setSourceFilter('all')}
                >
                  Todos ({results.length})
                </button>
                <button
                  type="button"
                  className={`${styles.filterBtn} ${sourceFilter === 'uploaded' ? styles.filterActive : ''}`}
                  onClick={() => setSourceFilter('uploaded')}
                >
                  Uploaded ({sourceStats.uploaded})
                </button>
                <button
                  type="button"
                  className={`${styles.filterBtn} ${sourceFilter === 'sap-doc' ? styles.filterActive : ''}`}
                  onClick={() => setSourceFilter('sap-doc')}
                >
                  SAP-Doc ({sourceStats.sapDoc})
                </button>
              </div>
            )}

            {filteredResults.length === 0 ? (
              <div className={styles.emptyState}>
                <div className={styles.emptyIcon} aria-hidden="true">🔎</div>
                <p>Nenhum resultado para o filtro de origem selecionado.</p>
              </div>
            ) : (
              <>
                <p className={styles.resultsCount}>
                  {filteredResults.length} tabela{filteredResults.length !== 1 ? 's' : ''} encontrada{filteredResults.length !== 1 ? 's' : ''}
                </p>
                {filteredResults.map((item, idx) => (
                  <ResultCard
                    key={`${item.table}-${idx}`}
                    item={{
                      table: item.table,
                      field: `${item.fields.length} campos`,
                      description: item.description,
                      score: item.maxScore,
                      data_source: item.source,
                    }}
                    index={idx}
                    isActive={selectedTable === item.table}
                    onClick={() => {
                      const preferred = sourceFilter === 'all'
                        ? item.fields[0]
                        : item.fields.find((f) => f.data_source === sourceFilter) || item.fields[0]
                      onSelect(preferred)
                    }}
                  />
                ))}
              </>
            )}
          </>
        )}
      </div>
    </section>
  )
}
