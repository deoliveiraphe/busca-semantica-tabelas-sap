import styles from './Topbar.module.css'

export default function Topbar({ status, docCount, onOpenAdmin }) {
  const isOnline  = status === 'online'
  const isOffline = status === 'offline'

  return (
    <header className={styles.topbar} role="banner">
      <div className={styles.logo}>
        <div className={styles.logoIcon} aria-hidden="true">🔍</div>
        <span className={styles.logoText}>
          SAP Table <em className={styles.logoAccent}>Semantic Search</em>
        </span>
      </div>

      <div className={styles.spacer} />

      <div className={styles.actions}>
        <button className={styles.adminBtn} onClick={onOpenAdmin} aria-label="Abrir Painel Admin">
          ⚙️ Ingestão / Config
        </button>
      </div>

      <div
        className={styles.healthBadge}
        role="status"
        aria-live="polite"
        aria-label={`Serviço ${status}`}
      >
        <span
          className={[
            styles.dot,
            isOnline  ? styles.dotOnline  : '',
            isOffline ? styles.dotOffline : '',
          ].join(' ')}
          aria-hidden="true"
        />
        <span
          className={[
            styles.statusLabel,
            isOnline  ? styles.labelOnline  : '',
            isOffline ? styles.labelOffline : '',
          ].join(' ')}
        >
          {status === 'checking' ? 'verificando…' : status}
        </span>

        {docCount !== null && (
          <span className={styles.docCount}>
            {docCount.toLocaleString('pt-BR')} documentos indexados
          </span>
        )}
      </div>
    </header>
  )
}
