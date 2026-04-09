# 2. Backend & Inteligência Artificial (Embeddings)

O Backend do SAP Semantic Search foi construído na união de velocidade (FastAPI) e abstração para Processamento de Linguagem Natural localmente.

## Escolha do Modelo: `sentence-transformers/all-MiniLM-L6-v2`

Quando a pesquisa requer entender o **"significado"** das palavras — e não a concordância exata do texto (lexical string matching) — utilizamos **Embeddings**. 

*   O texto *"notificações e manutenções do cliente"* mapeia espacialmente próximo ao conceito do *"short text qmtxt"* nas propriedades da língua inglesa.
*   **O Modelo**: O `all-MiniLM-L6-v2` é excelente. Ele mapeia palavras/frases numérico-espaciais de `384 dimensões`. Em vez de usar APIs pagas (como os da OpenAI), este modelo "roda de casa". Ele viaja embutido na imagem Docker do app e realiza milhares de predições direto no processador da CPU em questão de ms.

## Padrão Singleton - `embedder.py`

Ao usar Inteligência Artificial dentro de APIs, não podemos levantar os "pesos e redes do modelo" para cada conexão HTTP que entra; a API travaria. 

No `app/embedder.py`, utilizamos o padrão **Singleton** (com `global _model`) via Lazy-Loading. E na inicialização (Lifespan Hook do FastAPI em `app/main.py`), chamamos a rotina para ele aquecer a engine `embedder.warmup()` em memória, deixando o caminho livre para que a busca da aplicação seja zero-atrito (latência baixíssima).

## ChromaDB e VectorSearch

Bancos SQL limitam buscas por aproximação (`LIKE %text%`).

Optamos pelo uso de um Banco Retentor Baseado em Múltiplas Dimensões: **ChromaDB**.
1. Ele opera em container apartado, garantindo persistência no volume host `data/chroma/`.
2. A aplicação FastAPI comunica-se com ele no estilo Cliente-Servidor (porta `8001`).
3. O cálculo utilizado internamente por ele para medir se a query bate com um field é a *Cosine Distance* (Distância de Cosseno). Na API (`search.py`), a gente normaliza esse valor transformando-o num score entre `0` e `1` (`1.0 - Cosine Distance`).
