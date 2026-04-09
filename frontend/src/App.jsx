import { useEffect, useState } from 'react'
import Topbar      from './components/Topbar.jsx'
import SearchPanel from './components/SearchPanel.jsx'
import DetailPanel from './components/DetailPanel.jsx'
import AdminIngest from './components/AdminIngest.jsx'
import RAGChatPanel from './components/RAGChatPanel.jsx'
import styles      from './App.module.css'

export default function App() {
  const [status,    setStatus]    = useState('checking') // 'checking' | 'online' | 'offline'
  const [docCount,  setDocCount]  = useState(null)
  const [selected,  setSelected]  = useState(null)       // result item currently open
  const [isAdminOpen, setIsAdminOpen] = useState(false)
  const [ragData,     setRagData]     = useState({ query: '', context: [] })

  /* Health check on mount */
  useEffect(() => {
    async function ping() {
      try {
        const { fetchHealth } = await import('./api.js')
        const data = await fetchHealth()
        setStatus('online')
        if (typeof data.document_count === 'number') {
          setDocCount(data.document_count)
        }
      } catch {
        setStatus('offline')
      }
    }
    ping()
    const interval = setInterval(ping, 10000)
    return () => clearInterval(interval)
  }, [])

  function handleSelect(item) {
    // If same table and same field → toggle close
    if (selected?.table === item.table && selected?.field === item.field) {
      setSelected(null)
    } else {
      setSelected(item)
    }
  }

  function handleSearchComplete(query, context) {
    setRagData({ query, context })
    setSelected(null) // Reset selection when new search is made to show RAG
  }

  function handleCloseDetail() {
    setSelected(null)
  }

  return (
    <div className={styles.app}>
      <Topbar 
        status={status} 
        docCount={docCount} 
        onOpenAdmin={() => setIsAdminOpen(true)}
      />

      <div className={styles.main}>
        <SearchPanel
          onSelect={handleSelect}
          selectedTable={selected?.table ?? null}
          onSearchComplete={handleSearchComplete}
        />
        
        <div className={styles.contentArea}>
          {selected ? (
            <DetailPanel item={selected} onClose={handleCloseDetail} />
          ) : (
            <RAGChatPanel query={ragData.query} context={ragData.context} />
          )}
        </div>
      </div>

      {isAdminOpen && (
        <AdminIngest onClose={() => setIsAdminOpen(false)} />
      )}
    </div>
  )
}
