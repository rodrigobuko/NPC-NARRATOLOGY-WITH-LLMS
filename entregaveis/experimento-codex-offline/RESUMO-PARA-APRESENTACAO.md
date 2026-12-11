# Resumo para apresentação · Taverna Kestelwitz

**Felipe Procaci Kestelman e Rodrigo Malhaes Bukowitz**

A questão é se diálogos variados podem respeitar um estado comportamental
calculado e ser usados em jogo sem geração textual por turno. O jogador
tenta convencer Marta a deixá-lo passar a noite no salão. A ação simbólica
alimenta o simulador. A LLM escreve as duas vozes offline, depois que
as restrições de cada etapa foram definidas. Durante o jogo, o Qwen só escolhe
uma intenção disponível e a árvore fornece a resposta correspondente.

## Resultados

| Condição de geração | Arestas | Pares novos aceitos | Falas de Marta aproveitadas | Tokens iniciais |
| --- | ---: | ---: | ---: | ---: |
| Qwen 1,5B histórico | 21 | 0 | 4 | 13.578 |
| Codex pareado | 21 | 20 | 20 | Indisponível |
| Codex exploratório | 19 | 19 | 19 | Indisponível |
| Codex, controles de traço | 6 | 6 | 6 | Indisponível |

As **46 transições do corpus Codex** foram reexecutadas e preservaram estado,
perfil e histórico. As 21 pareadas coincidiram com o piloto histórico em
ações, estados e desfechos. No caso rejeitado, “Nem por isso vou deixar
você dormir na minha casa hoje” expressava uma recusa que o filtro
conservador não reconheceu. A fala bruta e o motivo continuam no log, e
o texto servido foi marcado como escrito. O contraste pareado fixa o
simulador e o cenário, mas compara métodos de geração diferentes.
As métricas representam aceitação sob as verificações do estudo.

| Intenção | Redações do Codex distintas | Passaram no filtro lexical a partir do nó |
| --- | ---: | ---: |
| Pedido | 10 | 8 |
| Ajuda | 7 | 6 |
| Presente | 5 | 5 |
| Desculpa | 6 | 6 |
| Pressão | 6 | 5 |
| Ameaça | 5 | 4 |

São contagens únicas por intenção, deduplicadas entre trajetórias. O
filtro lexical é uma medida separada da autoria semântica. No par
principal, pelo menos uma formulação nova compatível com o filtro é
exigida por aresta. As alternativas menos literais permanecem no corpus
como propostas anotadas.

### Dois exemplos completos

**Mesma fala, dois pontos de partida**. Em ambos, o viajante diz: “Por favor,
posso dormir junto à lareira até amanhecer?”

- A 50% iniciais, Marta passa a 64%, estado mental Joy, e a negociação
  continua. “A lareira tem espaço, mas ainda mal sei quem você é. De onde
  veio, e por que estava na estrada com esse tempo?”
- A 80% iniciais, Marta passa a 94%, estado mental Joy, e acolhe. “Pode
  passar a noite. Estendo uma esteira junto ao fogo assim que os outros
  se recolherem.”

**Pedir e cooperar**. Na expansão, o pedido sobe a confiança de 50% a 64%.
Marta pede mais informação. O viajante diz “Posso ajudar a secar a lenha
perto do fogo, se a senhora quiser.” O LangGraph retorna 78% e a regra da
missão concede hospedagem. “Se vier mesmo ajudar, comece pelos pedaços
secos. Depois pode dormir na esteira ao lado da lareira.”

Nos controles, reduzir só a polidez muda o pedido de Joy/64% para
Disgust/36%. Aumentar só o neuroticismo muda o presente de Trust/64%
para Sadness/36%. Os efeitos são propriedades da configuração e
da ação testada no simulador.

### Classificação e jogo

| Roteador | Acertos (216 sondas sintéticas) | Macro F1 das 6 intenções | Abstenção | p95 de classificação |
| --- | ---: | ---: | ---: | ---: |
| Lexical existente | 57/216, 26,4% | 0,250 | 68,1% | 0,12 ms |
| Qwen 0,5B | 45/216, 20,8% | 0,179 | 23,1% | 5,01 s |
| Qwen 1,5B | 116/216, 53,7% | 0,509 | 13,9% | 5,98 s |

