# 5. RAG (Retrieval-Augmented Generation) & Chatbot Local

Na fase V2 do nosso projeto (evolução MVP), adotamos o poderoso conceito de **RAG** direto em um modelo rodando 100% num modelo de linguagem "mini" dentro da CPU (Custo R$ 0,00). Sem depender da nuvem e nem pagar Tokens à OpenAI.

## Como o RAG funciona aqui?

A sigla *RAG* parece intimidadora ou mágica ("*Geração Aumentada por Recuperação*"), mas na verdade o processo é um truque genial que une duas arquiteturas para driblar a "alucinação" e resolver perguntas muito difíceis.

Quando você quer brincar e pergunta ao Chatbot:
> *"Quais tabelas do SAP eu devo usar para criar um relatório sobre ordem de venda?"*

**O Que Acontece Passo a Passo:**
1. **R (Retrieval - Resgate Vectorial):** 
   Nós pegamos a sua frase e jogamos no motor invisível de Pesquisa Semântica (Embedder + ChromaDB) que já construímos. O sistema busca e puxa da manga o "Gabarito" (As 5 principais tabelas que ele julgou parecidas com aquilo. Exemplo: VBKD, VBAK). Mas apresentar isso direto para um ser humano é feio!

2. **A (Augmented - Expansão do Contexto):** 
   Nós criamos um **Prompt Invisível** gigante no Backend montado combinando a sua pergunta com o "Gabarito" recém raspado.
   *Esquema do Prompt enviado à IA Interna:*
   `"O usuário quer saber sobre ordens de vendas. Responda essa solicitação baseando-se no seguinte contexto: [Tabela: VBAK, Descrição: Sales Document], [Tabela VBKD: Descrição: Sales Document: Business Data]"`

3. **G (Generation - O LLM Responde):**
   Um pequeno LLM de processamento Textual recebe este mega-pacote. Por estar embasado no material explícito no Prompt (Contexto Fechado), ele agora entende absolutamente sobre SAP e estrutura uma resposta articulada, polida e técnica para o usuário: 
   *"Para estruturar o relatório de venda, utilize a tabela VBAK e conecte-a à VBKD..."*

## Por que a escolha de um "Mini-LLM" Local?
Rodar IA pesada local requer GPUs potentes e de alto custo (RTX, Nvidia Arrays, CUDA Cores, VRAM altíssima). Um projeto para desenvolvedores ou infraestruturas enxutas não sobreviveria usando LLMs de 70 Bilhões de parâmetros.
Mas para a Geração do passo 3 acima ser viável em CPU, usamos o *Transformers* em junção a Modelos Otimizados ou de ponta de baixa litografia (como os destilados ou com **-1B / -135M parâmetros**). 
Mesmo pequenos, eles sabem conjugar gramática decentemente se você lhes der a resposta mastigada no prompt como o RAG faz! É aí que está o verdadeiro segredo de engenharia de IA da V2.
