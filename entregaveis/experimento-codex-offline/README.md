# Experimento Codex offline na Taverna Kestelwitz

## O que mudou

O simulador e a missão de pernoite já existiam. Agora o corpus contém falas
redigidas nesta sessão do Codex, com lotes separados para viajante e Marta, e o
jogo tem um modo que limita o Qwen à classificação de intenções. O modo
lexical e a geração ao vivo continuam disponíveis como condições de comparação.
O Qwen não foi usado para redigir o corpus Codex.

```mermaid
flowchart LR
    P["Ações possíveis e biografia"] --> A["Codex: alternativas do viajante"]
    A --> B["LangGraph: transição com ação simbólica"]
    B --> C["Regra da missão e estado resultante"]
    C --> D["Codex: reação de Marta com histórico"]
    D --> E["Validação e publicação da aresta"]
    E --> F["Texto real do jogador"]
    F --> G["Lexical ou Qwen: intenção permitida ou abstenção"]
    G --> H["Resposta compilada e filho da mesma aresta"]
```

## Metodologia

- **Behavioral Model.** O LangGraph recebe a ação simbólica e aplica a implementação
  do modelo de Bicalho, Feijó e Baffa para calcular emoção, estado mental e
  confiança. O texto gerado nunca fornece uma atualização numérica para o simulador.
  [Artigo SBGames 2020](https://www.sbgames.org/proceedings2020/ComputacaoFull/210071.pdf)
- **Scenario and Behavioral Sampling.** Marta, a biografia e as regras de
  pernoite são os mesmos do piloto Qwen. Os grupos pareados mantêm o estado
  inicial neutro, confiança inicial de 50% ou 80%, todas as dimensões culturais
  e OCEAN, as três ações e a profundidade 2. A expansão cobre seis intenções e
  até três ações por trajetória, com poda explícita. O orçamento de profundidade
  continua sendo uma regra do protótipo, o que pode encerrar o diálogo.
- **Recursive Dialogue Expansion.** Primeiro, o Codex redigiu as alternativas do
  viajante em `falas-jogador-brutas.json`. Em seguida, `prepare` selecionou uma
  redação que passou pelo teste lexical e reexecutou a ação ao obter o lote da
  NPC. A resposta foi escrita nesta sessão usando o lote da respectiva
  profundidade, depois validada e registrada no histórico do filho. O próximo
  lote usa esse histórico. A fala do viajante recebe apenas a intenção e o
  contexto da situação. Os autores e o Codex já conheciam a regra geral da
  missão e o piloto histórico. A separação impede acesso a um lote futuro,
  mas a sessão não foi cegada em relação à política da missão.
- **Counterfactual Diversity.** Os três controles usam a mesma fala, o mesmo
  estado inicial e o mesmo horizonte. Altera-se isoladamente a polidez de
  0,80 para 0,05 ou o neuroticismo de 0,40 para 0,95. Os outros campos ficam
  fixos. O D1 encerra a negociação por orçamento, portanto a comparação
  principal é sobre emoção e confiança, não sobre frequência de recusa.
- **Dataset Representation and Validation.** A árvore guarda os pares e as
  arestas, e o JSONL guarda os estados completos, histórico anterior,
  candidatos, origem, formas brutas, validação, motivo e tentativas. O
  auditor reexecuta cada transição, verifica invariantes e compara as 21
  arestas pareadas com o piloto publicado. A verificação lexical anterior e o
  filtro da fala da NPC foram reaplicados aos pares. A revisão semântica do
  Codex é uma autorrevisão, sem avaliação humana independente.

O controle estrutural usa a árvore determinística como plano de ações e
consequências. Ao preparar um lote, a simulação recebe a fala selecionada e a
ação fixa. A topologia vem das regras do jogo, enquanto o conteúdo textual dos
nós aceitos vem do diálogo escrito pelo Codex. Cada aresta serve uma fala e
seu próprio descendente. As outras alternativas são exemplos da intenção,
não respostas de NPC intercambiáveis. A mesma opção pode existir em mais de
um nó; agrupe árvores ou trajetórias ao dividir dados para treino e teste.

### Classificação e execução

As 216 sondas são sintéticas e de autoria do Codex, com 30 ou mais por intenção,
32 abstenções esperadas e seis casos com contexto/opções reduzidas. Cada
classificador recebeu o mesmo conjunto e o mesmo espaço de rótulos por item.
Os dois Qwen usaram o mesmo banco de dois exemplos por rótulo. O lexical
usou o banco e as regras da implementação anterior, como baseline.
Nenhuma sonda é uma cópia exata das frases do banco. Alguns casos têm pouco
ou nenhum vocabulário compartilhado. Negação, mistura de intenções e ações
indisponíveis estão representadas no grupo de abstenção.

O teste do Qwen usou saída restrita por esquema JSON, temperatura zero e
até quatro solicitações pendentes por modelo. Os servidores dividiram a CPU
durante o benchmark dos roteadores. Assim, a latência mede essa configuração
sob concorrência. No jogo, o Qwen recebeu os candidatos efetivamente
disponíveis no nó e exemplos do corpus. Erro ou rótulo nulo produz
esclarecimento escrito, preserva o nó e fica registrado. Nenhum fallback
lexical é contado como acerto do Qwen. Botões selecionam a aresta diretamente.

A medição do jogo usa três conjuntos de entradas escritos previamente e
repete-os nos três modos a partir da mesma árvore. As transições podem
divergir quando a classificação erra. O modo live atual usa o lexical
para identificar a ação e o modelo para escrever a fala, com fallback.
O teste principal usa o mesmo Qwen 1,5B nos braços de texto ao vivo e
classificação. Os resultados de 0,5B ficam em arquivo separado. Tempos
externos usam HTTP local; telemetria separa classificação e geração no
servidor. Tokens são os informados pelo llama.cpp e não equivalem a custo
monetário ou consumo de energia. O custo e os tokens da sessão Codex
estão indisponíveis. Reproduzir uma fala offline não cobra tokens de geração.

## Arquivos e reprodução

- `arvore-{pareado-50,pareado-80,expansao,controle,cultura,ocean}.json` e `corpus.jsonl`.
- `falas-jogador-brutas.json`, `lote-npc-*.json`, `falas-npc-brutas-*.json` e `validacao-*.json`.
- `roteador-{lexical,qwen05,qwen15}.json` contém o conjunto, a matriz, as métricas e as saídas por sonda.
- `desempenho.json`, `desempenho-qwen05.json` e `resumo-desempenho.json` registram a execução.
- `graficos/` contém PNG, SVG, CSV e JSON com os dados usados. O índice e os exemplos estão no [resumo da apresentação](RESUMO-PARA-APRESENTACAO.md).
- `avaliacao-cega.json` é o material embaralhado. Envie-o sem a chave e
  solicite notas de coerência narrativa, naturalidade e adequação à reação em
  escala de 1 a 5. A chave separada é para análise futura. Ainda não houve
  avaliação humana nem coleta com jogadores.

Reexecute a compilação com os textos brutos registrados. O script lê arquivos
da sessão; ele não emula uma API do Codex.

```bash
for depth in 1 2 3; do
  uv run python scripts/codex_offline.py prepare "$depth"
  uv run python scripts/codex_offline.py accept "$depth"
done
uv run python scripts/codex_offline.py export
uv run python scripts/codex_router_benchmark.py --label lexical
uv run python scripts/codex_router_benchmark.py --label qwen05 --model qwen-0.5b --url http://127.0.0.1:8115
uv run python scripts/codex_router_benchmark.py --label qwen15 --model qwen-1.5b --url http://127.0.0.1:8116
```

Para executar as condições, inicie os servidores llama.cpp com as
quantizações Q5_K_M (0,5B) e Q4_K_M (1,5B) nas portas indicadas. Use a árvore
expansão com o alias do modelo configurado. O arquivo GGUF fica fora do Git.

```bash
NPC_TAVERN_PORT=8121 \
NPC_TAVERN_TREE=entregaveis/experimento-codex-offline/arvore-expansao.json \
NPC_TAVERN_QWEN_MODEL=qwen-1.5b NPC_TAVERN_QWEN_URL=http://127.0.0.1:8116 \
NPC_TAVERN_LIVE_MODEL=qwen-1.5b NPC_TAVERN_LIVE_URL=http://127.0.0.1:8116 \
bash scripts/run_kestelwitz.sh
```

Abra `http://localhost:8121/taverna/` e selecione o modo. O navegador da árvore
fica em `/taverna/arvore.html`. Em outro terminal, execute:

```bash
uv run python scripts/codex_runtime_benchmark.py --url http://127.0.0.1:8121
uv run --with matplotlib python scripts/codex_figures.py
uv run pytest
```

## Limites do estudo

O desempenho em sondas sintéticas é descritivo. Os métodos de escrita dos
pares diferiram (prompt conjunto histórico versus interação Codex em duas
fases e mais alternativas), de modo que o contraste isola o cenário e a
transição, mas não o efeito puro do tamanho ou da identidade do modelo.
Os filtros verificam estrutura e indícios linguísticos. Naturalidade,
capacidade de generalizar a jogadoras e jogadores e melhores estratégias de
abstenção ficam para uma avaliação independente. Também falta separar
o efeito do roteamento de uma preferência humana pelo texto apresentado.

## Vídeos e procedência dos arquivos

Os clipes usam a mesma primeira fala, “Posso dormir no salão perto do
fogo?”, e registram a origem da resposta e as chamadas no painel. Eles
demonstram a interface. A medição quantitativa de desempenho veio de uma
execução separada sem a gravação do Chromium. `turnos.csv` dá uma visão
tabular dos turnos medidos com fonte, tempos e tokens. Os scripts usados
são [compilador](../../scripts/codex_offline.py),
[benchmark do roteador](../../scripts/codex_router_benchmark.py),
[benchmark do jogo](../../scripts/codex_runtime_benchmark.py),
[gráficos](../../scripts/codex_figures.py) e
[captura](../../scripts/record_codex_modes.cjs).

A preparação e a execução dos lotes foram realizadas pelo Codex na sessão.
Os arquivos intermediários `pendente-*.json` e `estado-*.json` preservam,
respectivamente, a árvore antes e depois de aplicar o lote textual de cada
nível. Os três arquivos de validação mantêm os registros de cada nível. O
JSONL compilado contém os mesmos turnos auditados em formato linear.