O 1,5B foi o melhor no conjunto sintético e a escolha para o teste
principal do jogo. Os dois Qwen tiveram zero erros de formato sob o
esquema restrito. A matriz completa inclui abstenção como classe. No
jogo, o 1,5B leu “Desculpe a ameaça” como ameaça, mostrando que a seleção
do ramo ainda pode mudar o destino da conversa apesar de a árvore estar
correta. Houve uma entrada não executada, pois esse percurso acabou
antes do terceiro turno.

| Modo no jogo | Turnos executados | Mediana HTTP | Chamadas de classificação / geração | Tokens de entrada / saída |
| --- | ---: | ---: | ---: | ---: |
| Ao vivo, Qwen 1,5B | 7 | 6.323 ms | 0 / 11 | 4.736 / 318 |
| Árvore + lexical | 7 | 2,32 ms | 0 / 0 | 0 / 0 |
| Árvore + Qwen 1,5B | 6 | 2.955 ms | 6 / 0 | 2.073 / 52 |

A geração ao vivo serviu 3 respostas do modelo e 4 substituições pela
árvore. Os modos árvore serviram somente o corpus nessas trajetórias
e fizeram **zero chamadas de geração**. As medianas são medidas em
CPU local e com uma amostra pequena. O jogo oferece os registros de
tempo, o estado anterior e posterior e a origem percebida no painel.

## Onde está cada evidência

Caminhos a partir da raiz do repositório:

- `entregaveis/experimento-codex-offline/README.md` — metodologia, diagrama e comandos.
- `entregaveis/experimento-codex-offline/arvore-pareado-50.json` e `arvore-pareado-80.json` no mesmo diretório — exemplo com confiança de 50% e 80%.
- `entregaveis/experimento-codex-offline/arvore-expansao.json` — árvore jogável do experimento.
- `entregaveis/experimento-codex-offline/corpus.jsonl` — corpus por transição, com história, antes/depois, origem e auditoria.
- `entregaveis/experimento-codex-offline/falas-npc-brutas-{1,2,3}.json` e `validacao-{1,2,3}.json` — pares propostos, fala servida e rejeições.
- `entregaveis/experimento-codex-offline/roteador-{lexical,qwen05,qwen15}.json` — resultados por sonda.
- `entregaveis/experimento-codex-offline/desempenho.json` — turnos e estados dos três modos.
- `entregaveis/experimento-codex-offline/avaliacao-cega.json` — transcrições embaralhadas para avaliação futura.
- `entregaveis/experimento-codex-offline/graficos/` — figuras numeradas de 01 a 14 em PNG e SVG, com CSV e JSON homônimos. O número 10 tem uma matriz por roteador.
- `entregaveis/experimento-codex-offline/videos/tree.mp4`, `videos/qwen.mp4` e `videos/live.mp4` — os três modos gravados no Chromium. Cada clipe começa da raiz e usa a mesma fala.

## Roteiro de dez minutos

1. **1 min** — Pergunta de pesquisa e objetivo da missão.
2. **2 min** — Ações simbólicas, estado de Marta e o LangGraph.
3. **2 min** — Geração em duas etapas, árvore e vídeo.
4. **3 min** — Figuras 01, 07, 09, 10 e 11 para comparar cobertura, perfil, classificação e latência.
5. **2 min** — Limites. Os dados são sintéticos, a verificação semântica é uma
   autorrevisão, a comparação histórica tem protocolos distintos e ainda
   falta medir naturalidade, agência e diversão com pessoas.

### Prompt para preparar os slides

> Leia este resumo, o README do experimento e o manuscrito fornecido pelos
> autores. Gere uma apresentação acadêmica de dez minutos em português,
> com notas cronometradas. Use os gráficos dos arquivos de evidência e
> compare as mesmas ações nas duas condições de confiança. Mostre a
> gravação do jogo e a diferença entre classificar uma intenção e gerar
> uma resposta. Cite o numerador e o denominador, isole o piloto histórico
> do experimento novo e marque os tokens do Codex como indisponíveis.
> Preserve a autoria e reserve um slide para as limitações e a avaliação
> cega futura.
