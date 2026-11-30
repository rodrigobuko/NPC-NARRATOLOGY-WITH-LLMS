# Notas para o paper futuro

A ideia aqui não é transformar o protótipo em gameplay; é **testar e gerar uma base**. A contribuição futura pode ser:

> LLMs podem estender o modelo cultural/emocional determinístico de Bicalho–Feijó–Baffa, mantendo a matemática auditável, enquanto geram e entendem respostas variadas do usuário. O próximo passo não é só diálogo mais fluente; é construir uma base de cenários grande o suficiente para preparar NPCs para muitas respostas possíveis.

## Separação importante

**Matemática determinística (não deixar a LLM decidir):**
- `CF = sqrt(CD * (1 - R))`;
- `tLvl_{t+1} = clamp(tLvl_t + pLvl * mentalFactor, 0, 1)`;
- `NE` / `CE` e clamps;
- mental state -> `mentalFactor`.

**LLM (o que testar):**
- classificação de intenção em texto livre variado;
- geração de resposta + postura em personagem;
- geração de cenários para avaliação;
- LLM-as-judge para alinhamento cultural/emocional.

## Métricas sugeridas

1. **Fidelidade matemática:** erro absoluto de `CF` e `tLvl` vs. cálculo determinístico. Deve ser 0.
2. **Bounds:** `tLvl`, `CF`, `CE`, `EE` sempre em limites.
3. **Schema:** JSON sempre válido; nenhuma chave inventada.
4. **Alinhamento cultural:** NPC com `politeness` alta reage melhor a fala polida; `dignity` alta pune invasão proxêmica; `wealth` alta pune roubo/item inútil; `rationality` alta dampena emoção (`1-R`).
5. **Alinhamento emocional:** `mentalState` esperado -> resposta coerente; `tLvl < 0.3` hostil/guarda; `tLvl > 0.7` caloroso/cooperativo.
6. **Compreensão de respostas variadas:** PT/EN, educação vs. rudeza, ameaça, roubo, presente, ambiguidade, gírias, respostas indiretas. Não só regex.
7. **Robustez:** entrada vazia/curta/longa; LLM falha -> fallback determinístico; JSON inválido -> recuperação.
8. **Custo/latência:** tokens, chamadas LLM por turno, tempo.
9. **Base de dados:** cenários gerados + resultados + avaliação em JSONL; cobertura de culturas/OCEAN/ações/proxêmica; evitar memorizar respostas sem testar generalização.

## Construção da base

`scenario_generator.generate_and_run(...)` gera cenários variados, roda o grafo e grava `scenario`, `result`, `evaluation`, `llm_judge` em JSONL. A base não deve substituir a matemática; serve para testar cobertura e aprender quais respostas precisam de melhor prompt/contexto.

## LangGraph

Grafo atual:

```text
ActionEvaluator -> EmotionEngine -> TrustTracker -> DialogueGenerator
```

A ordem segue a lógica do paper: emoção/mentalFactor precisa existir antes de atualizar confiança. A versão gerada anteriormente pelo notebook listava `TrustTracker` antes de `EmotionEngine`; aqui corrigimos para testar fidelidade. Estado mantém `CE`, `tLvl`, `pLvl`, cultura, OCEAN, mensagens e `trace`. `thread_id` usa checkpointer (`MemorySaver`) para execução stateful.
