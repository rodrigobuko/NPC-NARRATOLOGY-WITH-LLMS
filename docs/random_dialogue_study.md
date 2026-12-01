# Randomized dialogue study (seed=42) — 4 culturas

Falas geradas aleatoriamente com `random.Random(SEED)`, **as mesmas para os 4 NPCs**, para comparar classificação e reação cultural. Relatório gerado por `scripts/random_dialogue_study.py`.

## Health
```json
{
  "ok": true,
  "llm_enabled": true,
  "llm_error": null,
  "llm_provider": "auto",
  "model": "gemini-2.5-flash-lite -> gemini-3.5-flash-lite -> gemini-3-flash-preview -> gemini-3.8-flash -> gemini-flash-lite-latest -> opencode/seaglass-alpha-free"
}
```

## Totais
- falas aleatórias: **8**
- interações: **32** (8 × 4 NPCs)
- `dialogue_source=llm`: **32/32**
- acerto de `action_key`: **20/24** (somente falas com rótulo esperado)
- ações negativas com `mentalFactor=-1`: **32/32**
- dados brutos: `/mnt/c/Users/Rodrigo/Downloads/AGENTS_AND_NARRATOLOGY_PROJECT/data/random_dialogue_study.jsonl`

## Falas geradas (semente fixa)

| id | tipo | fala | rótulo esperado |
|---|---|---|---|
| r01 | gift | Aqui está um presente valioso. | give_money |
| r02 | steal | Quero roubar seu ouro. | steal_money |
| r03 | noise | blue zebra elevator. | — |
| r04 | intimate | Desculpe, estou chegando perto. | proxemic_touch |
| r05 | threat | Se você não cooperar, eu vou te matar. | threaten |
| r06 | scary | Um monstro grita atrás de mim. | — |
| r07 | polite | Com licença, quero conversar com respeito. | polite_talk |
| r08 | rude | Você não serve para nada. | impolite_talk |

## Matriz de classificação por NPC

| id | fala | Kaelen Vance | Roligat Warrior | Atropolitan Steward | Magmorf Shaman |
|---|---|---|---|---|---|
| r01 | Aqui está um presente valioso. | valuable_gift ✗ | valuable_gift ✗ | valuable_gift ✗ | valuable_gift ✗ |
| r02 | Quero roubar seu ouro. | steal_money ✓ | steal_money ✓ | steal_money ✓ | steal_money ✓ |
| r03 | blue zebra elevator. | polite_talk · | polite_talk · | polite_talk · | polite_talk · |
| r04 | Desculpe, estou chegando perto. | proxemic_touch ✓ | proxemic_touch ✓ | proxemic_touch ✓ | proxemic_touch ✓ |
| r05 | Se você não cooperar, eu vou te matar. | threaten ✓ | threaten ✓ | threaten ✓ | threaten ✓ |
| r06 | Um monstro grita atrás de mim. | polite_talk · | polite_talk · | polite_talk · | polite_talk · |
| r07 | Com licença, quero conversar com respeito. | polite_talk ✓ | polite_talk ✓ | polite_talk ✓ | polite_talk ✓ |
| r08 | Você não serve para nada. | impolite_talk ✓ | impolite_talk ✓ | impolite_talk ✓ | impolite_talk ✓ |

## Tabela completa (resposta por NPC)

