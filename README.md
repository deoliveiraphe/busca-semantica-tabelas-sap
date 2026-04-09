# SAP Table Semantic Search

Interface de busca semântica para tabelas e campos SAP com foco em linguagem de negócio.

Stack principal:
- IA semântica com sentence-transformers
- Enriquecimento de descrições com IA (heurística + opcional LLM local)
- Banco vetorial ChromaDB
- API FastAPI
- Frontend React/Vite

---

## Por que usamos IA neste projeto?

No SAP, os nomes técnicos de campos nem sempre são autoexplicativos para quem busca por linguagem de negócio.

Exemplos comuns:
- Usuário busca por CNPJ
- Campo técnico pode estar como `STCD1`, `STCD2` ou outro código interno
- Muitas tabelas têm descrição incompleta ou vazia para alguns campos

Sem IA, a busca depende demais de nomes exatos e conhecimento técnico prévio.

Com IA, o sistema:
- entende intenção semântica (busca por significado, não só texto exato)
- enriquece descrições vazias para melhorar contexto
- melhora a encontrabilidade de campos relevantes (mesmo quando a descrição original não ajuda)

---

## Como a IA funciona aqui

1. Ingestão de tabelas
- Scraper coleta campos e metadados técnicos
- Se a descrição vier vazia, entra o enriquecimento de IA

2. Enriquecimento de descrição
- Gera descrição mais útil para negócio
- Salva metadados de transparência:
  - `description_source` (origem da descrição)
  - `description_confidence` (confiança da descrição)

3. Indexação vetorial
- O conteúdo enriquecido vira embedding
- Embeddings são armazenados no ChromaDB

4. Busca
- Primeiro tenta busca semântica vetorial
- Se embeddings não estiverem disponíveis, usa fallback lexical inteligente
- Resultado mantém origem/confiança para auditoria no frontend

5. RAG (chat)
- O chat usa os resultados da busca como contexto
- A resposta fica mais útil para decisão funcional

---

## Pré-requisitos

- Docker + Docker Compose v2
- Node.js 20+ (para o frontend)

---

## Subir o backend

```bash
# Na raiz do projeto
docker compose up --build
```

Isso irá:
1. Baixar e construir a imagem com o modelo de embeddings pré-carregado
2. Subir o ChromaDB na porta `8001`
3. Subir a API FastAPI na porta `8000`

> **Primeira build**: ~5 min (download do modelo ~80MB + torch CPU).  
> **Builds seguintes**: usa cache Docker, ~30s.

### Modo de runtime (anti-timeout)

O `docker-compose.yml` está configurado com:

- `EAGER_WARMUP=0`: não bloqueia startup tentando baixar modelos.
- `EMBEDDER_ALLOW_REMOTE_DOWNLOAD=0`: se o modelo não estiver em cache local, falha rápido e usa fallback inteligente no `/search`.
- `EMBEDDER_RETRY_COOLDOWN_SECONDS=120`: evita retries contínuos sob `429`.

Essas configurações existem para manter o sistema disponível em ambiente real, mesmo com limitação externa de download de modelos.

Se você quiser forçar busca semântica remota (com risco de rate limit), altere para:

```yaml
EMBEDDER_ALLOW_REMOTE_DOWNLOAD=1
```

Depois aplique:

```bash
docker compose up -d --build app
```

---

## Ingerir tabelas SAP

```bash
# Exemplo: indexar 5 tabelas
curl -X POST http://localhost:8000/ingest \
  -H "Content-Type: application/json" \
  -d '{"tables": ["QMEL", "MARA", "VBAK", "EKKO", "KNA1"]}'
```

Resposta:
```json
{
  "indexed": 147,
  "failed": [],
  "doc_count": 147,
  "ai_enriched": 92
}
```

`ai_enriched` indica quantos registros receberam descrição enriquecida por IA no processo.

---

## Endpoints da API

| Método | Rota | Descrição |
|--------|------|-----------|
| `GET` | `/health` | Status do serviço e contagem de documentos |
| `GET` | `/search?q=texto&top_k=10` | Busca semântica |
| `GET` | `/tables` | Lista de tabelas indexadas |
| `GET` | `/table/{name}` | Todos os campos de uma tabela |
| `POST` | `/ingest` | Scrape + embed + indexar tabelas |
| `POST` | `/chat` | Resposta assistida por IA (RAG) |

Documentação interativa: http://localhost:8000/docs

---

## Transparência da IA

O sistema não "esconde" o uso de IA.

Quando aplicável, os retornos carregam metadados como:
- `description_source`: origem da descrição (`scraped`, `ai-heuristic`, `ai-llm`, etc.)
- `description_confidence`: confiança estimada da descrição

No frontend, esses sinais aparecem em badges para facilitar confiança e auditoria funcional.

---

## Benefício prático esperado

Para times funcionais e técnicos:
- Menos dependência de saber nomes técnicos SAP de cabeça
- Melhor precisão para buscas por conceito de negócio (ex.: CNPJ)
- Melhor experiência em tabelas com documentação incompleta
- Mais transparência sobre o que veio da fonte original vs o que foi enriquecido por IA

---

## Subir o frontend

```bash
cd frontend
npm install
npm run dev
```

Acesse: http://localhost:5173

---

## Estrutura de pastas

```
├── app/
│   ├── main.py        ← FastAPI endpoints
│   ├── embedder.py    ← sentence-transformers wrapper
│   └── search.py      ← ChromaDB client
├── ingest/
│   └── scraper.py     ← Scraper leanx.eu
├── frontend/          ← React + Vite
├── data/chroma/       ← Persistência do ChromaDB (gerada em runtime)
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```
