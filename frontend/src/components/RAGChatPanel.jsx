import { useState, useRef, useEffect } from 'react'
import styles from './RAGChatPanel.module.css'
import { fetchChat } from '../api.js'

export default function RAGChatPanel({ query, context }) {
  const [messages, setMessages] = useState([])
  const [loading, setLoading] = useState(false)
  const messagesEndRef = useRef(null)

  // Start RAG query when context changes
  useEffect(() => {
    if (query && context && context.length > 0) {
      handleRAGSequence(query, context)
    }
  }, [query, context]) // re-run only if query/context changes

  // Auto-scroll Down
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  async function handleRAGSequence(userQuery, ragContext) {
    // 1. Add user query to chat visual
    const newMsgs = [{ role: 'user', content: userQuery }]
    setMessages(newMsgs)
    setLoading(true)

    try {
      // 2. Fetch answer from backend LLM
      const res = await fetchChat(userQuery, ragContext.slice(0, 5)) // pass top 5 context
      
      // 3. Add AI answer
      setMessages(prev => [...prev, { role: 'ai', content: res.answer }])
    } catch (err) {
      console.error(err)
      setMessages(prev => [...prev, { 
        role: 'ai', 
        content: 'Houve um erro de comunicação com o LLM local. Tem certeza de que o servidor Python está rodando com o SmolLM instalado?' 
      }])
    } finally {
      setLoading(false)
    }
  }

  // Se nao há contexto, exibe placeholder inicial
  if (!context || context.length === 0) {
    return (
      <div className={styles.emptyContainer}>
        <div className={styles.emptyIcon}>🤖</div>
        <h3 className={styles.emptyTitle}>SAP RAG Consultor</h3>
        <p className={styles.emptyDesc}>Busque algo genérico (ex: "vendas") no painel esquerdo. Eu lerei as tabelas pra você e explicarei o contexto funcional de forma inteligente usando a rede neural local.</p>
      </div>
    )
  }

  return (
    <div className={styles.container}>
      <header className={styles.header}>
        <div className={styles.botIcon}>🤖</div>
        <div>
          <h2 className={styles.title}>Consultor IA (RAG)</h2>
          <p className={styles.subtitle}>Modelo: SmolLM-135M (Local CPU)</p>
        </div>
      </header>

      <div className={styles.chatArea}>
        {messages.map((msg, idx) => (
          <div key={idx} className={`${styles.bubbleWrapper} ${msg.role === 'user' ? styles.wrapperUser : styles.wrapperAi}`}>
            {msg.role === 'ai' && <div className={styles.avatar}>🤖</div>}
            <div className={`${styles.bubble} ${msg.role === 'user' ? styles.user : styles.ai}`}>
              {msg.content}
            </div>
            {msg.role === 'user' && <div className={styles.avatarUser}>🧑‍💻</div>}
          </div>
        ))}
        
        {loading && (
          <div className={`${styles.bubbleWrapper} ${styles.wrapperAi}`}>
            <div className={styles.avatar}>🤖</div>
            <div className={`${styles.bubble} ${styles.ai}`}>
              <div className={styles.typingIndicator}>
                <span></span><span></span><span></span>
              </div>
            </div>
          </div>
        )}
        <div ref={messagesEndRef} />
      </div>
    </div>
  )
}
