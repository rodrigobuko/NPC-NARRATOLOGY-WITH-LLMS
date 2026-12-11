# AGENTS_AND_NARRATOLOGY — testbed LangGraph + LangChain

Projeto local para testar a extensão do paper **Bicalho–Feijó–Baffa (2020), *A Culture Model for Non-Player Characters' Behaviors in Role-Playing Games*** com **LangChain + LangGraph + LLM**.

O projeto inclui uma bancada de pesquisa e uma missão jogável na **Taverna Kestelwitz**. Na bancada, o núcleo determinístico calcula o comportamento e a LLM pode:

1. classificar respostas variadas do usuário;
2. gerar diálogo/postura de NPC em contexto cultural/emocional;
3. gerar cenários variados para avaliar o framework;
4. servir como judge opcional na avaliação.

## Taverna Kestelwitz

Kestelwitz combina os sobrenomes Kestelman e Bukowitz. A missão coloca o jogador
diante de Marta. Como forasteiro, você precisa convencê-la a deixar você dormir no salão da taverna.

No Linux ou no WSL, rode a partir da raiz do repositório:

```bash
bash scripts/run_kestelwitz.sh
```

Abra [a demo jogável](http://127.0.0.1:8000/taverna/). Mantenha o terminal aberto enquanto joga. Se a porta estiver ocupada, rode `NPC_TAVERN_PORT=8765 bash scripts/run_kestelwitz.sh` e abra a URL mostrada no terminal. A árvore funciona sem conta, modelo ou conexão após a instalação das dependências. O Three.js está incluído no repositório.

O seletor **Modo de diálogo** reinicia a partida e permite repetir as mesmas escolhas:

| Modo | De onde vem a fala de Marta | O que decide a missão |
| --- | --- | --- |
| Árvore pré-compilada | Resposta recuperada de uma aresta do corpus | A transição cultural e a regra da hospedagem compiladas no ramo |
| LLM ao vivo | Inferência por turno com a fala atual, histórico, estado e acontecimento decidido | A mesma transição e a mesma regra da hospedagem, para isolar a escrita da fala |

Aproxime-se de Marta e teste “Trouxe um pão para você.” seguido de “Marta, posso passar a noite na taverna?”. A opção **Classificar com Ollama** controla apenas o roteamento de texto livre. Em **Dados da interação**, é possível ver a origem da resposta, o estado, a latência do modelo, os tokens quando informados e exportar a partida. O modo ao vivo usa o histórico e refaz uma fala repetida ou rejeitada uma vez. Se a nova tentativa falhar, a interface sinaliza a resposta da árvore e registra o motivo. A concessão de hospedagem é decidida pelas regras do jogo. Se você já pediu para ficar, uma oferta de ajuda pode concluir a conversa sem repetir o pedido.

Para iniciar jogo e modelo local juntos com llama.cpp, rode:

```bash
bash scripts/run_kestelwitz.sh --live
```

O comando procura o executável em `.kestelwitz/llama/llama-server` e o GGUF
em `.kestelwitz/model.gguf`. Também aceita caminhos explícitos nas variáveis
`NPC_TAVERN_LLAMA_SERVER` e `NPC_TAVERN_MODEL_FILE`. O jogo abre depois
que o modelo estiver pronto. Mantenha a janela do terminal aberta enquanto
estiver jogando.

Para usar **LLM ao vivo** com Ollama, deixe o Ollama rodando na mesma máquina, instale
um modelo com `ollama pull <modelo>` e inicie o jogo com o nome desse modelo:

```bash
NPC_TAVERN_LIVE_MODEL=<modelo-instalado> bash scripts/run_kestelwitz.sh
```

Substitua o texto entre sinais de menor e maior pelo nome real, sem os sinais.
Para usar um servidor llama.cpp, configure também
`NPC_TAVERN_LIVE_URL=http://127.0.0.1:8089` e use o alias configurado no
servidor. O modo ao vivo faz inferência local. O compilador e o modo árvore
continuam disponíveis caso o modelo esteja desligado.

A Taverna Kestelwitz usa a biografia fixa de Marta para responder sobre família, origem, passado, medo e sentimentos. A confiança modifica o tom, enquanto fatos como os nomes dos pais permanecem estáveis. Veja o [corpus anotado e os experimentos](entregaveis/README.md).

### Compilar corpus e medir o roteamento

```bash
# Árvore atual da hospedagem com até três ações de missão
uv run python -m npc_graph.tavern

# Árvores com três níveis iniciais de confiança, mantendo o mesmo perfil
uv run python -m npc_graph.tavern --depth 4 --trust 0.2 0.5 0.8

# Gera paráfrases e respostas uma vez por aresta, usando o provedor configurado
uv run python -m npc_graph.tavern --depth 2 --llm --out data/tavern_tree_llm.json

# Serve a árvore pré-gerada
NPC_TAVERN_TREE=data/tavern_tree_llm.json uv run uvicorn npc_graph.api:app --host 127.0.0.1 --port 8000

# Mede acurácia, confusões, abstenção e latência média do roteador lexical
uv run python -m npc_graph.tavern --benchmark
```

Use `--culture`, `--ocean` e `--emotion` para variar outros fatores iniciais. A geração é limitada a cinco turnos e o número de chamadas cresce com a ramificação. Falhas de geração registram o tipo do erro na árvore e usam a fala escrita daquela aresta. As falas sintéticas passam por validação de formato. A coerência com a intenção e com os fatos do mundo ainda depende de revisão humana.

Para avaliar um modelo local, configure `NPC_TAVERN_OLLAMA_MODEL` com o nome de um modelo instalado no Ollama e rode o servidor do Ollama no mesmo ambiente do FastAPI, em `127.0.0.1:11434`. Marque **Classificar com Ollama** para enviar apenas o texto livre ao classificador. Tanto o classificador lexical quanto o local devolvem uma intenção disponível no nó ou uma abstenção. O jogo lê a fala e o estado do ramo escolhido no corpus. As opções sugeridas selecionam o ramo diretamente.

Rode o benchmark com a mesma variável `NPC_TAVERN_OLLAMA_MODEL` para comparar os roteadores. O relatório identifica chamadas que acabaram no fallback lexical. Substitua as sete sondas iniciais com `--probes arquivo.jsonl`. Cada linha é um objeto com `text` e `expected` (um rótulo como `pedido` ou `null` para abstenção). O campo opcional `node` aponta para o ramo a avaliar. Para medir generalização, use falas humanas reservadas e evite dividir históricos que compartilhem a mesma árvore entre treino e avaliação.

A LLM usa por padrão uma **cadeia de provedores** (`NPC_LLM_PROVIDER=auto`): tenta Gemini (`GEMINI_API_KEY` / `GOOGLE_API_KEY` do ambiente, modelo padrão `gemini-2.5-flash-lite`, que tem cota diária própria) e, se der rate-limit/quota, tenta o CLI gratuito do OpenCode (`opencode/seaglass-alpha-free`, sem chave nova). Se ambos falharem, o fallback determinístico ainda responde de forma específica para a ação e a cultura. **Não coloque chave real no código nem em `.env` versionado.**

## Estrutura

```text
src/npc_graph/
  math_engine.py       # CF, OCEAN, emoção, confiança, classificador determinístico
  tables.py            # tabelas do paper (Plutchik, OCEAN, Table V/IX/X, presets)
  graph.py             # LangGraph StateGraph
  llm.py               # LangChain Gemini + cadeia Gemini->OpenCode + fallbacks
  opencode_chat.py     # chat model LangChain via `opencode run` (sem chave)
  api.py               # FastAPI local + CORS + web estático
  scenario_generator.py# geração e execução de cenários
  evaluation.py        # avaliação determinística + LLM-as-judge opcional
  __main__.py          # CLI
web/
  index.html           # UI simplificada: abas Jogo e Configurações
  app.js               # chat, ações rápidas, logs e POST /interact
  original_AGENTS_AND_NARRATOLOGY.html # cópia intacta do HTML original
tests/                 # pytest
docs/future_paper.md   # notas para o paper futuro
data/                  # saídas JSONL
```

O arquivo original `C:\Users\Rodrigo\Downloads\AGENTS_AND_NARRATOLOGY.html` não é alterado; uma cópia está em `web/original_AGENTS_AND_NARRATOLOGY.html`.

## Rodar localmente (Windows PowerShell)

```powershell
cd C:\Users\Rodrigo\Downloads\AGENTS_AND_NARRATOLOGY_PROJECT
uv sync --extra test
# use a chave que já está no ambiente; não precisa colar no código
$env:GEMINI_API_KEY = "<sua-chave>"   # ou deixe já exportada
uv run uvicorn npc_graph.api:app --app-dir src --host 127.0.0.1 --port 8000
```

Depois abra `http://127.0.0.1:8000`. O HTML chama `http://127.0.0.1:8000/interact`.

Sem LLM (só matemática determinística), `create_app(llm=None, use_llm=False)` ou `POST /interact` com `"use_llm_classifier": false, "use_llm_dialogue": false`.

## Rodar localmente neste Linux/WSL

```bash
cd /mnt/c/Users/Rodrigo/Downloads/AGENTS_AND_NARRATOLOGY_PROJECT
uv sync --extra test
# GEMINI_API_KEY já está no ambiente
uv run uvicorn npc_graph.api:app --app-dir src --host 127.0.0.1 --port 8000
```

## Testes

```bash
uv run pytest
```

Os testes de matemática não precisam de rede. Os testes de grafo usam `llm=None` ou um `FakeLLM`. Nenhum teste imprime a chave.

### Estudos com LLM real (geram relatórios)

```bash
# 110 interações, 4 culturas + conversas multi-turn
uv run python scripts/self_test.py

# estudo curado: bom / ruim / assustador, com transcrições completas
uv run python scripts/conversation_study.py

# estudo com falas ALEATÓRIAS (semente fixa) nos 4 tipos de NPC
uv run python scripts/random_dialogue_study.py

# dashboard HTML autocontido (gráficos em SVG, abre offline)
uv run python scripts/build_report_html.py
```

Saídas: `docs/self_evaluation.md`, `docs/conversation_study.md`, `docs/random_dialogue_study.md`, **`docs/report.html`** (artefato visual com gráficos, pipeline e onde o LangChain entrou) e os JSONL em `data/`. O estudo aleatório usa `STUDY_SEED` (padrão `42`), `STUDY_N` (padrão `8`) e `STUDY_THROTTLE` (padrão `4s`). **`dialogue_source=llm` é a única prova de que a LLM respondeu**; `llm_enabled=true` sozinho não basta.

## CLI

```bash
uv run python -m npc_graph "Por favor, quero negociar a paz com respeito." --culture Humanos
uv run python -m npc_graph --scenarios 10 --out data/scenario_results.jsonl --judge
uv run python -m npc_graph "..." --no-llm
```

## API `POST /interact`

Compatível com o código original (`npc_name`, `culture_name`, `politeness`, `dignity`, `wealth`, `rationality`, `tLvl`, `pLvl`, `player_action`) e estendido com:

- `cultural_dimensions`: `{time, wealth, dignity, politeness, collectivism, rationality}`;
- `ocean_personality`: `{O, C, E, A, N}`;
- `current_emotion`, `current_mental_state`, `emotion_vector`;
- `proxemic_zone`: `public|social|personal|intimate`;
- `action_key`: opcional; se vazio, LLM classifica texto variado;
- `thread_id`, `messages`;
- `use_llm_classifier`, `use_llm_dialogue`.

Resposta mantém `new_tLvl`, `emotion`, `cultural_factor`, `npc_response` e adiciona `mental_state`, `posture`, `picked_emotion`, `event_emotion_vector`, `new_emotion_vector`, `trace`, `dialogue_source`, `state`.

## Modelo matemático preservado

- `CF = sqrt(CD * (1 - R))` — Eq. (2);
- `tLvl_{t+1} = clamp(tLvl_t + pLvl * mentalFactor, 0, 1)` — Eq. (1);
- `NE_i = sum_j EE_i * p_j * factor_ji / 5` — Eq. (3);
- `CE_{t+1} = clamp(CE_t + clamp(NE, -1, 1), -1, 1)` — Eq. (4);
- Plutchik 4 eixos + intensidades/díades;
- OCEAN Big Five;
- Table V emotions, Table VII/VIII factors, Table IX mental states, Table X trust factors;
- proxêmica `public/social/personal/intimate`.

## O que testar para avaliar a ideia

Veja `docs/future_paper.md`. Resumo: fidelidade matemática, alinhamento cultural/emocional, compreensão de respostas variadas, robustez de schema, custo/latência, e se é possível construir uma base grande de cenários que prepare o NPC para muitas respostas — sem perder a matemática do paper.

## Experimento da árvore gerada com LLM

Leia [como a pesquisa funciona](docs/como-a-pesquisa-funciona.md) para ver a
correspondência entre o artigo, o pipeline e os arquivos de evidência.
O experimento expande duas árvores a partir de estados do LangGraph, usando
uma LLM local para escrever falas do viajante e de Marta. Os
[arquivos da execução](entregaveis/experimento-arvore-llm/) incluem as
gerações aceitas, as rejeições, os estados, a reexecução das transições e os
tokens reportados por chamada.

## Experimento Codex offline

A [metodologia e a reprodução](entregaveis/experimento-codex-offline/README.md)
documentam a geração em lotes nesta sessão, o corpus auditado e a avaliação
dos roteadores. O [resumo para apresentação](entregaveis/experimento-codex-offline/RESUMO-PARA-APRESENTACAO.md)
indica os arquivos de dados, gráficos e vídeos. O modo árvore com Qwen só
classifica rótulos disponíveis e recupera a resposta do ramo. As falas
originais do piloto Qwen permanecem no diretório histórico.
