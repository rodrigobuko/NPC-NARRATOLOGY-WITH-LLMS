# AGENTS_AND_NARRATOLOGY — testbed LangGraph + LangChain

Projeto local para testar a extensão do paper **Bicalho–Feijó–Baffa (2020), *A Culture Model for Non-Player Characters' Behaviors in Role-Playing Games*** com **LangChain + LangGraph + LLM**.

A ideia aqui é **pesquisa/teste**, não “colocar in game”. O núcleo determinístico do paper é preservado; a LLM entra para:

1. classificar respostas variadas do usuário;
2. gerar diálogo/postura de NPC em contexto cultural/emocional;
3. gerar cenários variados para avaliar o framework;
4. servir como judge opcional na avaliação.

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
