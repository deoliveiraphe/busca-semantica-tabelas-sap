import styles from './ResultCard.module.css'

export default function ResultCard({ item, index, isActive, onClick }) {
  function handleKeyDown(e) {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault()
      onClick()
    }
  }

  const scoreColor = item.score >= 0.8
    ? 'high'
    : item.score >= 0.6
      ? 'mid'
      : 'low'

  const sourceLabel = item.data_source === 'uploaded'
    ? 'Uploaded'
    : item.data_source === 'mixed'
      ? 'Misto'
      : 'SAP-Doc'
  const sourceKey = item.data_source === 'uploaded'
    ? 'uploaded'
    : item.data_source === 'mixed'
      ? 'mixed'
      : 'sapdoc'

  return (
    <div
      className={[styles.card, isActive ? styles.active : ''].join(' ')}
      onClick={onClick}
      onKeyDown={handleKeyDown}
      tabIndex={0}
      role="button"
      aria-pressed={isActive}
      aria-label={`Tabela ${item.table}, campo ${item.field}: ${item.description}`}
      style={{ animationDelay: `${index * 40}ms` }}
    >
      <div className={styles.cardTop}>
        <span className={styles.tableName}>{item.table}</span>
        <div className={styles.topRight}>
          <span
            className={[styles.sourceBadge, styles[`source${sourceKey}`]].join(' ')}
            title={`Origem: ${sourceLabel}`}
          >
            {sourceLabel}
          </span>
          {item.description_source?.startsWith('ai-') && (
            <span
              className={styles.aiBadge}
              title={`Descrição gerada por IA (confiança ${(Number(item.description_confidence || 0) * 100).toFixed(0)}%)`}
            >
              IA {(Number(item.description_confidence || 0) * 100).toFixed(0)}%
            </span>
          )}
          <span
            className={[styles.score, styles[scoreColor]].join(' ')}
            title="Score de similaridade semântica"
          >
            {(+item.score).toFixed(2)}
          </span>
        </div>
      </div>

      <span className={styles.fieldName}>{item.field}</span>
      <span
        className={[styles.description, !item.description ? styles.descriptionEmpty : ''].join(' ')}
        title={item.description || 'Sem descrição disponível'}
      >
        {item.description || 'Sem descrição disponível'}
      </span>
    </div>
  )
}
