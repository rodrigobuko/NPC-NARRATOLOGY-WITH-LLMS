# Como o experimento da Taverna Kestelwitz funciona

A pergunta de pesquisa é se conseguimos gerar diálogos que refletem um NPC com
história, cultura, personalidade e memória, e depois levar esses diálogos para
um jogo sem precisar de uma nova geração textual a cada turno. Na taverna, um
forasteiro tenta convencer Marta a deixá-lo dormir no salão durante a
tempestade. O efeito de um pedido muda conforme ela confia no viajante e
conforme o que aconteceu antes.

## Do artigo ao repositório

| No artigo | No repositório | Informação que dá para conferir |
| --- | --- | --- |
| 4.1, amostrar um cenário | [`tavern.py`](../src/npc_graph/tavern.py) e [`tavern_tree_study.py`](../scripts/tavern_tree_study.py) | Biografia, fatos do mundo, ações, confiança inicial, OCEAN e dimensões culturais |
| 4.2, expandir a conversa | [`graph.py`](../src/npc_graph/graph.py) e [`tavern.py`](../src/npc_graph/tavern.py) | Estado anterior, ação simbólica, estado calculado, fala do jogador, fala de Marta e histórico do filho |
| 4.3, comparar estados | [`resumo.json`](../entregaveis/experimento-arvore-llm/resumo.json) | Mesmo cenário e ações, começando com 50% ou 80% de confiança. Cultura e personalidade ficam fixas. Na raiz, o histórico também é o mesmo. Nos filhos, cada ramo tem seu próprio histórico |
| 4.4, representar e verificar | [Árvores e auditorias](../entregaveis/experimento-arvore-llm/) | Transições reexecutadas, respostas brutas, rejeições, origem de cada fala e consumo de tokens |

