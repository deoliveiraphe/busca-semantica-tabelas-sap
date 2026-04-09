import { useEffect, useMemo, useState } from 'react'
import styles from './TableDocumentManager.module.css'
import { deleteTableRecords, fetchTableManagement } from '../api.js'

function formatTimestamp(ts) {
    if (!ts) return '—'
    try {
        const date = new Date(ts * 1000)
        return date.toLocaleString('pt-BR')
    } catch {
        return '—'
    }
}

export default function TableDocumentManager() {
    const [rows, setRows] = useState([])
    const [loading, setLoading] = useState(false)
    const [busyKey, setBusyKey] = useState('')
    const [status, setStatus] = useState('idle')
    const [message, setMessage] = useState('')
    const [filter, setFilter] = useState('all') // all | uploaded | sap-doc

    useEffect(() => {
        loadRows()
    }, [])

    async function loadRows() {
        setLoading(true)
        try {
            const data = await fetchTableManagement()
            setRows(data)
        } catch (err) {
            setStatus('error')
            setMessage(err.message || 'Erro ao carregar gestão de tabelas/documentos.')
        } finally {
            setLoading(false)
        }
    }

    async function handleDelete(tableName, source) {
        const sourceLabel = source === 'all' ? 'todas as origens' : source
        const confirmed = window.confirm(
            `Remover documentos da tabela ${tableName} (${sourceLabel})? Esta ação não pode ser desfeita.`
        )
        if (!confirmed) return

        const key = `${tableName}:${source}`
        setBusyKey(key)
        setStatus('idle')
        setMessage('')

        try {
            const res = await deleteTableRecords(tableName, source)
            setStatus('success')
            setMessage(
                `Tabela ${tableName}: ${res.removed_documents} documentos removidos (${sourceLabel}). Total no banco: ${res.doc_count}.`
            )
            await loadRows()
        } catch (err) {
            setStatus('error')
            setMessage(err.message || 'Erro ao remover documentos da tabela.')
        } finally {
            setBusyKey('')
        }
    }

    const totals = useMemo(() => {
        return rows.reduce(
            (acc, row) => {
                acc.tables += 1
                acc.documents += row.total_documents
                acc.uploaded += row.uploaded_documents
                acc.sap += row.sap_documents
                return acc
            },
            { tables: 0, documents: 0, uploaded: 0, sap: 0 }
        )
    }, [rows])

    const filteredRows = useMemo(() => {
        if (filter === 'uploaded') {
            return rows.filter((r) => r.uploaded_documents > 0)
        }
        if (filter === 'sap-doc') {
            return rows.filter((r) => r.sap_documents > 0)
        }
        return rows
    }, [rows, filter])

    const isLocked = busyKey !== ''

    return (
        <div className={styles.wrapper}>
            <section className={styles.kpis}>
                <article className={styles.kpiCard}>
                    <span className={styles.kpiLabel}>Tabelas</span>
                    <strong className={styles.kpiValue}>{totals.tables}</strong>
                </article>
                <article className={styles.kpiCard}>
                    <span className={styles.kpiLabel}>Documentos</span>
                    <strong className={styles.kpiValue}>{totals.documents}</strong>
                </article>
                <article className={styles.kpiCard}>
                    <span className={styles.kpiLabel}>Origem Upload</span>
                    <strong className={styles.kpiValue}>{totals.uploaded}</strong>
                </article>
                <article className={styles.kpiCard}>
                    <span className={styles.kpiLabel}>Origem SAP Doc</span>
                    <strong className={styles.kpiValue}>{totals.sap}</strong>
                </article>
            </section>

            <section className={styles.card}>
                <div className={styles.headRow}>
                    <div>
                        <h3 className={styles.title}>Gerenciamento de Documentos e Tabelas</h3>
                        <p className={styles.hint}>Audite e limpe documentos indexados por tabela e por origem.</p>
                    </div>

                    <div className={styles.tools}>
                        <div className={styles.filterGroup}>
                            <button
                                className={`${styles.filterBtn} ${filter === 'all' ? styles.filterActive : ''}`}
                                onClick={() => setFilter('all')}
                                type="button"
                            >
                                Todas
                            </button>
                            <button
                                className={`${styles.filterBtn} ${filter === 'uploaded' ? styles.filterActive : ''}`}
                                onClick={() => setFilter('uploaded')}
                                type="button"
                            >
                                Upload
                            </button>
                            <button
                                className={`${styles.filterBtn} ${filter === 'sap-doc' ? styles.filterActive : ''}`}
                                onClick={() => setFilter('sap-doc')}
                                type="button"
                            >
                                SAP Doc
                            </button>
                        </div>

                        <button className={styles.ghostBtn} onClick={loadRows} disabled={loading || isLocked}>
                            Atualizar
                        </button>
                    </div>
                </div>

                {message && (
                    <div className={`${styles.alert} ${status === 'success' ? styles.success : styles.error}`}>
                        {message}
                    </div>
                )}

                {loading ? (
                    <p className={styles.hint}>Carregando dados de gestão...</p>
                ) : filteredRows.length === 0 ? (
                    <p className={styles.hint}>Nenhuma tabela encontrada para o filtro selecionado.</p>
                ) : (
                    <div className={styles.tableWrap}>
                        <table className={styles.table}>
                            <thead>
                                <tr>
                                    <th>Tabela</th>
                                    <th>Docs</th>
                                    <th>Upload</th>
                                    <th>SAP Doc</th>
                                    <th>IA</th>
                                    <th>Datasets</th>
                                    <th>Último Upload</th>
                                    <th>Ações</th>
                                </tr>
                            </thead>
                            <tbody>
                                {filteredRows.map((row) => {
                                    const keyAll = `${row.table_name}:all`
                                    const keyUploaded = `${row.table_name}:uploaded`
                                    const keySap = `${row.table_name}:sap-doc`
                                    return (
                                        <tr key={row.table_name}>
                                            <td className={styles.tableName}>{row.table_name}</td>
                                            <td>{row.total_documents}</td>
                                            <td>{row.uploaded_documents}</td>
                                            <td>{row.sap_documents}</td>
                                            <td>{row.ai_enriched}</td>
                                            <td>{row.datasets.length || '—'}</td>
                                            <td>{formatTimestamp(row.last_upload_timestamp)}</td>
                                            <td>
                                                <div className={styles.actions}>
                                                    <button
                                                        className={styles.actionBtn}
                                                        onClick={() => handleDelete(row.table_name, 'uploaded')}
                                                        disabled={isLocked || row.uploaded_documents === 0}
                                                        title="Remover somente documentos de upload"
                                                    >
                                                        {busyKey === keyUploaded ? '...' : 'Limpar Upload'}
                                                    </button>
                                                    <button
                                                        className={styles.actionBtn}
                                                        onClick={() => handleDelete(row.table_name, 'sap-doc')}
                                                        disabled={isLocked || row.sap_documents === 0}
                                                        title="Remover somente documentos SAP Doc"
                                                    >
                                                        {busyKey === keySap ? '...' : 'Limpar SAP'}
                                                    </button>
                                                    <button
                                                        className={`${styles.actionBtn} ${styles.danger}`}
                                                        onClick={() => handleDelete(row.table_name, 'all')}
                                                        disabled={isLocked || row.total_documents === 0}
                                                        title="Remover todos os documentos da tabela"
                                                    >
                                                        {busyKey === keyAll ? '...' : 'Remover Tudo'}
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