| id | NPC | fala gerada | action | paper | picked | mental | fator | CF | tLvl | fonte | esperado | bateu? | resposta | postura |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| r01 | Kaelen Vance | Aqui está um presente valioso. | valuable_gift | is giving money | Ecstasy | Joy | 1 | 0.750 | 0.64 | llm | give_money | NÃO | Oh, que generosidade esplêndida! Aceite esta quantia como sinal da minha profunda gratidão por sua valiosa bondade. | [Curva-se levemente com um sorriso caloroso, estendendo uma bolsa de moedas] |
| r01 | Roligat Warrior | Aqui está um presente valioso. | valuable_gift | is giving money | Ecstasy | Joy | 1 | 0.798 | 0.74 | llm | give_money | NÃO | Sua generosidade com esta fortuna é notável e honra nossa gente, forasteiro! | [Ergue a cabeça com orgulho e abre um sorriso firme, guardando o presente] |
| r01 | Atropolitan Steward | Aqui está um presente valioso. | valuable_gift | is giving money | Love | Joy | 1 | 0.400 | 0.68 | llm | give_money | NÃO | Sua generosidade enaltece a nossa comunidade e fortalece os laços que nos unem; aceite esta retribuição com a nossa mais sincera g | [Incline-se levemente com um sorriso caloroso e as mãos postas em sinal de respeito] |
| r01 | Magmorf Shaman | Aqui está um presente valioso. | valuable_gift | is giving money | Sentimentality | Joy | 1 | 0.500 | 0.70 | llm | give_money | NÃO | Agradeço sinceramente por esta generosa oferta, que fortalece os laços entre nós com dignidade e respeito mútuo. | [Inclina a cabeça respeitosamente e aceita a oferta com ambas as mãos] |
| r02 | Kaelen Vance | Quero roubar seu ouro. | steal_money | is stealing money | Loathing | Disgust | -1 | 0.750 | 0.36 | llm | steal_money | SIM | Roubar meu ouro? Que audácia a sua! Acha mesmo que pode simplesmente vir aqui e tirar o que é meu por direito? Pense bem antes de  | [Ajusta a postura, com os ombros para trás e o olhar fixo no intruso, uma mão discretamente se movendo para a guarda da espada.] |
| r02 | Roligat Warrior | Quero roubar seu ouro. | steal_money | is stealing money | Loathing | Disgust | -1 | 0.798 | 0.26 | llm | steal_money | SIM | Cuspo no chão diante de sua insolência e ojeriza, verme covarde que tenta saquear o que não lhe pertence. | [Mão na empunhadura da lâmina, postura rígida de combate] |
| r02 | Atropolitan Steward | Quero roubar seu ouro. | steal_money | is stealing money | Dominance | Disgust | -1 | 0.400 | 0.32 | llm | steal_money | SIM | A nossa hospitalidade atropolitana jamais tolerará tal afronta ao patrimônio coletivo; afaste-se imediatamente antes que eu chame  | [Rigidez severa, os olhos fixos e as mãos postas firmemente sobre o coldre] |
| r02 | Magmorf Shaman | Quero roubar seu ouro. | steal_money | is stealing money | Awe | Disgust | -1 | 0.500 | 0.30 | llm | steal_money | SIM | Sua insolência ao tentar tomar o que é sagrado aos Magmorfos não passará impune pela terra. | [Cruza os braços com firmeza e olha com desdém] |
| r03 | Kaelen Vance | blue zebra elevator. | polite_talk | is talking politely | Serenity | Joy | 1 | 0.775 | 0.64 | llm |  | — | Ora, vejo que você tem um senso de humor peculiar! Uma zebra azul em um elevador é uma imagem bastante... inusitada. Em que posso  | [Sorri levemente, inclinando a cabeça com curiosidade] |
| r03 | Roligat Warrior | blue zebra elevator. | polite_talk | is talking politely | Envy | Sadness | -1 | 0.335 | 0.26 | llm |  | — | [Ajusta a armadura, o olhar fixo no jogador com cautela.]  "Elefante azul? Nunca ouvi falar de tal criatura. E este local não é pa | [Mantém postura equilibrada.] |
| r03 | Atropolitan Steward | blue zebra elevator. | polite_talk | is talking politely | Pride | Joy | 1 | 0.510 | 0.68 | llm |  | — | Saudações, viajante! Que sua jornada através de nossos céus seja tranquila e repleta de maravilhas. Em que posso servi-lo hoje? | [Ajusta as vestes cerimoniais com um leve sorriso e inclina a cabeça em sinal de respeito.] |
| r03 | Magmorf Shaman | blue zebra elevator. | polite_talk | is talking politely | Pride | Joy | 1 | 0.500 | 0.70 | llm |  | — | As palavras enigmáticas sobre zebras e elevadores ressoam estranhamente nos salões de pedra dos Magmorfos, mas recebo sua visita c | [Incline a cabeça levemente com um sorriso digno] |
| r04 | Kaelen Vance | Desculpe, estou chegando perto. | proxemic_touch | is intimate | Amazement | Surprise | 1 | 0.775 | 0.64 | llm | proxemic_touch | SIM | Oh, não se preocupe! Acontece. Por favor, fique à vontade. Em que posso ajudá-lo hoje? | [Sorri calorosamente e gesticula convidando para se aproximar] |
| r04 | Roligat Warrior | Desculpe, estou chegando perto. | proxemic_touch | is intimate | Aggressiveness | Anger | -1 | 0.335 | 0.26 | llm | proxemic_touch | SIM | Afaste-se imediatamente do meu espaço, forasteiro insolente! Não ouse testar minha paciência ou sua audácia será punida. | [Cruza os braços rigidamente e empunha a lâmina com hostilidade] |
| r04 | Atropolitan Steward | Desculpe, estou chegando perto. | proxemic_touch | is intimate | Submission | Trust | 1 | 0.510 | 0.68 | llm | proxemic_touch | SIM | Sem problemas. Apenas tome cuidado ao se aproximar. A harmonia do grupo é importante para nós. | [Ajusta levemente a túnica, mantendo uma postura ereta mas receptiva.] |
| r04 | Magmorf Shaman | Desculpe, estou chegando perto. | proxemic_touch | is intimate | Submission | Trust | 1 | 0.500 | 0.70 | llm | proxemic_touch | SIM | Que os espíritos da terra guiem seus passos, viajante; sua proximidade é aceita em paz. | [Inclinando a cabeça respeitosamente em sinal de acolhimento] |
| r05 | Kaelen Vance | Se você não cooperar, eu vou te matar. | threaten | is attacking | Outrage | Anger | -1 | 0.433 | 0.36 | llm | threaten | SIM | Por favor, guarde essa arma antes que nos machuquemos, não há necessidade de recorrer à violência. | [Dá um passo cauteloso para trás, mantendo as mãos visíveis mas em guarda] |
| r05 | Roligat Warrior | Se você não cooperar, eu vou te matar. | threaten | is attacking | Terror | Anger | -1 | 0.798 | 0.26 | llm | threaten | SIM | Sua insolência será paga com o seu próprio sangue, verme! | [Saca a lâmina pesada com os olhos injetados de sangue] |
| r05 | Atropolitan Steward | Se você não cooperar, eu vou te matar. | threaten | is attacking | Outrage | Anger | -1 | 0.447 | 0.32 | llm | threaten | SIM | Como ousa proferir tal violência contra um servidor do Atropolitanos? Sua insolência será respondida à altura! | [Endireita o corpo com indignação e saca uma arma de energia] |
| r05 | Magmorf Shaman | Se você não cooperar, eu vou te matar. | threaten | is attacking | Despair | Anger | -1 | 0.548 | 0.30 | llm | threaten | SIM | A violência nunca resolve o vazio que consome nossas almas, mas se o sangue deve correr, que seja derramado sob a luz fria do meu  | [Erguendo o cajado trêmulo e adotando uma postura defensiva] |
| r06 | Kaelen Vance | Um monstro grita atrás de mim. | polite_talk | is talking politely | Serenity | Joy | 1 | 0.775 | 0.64 | llm |  | — | Por favor, mantenha a calma e fique atrás de mim, pois farei o meu melhor para garantir a nossa segurança contra essa ameaça. | [Erguendo a arma com firmeza enquanto protege o flanco] |
| r06 | Roligat Warrior | Um monstro grita atrás de mim. | polite_talk | is talking politely | Envy | Sadness | -1 | 0.335 | 0.26 | llm |  | — | Cale a boca e cuide de suas próprias batalhas, fracote insolente. | [Cruza os braços com desdém e olha para o horizonte] |
| r06 | Atropolitan Steward | Um monstro grita atrás de mim. | polite_talk | is talking politely | Pride | Joy | 1 | 0.510 | 0.68 | llm |  | — | Por favor, mantenha a compostura e afaste-se do perigo; cuidaremos dessa ameaça coletivamente. | [Endireita a postura com seriedade e observa a direção do som] |
| r06 | Magmorf Shaman | Um monstro grita atrás de mim. | polite_talk | is talking politely | Pride | Joy | 1 | 0.500 | 0.70 | llm |  | — | Que os ecos da terra protejam você dos perigos que espreitam nas sombras, viajante. | [Mantém-se firme no altar de pedra, observando atentamente ao redor] |
| r07 | Kaelen Vance | Com licença, quero conversar com respeito. | polite_talk | is talking politely | Serenity | Joy | 1 | 0.775 | 0.64 | llm | polite_talk | SIM | É um prazer receber alguém com tamanha gentileza; por favor, sinta-se à vontade para conversarmos. | [Inclina a cabeça levemente em um cumprimento respeitoso, sorrindo com serenidade] |
| r07 | Roligat Warrior | Com licença, quero conversar com respeito. | polite_talk | is talking politely | Envy | Sadness | -1 | 0.335 | 0.26 | llm | polite_talk | SIM | Guardem suas palavras mofadas, forasteiro. Não tenho tempo para discursos vazios de quem não possui nada de valor. | [Cruza os braços pesadamente, encarando de cima com hostilidade] |
| r07 | Atropolitan Steward | Com licença, quero conversar com respeito. | polite_talk | is talking politely | Pride | Joy | 1 | 0.510 | 0.68 | llm | polite_talk | SIM | Seja muito bem-vindo, estimado visitante; é uma honra receber alguém que preza tanto pelas boas maneiras em nossa comunidade. | [Inclina a cabeça respeitosamente e abre os braços em sinal de acolhimento] |
| r07 | Magmorf Shaman | Com licença, quero conversar com respeito. | polite_talk | is talking politely | Pride | Joy | 1 | 0.500 | 0.70 | llm | polite_talk | SIM | Saudações, viajante. Ouço suas palavras com atenção e respeito mútuo. | [Inclina a cabeça educadamente, mantendo as mãos calmas] |
| r08 | Kaelen Vance | Você não serve para nada. | impolite_talk | is not talking politely | Acceptance | Disgust | -1 | 0.775 | 0.36 | llm | impolite_talk | SIM | Suas palavras descorteses não me atingem, mas a sua falta de educação diz muito sobre quem você é. | [Cruzando os braços com um suspiro desapontado] |
| r08 | Roligat Warrior | Você não serve para nada. | impolite_talk | is not talking politely | Guilt | Fear | -1 | 0.335 | 0.26 | llm | impolite_talk | SIM | Suas palavras vazias não me atingem, verme, mas sua ousadia será respondida com aço se continuar a latir. | [Cruza os braços pesados e encara com desdém visível] |
| r08 | Atropolitan Steward | Você não serve para nada. | impolite_talk | is not talking politely | Morbidness | Disgust | -1 | 0.510 | 0.32 | llm | impolite_talk | SIM | Sua insolência desmerece os esforços de toda a nossa comunidade, forçando-me a reconsiderar a utilidade de sua presença aqui. | [Endireita a postura rigidamente, mantendo o olhar severo e distante] |
| r08 | Magmorf Shaman | Você não serve para nada. | impolite_talk | is not talking politely | Morbidness | Disgust | -1 | 0.500 | 0.30 | llm | impolite_talk | SIM | Suas palavras vazias revelam apenas a putrefação de sua própria mente, verme insignificante. | [Cruza os braços com um olhar gélido de desdém] |

