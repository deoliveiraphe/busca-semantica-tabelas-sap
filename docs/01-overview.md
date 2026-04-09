# 1. Visão Geral (Overview)

O **SAP Table Semantic Search** é uma solução construída para resolver um problema muito comum no ecossistema SAP: encontrar as tabelas e os campos corretos usando apenas linguagem natural ("tabela que guarda o texto curto do cliente", "tabela de notificações de qualidade").

Em vez de decorar nomes esotéricos como `MARA`, `VBAK` ou `QMEL`, esta ferramenta permite buscas por similaridade semântica.

## Arquitetura de Alto Nível

A aplicação é dividida em três pilares principais:

1.  **Ingestão & Scraping (Python):** Busca informações das tabelas online e monta "documentos".
2.  **Motor de Inteligência Artificial & Vetores (FastAPI + ChromaDB):** Transforma os documentos em Embeddings e indexa em um Vector DataBase. Realiza as buscas de similaridade via distância cosseno.
3.  **Interface de Usuário (React + Vite):** Interface web moderna para visualização das tabelas e do retorno das buscas feitas na API.

```mermaid
graph TD
    UI[Frontend: React/Vite] -->|Busca HTTP| API[Backend: FastAPI]
    
    subgraph Container: API Embeddings
        API -->|1. Transforma Query em Vetor| Embedder[Model: all-MiniLM-L6-v2]
    end
    
    subgraph Container: Vector DB
        API -->|2. Busca por Similaridade| DB[(ChromaDB)]
    end

    subgraph Processo de Ingestão
        Scraper[Ingest: leanx.eu Scraper] -->|Raspa HTML| Embedder
        Embedder -->|Gera Vetor| DB
    end
```

## Por que foi construído desta forma? (Para Portfólio)

Este projeto demonstra:
*   **Domínio full-stack:** Mostra habilidades claras tanto de ponta no front-end em React (UI limpa, UX rápida) quanto de back-end com Python e containerização.
*   **Aplicação de IA Real e Útil:** Ao invés de um "chatbot genérico", este projeto aplica **NLP (Natural Language Processing)** moderno com uso de modelos HuggingFace e um Banco de Dados Vetorial nativo (ChromaDB) para um caso de uso voltado a produtividade empresarial.
*   **Decisão de Componentes Leves:** Modelos com milhões de parâmetros em processador central (CPU). Utilizando o mini-modelo `all-MiniLM-L6-v2`, os embeddings (de 384 dimensões) rodam direto na arquitetura docker, sem depender de hardware caro de GPU.
