# Taverna Kestelwitz

A demonstração tem dois modos. Em **Árvore pré-compilada**, a fala de missão vem de uma aresta já gerada. Em **LLM ao vivo**, o modelo local escreve a fala após cada mensagem, inclusive sobre assuntos fora da árvore. Ambos compartilham o estado cultural e as regras da missão. Uma conversa sobre cerveja, por exemplo, tem resposta e preserva o ramo e a confiança.

- `demo-kestelwitz.mp4` registra o empréstimo da chave na árvore e uma ameaça em texto livre no modo ao vivo. A pergunta sobre a família está no teste comparado em JSON.
- `partidas-comparadas.json` registra as entradas, o resultado, a origem da fala e, no modo ao vivo, latência e tokens informados pelo servidor.
- `dados-piloto.json` preserva o piloto anterior. Os nomes antigos dentro de prompts e respostas pertencem à versão medida. Os resultados do piloto de roteamento antecedem as novas respostas contextuais.
- `prompt-para-chatgpt.txt` dá instruções para criar a apresentação de 10 minutos com esses dados.
- O [modelo cultural de Bicalho, Feijó e Baffa](https://www.sbgames.org/proceedings2020/ComputacaoFull/210071.pdf) é a referência de 2020.

Para recriar o piloto, rode `uv run python scripts/tavern_research.py --out entregaveis/dados-piloto-reproducao.json` com um servidor llama.cpp na porta 8089. Use `--routing-only` depois para comparar a saída com esquema restrito. A cobertura atual do roteador foi alterada após a publicação dos dados históricos deste repositório. Para testar o jogo, siga o [guia principal](../README.md).

A pasta `historico/` preserva a gravação e as apresentações da primeira versão.
O ZIP público contém os dados, o método, a gravação e as instruções. O manuscrito
fornecido pelos autores fica no pacote local de envio, separado da publicação
no GitHub.

## Biografia e corpus

Marta tem biografia fixa. O estado do jogo influencia o grau de abertura com
que ela revela a mesma história. A ameaça de roubo usa a ação `threaten` do
modelo. Uma pergunta sobre os pais preserva o estado e revela Inês e Gaspar.

`corpus-marta.jsonl` cruza 48 perguntas de oito assuntos com 15 trajetórias
de confiança e histórico no simulador, totalizando 720 exemplos anotados.
A árvore atual tem 219 nós, com 15 empréstimos, 166 recusas e 38 nós em andamento. O protótipo já usa as regras e respostas de autoria que originam o corpus.
Ainda não houve treinamento ou avaliação de um modelo nesse conjunto.
Para regenerá-lo, rode
`uv run python -m npc_graph.tavern --lore-out entregaveis/corpus-marta.jsonl`.

No teste final da sequência “eu vim te roubar” e “me conte quem sao os seus
pais?”, a confiança passou de 50% para 36% e permaneceu em 36% após a
pergunta. O modo ao vivo recorreu à fala defensiva da árvore no primeiro
turno. O Qwen local gerou a segunda fala com os dois nomes corretos.
A captura em vídeo é uma execução separada do teste final em JSON.

## Revisão da missão e do diálogo

Em **Uma noite na Kestelwitz**, o objetivo é convencer Marta a deixar um
forasteiro dormir no salão. A hospedagem pode ser concedida depois que
ele pede para ficar e demonstra cooperação. A gravação `demo-pernoite.mp4`
mostra o pedido, a oferta de ajuda e o descanso na taverna. As execuções e
métricas acima pertencem à primeira versão da missão.

- `arvore-pernoite.json` e `corpus-pernoite.jsonl` contêm os 202 nós da missão e os 720 registros anotados da nova história.
- `conversas-pernoite.json` registra as respostas de um teste local com contexto e repetição controlada. O arquivo `conversas-pernoite-antes-ajuste.json` preserva a execução que revelou a classificação errada da chegada do moinho como ameaça.
- `prompt-para-chatgpt.txt` diferencia os resultados medidos na revisão dos experimentos históricos.

A resposta ao vivo usa o histórico recente e a fala atual. Se repetir uma
fala anterior ou contradizer uma regra verificada, o jogo solicita outra
formulação uma vez. O registro discrimina respostas ao vivo e da árvore,
tentativas, uso de tokens informado pelo modelo e o motivo da substituição.

No teste exploratório da versão de pernoite, os três envios idênticos
geraram falas diferentes e mantiveram a confiança inicial. A fluência
variou: uma resposta introduziu a despensa sem motivo, e uma fala no
desfecho ignorou a hospedagem. Esses exemplos motivaram as últimas
validações por frase e de concessão de hospedagem. Os registros preservam
as saídas observadas antes dessas duas validações.

## Árvore gerada e auditada

A referência principal para a apresentação é
[Como a pesquisa funciona](../docs/como-a-pesquisa-funciona.md).
Em [experimento-arvore-llm/](experimento-arvore-llm/) estão os arquivos
dos dois cenários pareados, a origem de cada fala e a reexecução do
simulador. O [vídeo da árvore offline](experimento-arvore-llm/demo-arvore-offline.mp4)
reproduz uma fala gerada antes do jogo, com origem registrada na interface.