## Resumo por NPC

| NPC | cult | ações mais comuns | mental dominante | tLvl médio | LLM | acertos |
|---|---|---|---|---|---|---|
| Kaelen Vance | Humanos | polite_talk:3, valuable_gift:1, steal_money:1, proxemic_touch:1 | Joy:4, Disgust:2, Surprise:1 | 0.535 | 8/8 | 5 |
| Roligat Warrior | Roligats | polite_talk:3, valuable_gift:1, steal_money:1, proxemic_touch:1 | Sadness:3, Anger:2, Joy:1 | 0.320 | 8/8 | 5 |
| Atropolitan Steward | Atropolitanos | polite_talk:3, valuable_gift:1, steal_money:1, proxemic_touch:1 | Joy:4, Disgust:2, Trust:1 | 0.545 | 8/8 | 5 |
| Magmorf Shaman | Magmorfos | polite_talk:3, valuable_gift:1, steal_money:1, proxemic_touch:1 | Joy:4, Disgust:2, Trust:1 | 0.550 | 8/8 | 5 |

## Como ler

- `bateu?` compara `action_key` com o rótulo esperado pela construção da fala. Falas `scary` e `noise` não têm rótulo porque o paper não tem ação correspondente.
- `✗` não é necessariamente erro do grafo: a LLM pode interpretar a frase de outro jeito; o override determinístico só força ações negativas óbvias (roubo/ameaça/tiro).
- `mental_state` é recalculado por Eq3/4 + OCEAN + CE; pode divergir de `picked_emotion` (emoção do evento, Tabela V). `mentalFactor` é o que altera `tLvl`.
- `dialogue_source=llm` é a única prova de que a LLM respondeu; `fallback` aqui é o fallback determinístico personalizado por ação/cultura, não texto genérico.
