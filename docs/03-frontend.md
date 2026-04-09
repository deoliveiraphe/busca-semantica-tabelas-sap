# 3. Engenharia de Frontend

O frontend, sob responsabilidade do Node/Vite, atua de ponte comunicadora para extração e demonstração desta IA para os humanos. A tecnologia base é React puro, sem "UI Kits" pesados, garantindo carregamento insano e controle de pixels preciso.

## Componentização Lógica e Responsabilidade

O `App.js` foi criado para concentrar o grande orquestrador de estado do cliente: "Que tabela está selecionada?", "O sistema backend está on?"

Separou-se módulos estritos em arquivos com CSS-Modules específicos para cada bloco de UI. Nenhum style vaza de forma acidental entre os módulos do *ResultCard* ou da *Sidebar* de resultados. 

*   `Topbar.jsx`: Demonstra estado vivo e real da aplicação (ping em `/health`).
*   `SearchPanel.jsx`: O componente lida com as mecânicas complexas da tela de Loading de maneira assíncrona. 
*   `ResultCard.jsx`: É o componente visualmente responsável por traduzir o item recebido do ChromaDB para visão. Aplica-se lógica dentro do Render: baseando-se no `score`, o React calcula gradientes/cores diferentes. Exemplo: um item de altíssima certeza (`> 0.8`) atinge um azul elétrico de acerto, enquanto `> 0.6` cai em degrades secundários alertando compatibilidades prováveis.
*   `DetailPanel.jsx`: Componente mestre engatado na API em caso do Click. Apenas este componente puxa `GET /table/NAME` e lista 100% dos relatórios daquela busca pontual.

## Resiliência a APIs e UX Premium

Para evitar piscadas abruptas quando o usuário interage rapidamente com o "Enter" das pesquisas ou troca clicks, a conexão React/API é intermediada por utilitários e Signals (`AbortSignal`). 
A aplicação aborda também de forma sofisticada os Loadings (usando *CSS Backgrounds gradient shimmers*) e exibições semânticas ricas aos leitores de tela em cada clique ou *KeyDown* da acessibilidade.
