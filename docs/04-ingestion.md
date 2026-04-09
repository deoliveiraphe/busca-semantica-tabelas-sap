# 4. Web scraping e Transformação de Dados

A ingestão de dados em IAs para empresas não é trivial. Sem dados não viaja "Semântica". 
Decidimos que os dados das tabelas seriam ingeridos dinamicamente de websites enciclopédicos no mundo SAP (LeanX). Portanto, o fluxo depende inicialmente de *scraping*.

## A Engenharia por trás do Scraper (`scraper.py`)

A coleta é realizada de forma orgânica e cuidadosa (presença de session timeouts customizados e HTTP Session Reuse), fingindo os comportamentos mecânicos de um visualizador web. 

O grande problema de processar sites alheios é que o layout (HTML DOM) muda. Uma coluna de "Datatype" pode virar "Type M" num passe de mágica da equipe de desenvolvimento do Host.

**Feature Destacada de Arquitetura**: 
Foi programado no núcleo do `scraper.py` um validador orgânico para as Headers da lista (`_detect_columns`). O script literalmente "lê" a posição de cada tabela para ver em que dimensão do JSON o campo se encaixa baseando-se por *"Semantic Arrays"* associados em Python (`Aliases` tipo `{'tamanho', 'len', 'length'}`). 
Isso concede uma alta escalabilidade e segurança na coleta — e é uma excelente demonstração de design de produto para portfólio.

## Conversão para "O Documento do ChromaDB"

Um vetor (Embedding) precisa engolir palavras de forma contígua. Logo, uma linha inteira extraída:
`Table: MARA | Field: MATNR | Desc: Num Mod | Tipo: Char 18` 
Precisa virar algo que a mente e cálculo da máquina extraia relevância semântica em caso de queries como *"Como buscar a tablea relatorio do material char?"*.

Essa engenharia é feita pela colisão textual no Array de ingestão de dados (`document`). Todas essas colunas unidas compõem *O Vector Result* — cujo resultado depois é lincado de volta, por Metadata ao Frontend.