O [trabalho de Bicalho, Feijó e Baffa](https://www.sbgames.org/proceedings2020/ComputacaoFull/210071.pdf)
fornece o modelo comportamental de referência. O jogo reaproveita ações,
emoções e cálculo de confiança. A biografia de Marta, o estoque de pão e a
regra para acolher o viajante são decisões de design da nossa missão.

## O que acontece em um turno

```mermaid
flowchart LR
    A["Nó pai: histórico e estado de Marta"] --> B["Selecionar uma ação simbólica"]
    B --> C["LangGraph calcula emoção e confiança novas"]
    C --> D["Regra da missão determina o desfecho permitido"]
    A --> E["LLM recebe ação, histórico, estado novo e desfecho"]
    D --> E
    E --> F["Gera fala do viajante e reação de Marta"]
    F --> G["Valida intenção e restrições de cenário"]
    G --> H["Grava novo nó e expande a partir desse histórico"]
```

1. O compilador copia o estado de Marta do nó atual. Seleciona uma ação entre
   as disponíveis, por exemplo pedir abrigo, oferecer ajuda ou ameaçar.
2. O LangGraph recebe a ação simbólica. A lógica em
   [`math_engine.py`](../src/npc_graph/math_engine.py) calcula o efeito
   cultural, atualiza o vetor emocional com OCEAN e chega à nova confiança.
   A missão verifica se Marta já recebeu um pedido e se tem confiança para
   acolher o viajante. A LLM recebe essa decisão como uma restrição.
3. O compilador passa a biografia, o histórico, a ação e o estado resultante
   para a LLM com uma mensagem do LangChain. Neste experimento, quem conversa
   com o servidor local é o adaptador do script. O modelo redige uma
   paráfrase do viajante e uma reação de Marta. A LLM não escolhe os números.
4. Uma saída aceita se torna o texto do ramo e entra no histórico usado para
   gerar o próximo turno. Em uma rejeição, a auditoria guarda a saída bruta
   e o motivo, e o ramo usa uma fala escrita marcada com a origem
   `escrito`. As decisões e o estado continuam reproduzíveis.

Por exemplo, um pedido quando a confiança inicial é de 50% pode levar Marta a
pedir mais informação. A mesma ação com 80% iniciais pode conceder a
hospedagem. Em ambos os casos, a política deriva do estado, e a LLM verbaliza a
reação. Dar um salto de confiança só porque a frase começou com “por favor”
seria avaliar o texto no lugar do modelo comportamental.

## O que já conseguimos testar

- [Árvore experimental de confiança inicial de 50%](../entregaveis/experimento-arvore-llm/arvore-incerta.json)
  e [auditoria dessa árvore](../entregaveis/experimento-arvore-llm/auditoria-incerta.json).
- [Árvore experimental de confiança inicial de 80%](../entregaveis/experimento-arvore-llm/arvore-confiante.json)
  e [auditoria pareada](../entregaveis/experimento-arvore-llm/auditoria-confiante.json).
- [Vídeo de pernoite](../entregaveis/demo-pernoite.mp4). Mostra o caminho pelo
  jogo da árvore de controle, com falas escritas. Ele verifica a mecânica
  jogável, desde o pedido de abrigo até o descanso dentro da taverna.
- [Registro do modo ao vivo](../entregaveis/conversas-pernoite.json). Mede
  outra condição, na qual a LLM produz falas durante a conversa. A origem de
  cada turno indica se a fala veio do modelo ou da árvore.
- [Piloto anterior](../entregaveis/dados-piloto.json). Contém os resultados
  históricos da missão do celeiro, inclusive medições de custo e a comparação
  entre prompts com e sem informação de estado. Use a identificação da
  versão ao colocar esses números num gráfico.

A profundidade do piloto é dois. A versão jogável transforma o limite em um encerramento da negociação. Parte das recusas vem desse limite e sua frequência não mede hostilidade espontânea de Marta.

A auditoria reexecuta a ação simbólica para cada pai e confere confiança,
vetor emocional, estado mental, emoção dominante e prefixo do histórico.
O roteador lexical funciona como uma verificação conservadora de paráfrases.
A aprovação automática é evidência de que as condições verificadas foram
respeitadas. Coerência semântica, naturalidade e diversão ainda exigem
avaliação humana, e a amostra tem ramos com prefixos compartilhados.

## Como reproduzir

Com um servidor local compatível com a API de chat rodando, execute. Use a porta e o alias em que carregou seu modelo. O exemplo corresponde à execução com Qwen2.5-1.5B quantizado em Q4:

```bash
uv run python scripts/tavern_tree_study.py --url http://127.0.0.1:8090 --model qwen2.5-1.5b-q4 --out /tmp/kestelwitz-reproducao
NPC_TAVERN_TREE=entregaveis/experimento-arvore-llm/arvore-incerta.json \
  NPC_TAVERN_PORT=8004 bash scripts/run_kestelwitz.sh
```

Na [porta 8004](http://localhost:8004/taverna/), selecione **Árvore pré-compilada**.
Abra **Dados da interação** para conferir a origem da fala em cada ramo.
A árvore padrão mais ampla, usada como controle de gameplay, continua
disponível com o comando de inicialização sem `NPC_TAVERN_TREE`.

### Distinção importante para a apresentação

A árvore é uma estrutura de dados compilada, e cada nó identifica um momento
da conversa. Um **nó** guarda estado, histórico e possíveis saídas. Uma
**aresta** registra a ação e as duas falas associadas à transição. A ação de
design “pedir para dormir aqui” pode usar a mesma ação cultural
`polite_talk` que “oferecer para secar a lenha”. O efeito no modelo cultural
pode ser o mesmo, enquanto a regra da história só considera a hospedagem
depois de um pedido. A árvore experimental foi produzida por expansão
recursiva. O corpus pode servir para treinar um roteador depois, mas o
roteador atual combina rótulos e exemplos e a árvore não é um modelo treinado.

A primeira sondagem com um modelo pequeno aceitou uma saída que copiou a
abertura de Marta como se fosse do viajante. Ela está preservada na pasta
[`sondagem`](../entregaveis/experimento-arvore-llm/sondagem/). Esse erro
motivou uma verificação de falas já presentes no histórico e um filtro para
casos claros de inversão de papéis. Ele também mostra por que os números de
aceitação automática devem vir acompanhados da inspeção das falas.

No piloto, uma única chamada gera o par de falas após o simulador calcular o
estado. A ação simbólica já está fixada quando isso acontece, mas as duas vozes
recebem o contexto da mesma chamada. Separar a realização do jogador e a
resposta de Marta em duas chamadas permitiria ocultar do jogador sintético o
estado resultante e a decisão narrativa de Marta. Esse é um controle ainda
ausente nesta execução.

O modelo usado na execução de referência é
[Qwen2.5-1.5B-Instruct, GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF),
quantizado em Q4_K_M e executado em CPU pelo llama.cpp. As sondagens usaram
Qwen2.5-0.5B e versões diferentes do prompt e da validação. Por isso, as
taxas entre sondagens servem como registro de desenvolvimento e não como
comparação isolada entre tamanhos de modelo.

### O que testaria em seguida

Para medir a contribuição cultural, mantenha fixos mundo, instruções,
ações, modelo, orçamento e histórico. Compare a mesma cena com e sem o
estado vindo do simulador. Depois, mostre as transcrições em ordem aleatória
a avaliadores que desconheçam a condição. Registre se a fala respeita o
papel, o desfecho e o tom esperado, e se a interação parece natural.
Para avaliar agência e diversão, peça às pessoas que joguem as duas
versões e alternem a ordem. Classifique a qualidade por trajetória e
mantenha ramos com o mesmo prefixo na mesma partição de treino ou teste.

## Resultado da execução de referência

| Confiança inicial | Nós | Arestas reexecutadas pelo LangGraph | Pares novos aceitos | Falas de Marta da LLM | Tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| 50% | 13 | 12/12 | 0/12 | 2/12 | 7.789 |
| 80% | 10 | 9/9 | 0/9 | 2/9 | 5.789 |
| Total | 23 | 21/21 | 0/21 | 4/21 | 13.578 |

No ramo `inicio/pedido`, a confiança de Marta passou de **50% para 64%**, e
a conversa continuou. Ao iniciar em 80%, o mesmo pedido levou a **94%** e
Marta acolheu o forasteiro. Isso testa a consequência do estado inicial no
simulador. Não houve aprovação de um par completo com paráfrase nova: o
modelo repetiu a fala de referência do jogador. Na revisão por componente,
quatro falas geradas de Marta passaram em folhas que já encerravam a
conversa. Nesses casos, a opção escolhida pelo jogador permaneceu a fala
escrita que o modelo havia recebido e repetido, preservando o significado
do turno. Como as folhas não têm descendentes, a troca não altera prompts
que já foram executados. O restante da árvore usa o controle escrito.

O [vídeo da árvore offline](../entregaveis/experimento-arvore-llm/demo-arvore-offline.mp4)
mostra a árvore de 50% no navegador. A pessoa oferece ajuda, depois ameaça
Marta. A primeira reação foi escrita e a reação final foi gerada offline.
Ao abrir **Dados da interação**, aparece a origem e a transição de confiança.
O vídeo comprova a reprodução de uma fala compilada no jogo. Os arquivos
`auditoria-*.json` são o registro da etapa de geração e permitem localizar
o prompt e a saída bruta via `call_index`. O campo `generation_error` se
refere à tentativa de validar o par completo, mesmo quando a fala de Marta
foi aproveitada separadamente na folha.
