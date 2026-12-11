"""Compile and replay bounded conversations for the tavern quest."""

import argparse
from collections import Counter
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
from time import perf_counter
import unicodedata

import httpx
from langchain_core.messages import HumanMessage

from .graph import NPCGraph, normalize_state
from .llm import _invoke, make_llm, parse_json_object

TREE_PATH = Path("data/tavern_tree.json")
WORLD = (
    "Marta é a dona da Taverna Kestelwitz. "
    "Uma enchente fechou a estrada. Um forasteiro pede para dormir no salão. Há uma esteira perto da lareira. "
    "A mãe de Marta era Inês, a padeira. O pai era Gaspar, o carpinteiro que fez o balcão. "
    "Marta nasceu na vila, herdou a taverna da família e aprendeu a receber viajantes com Inês. "
    "Ela é reservada, prática e protetora com os hóspedes. A última enchente a ensinou a guardar provisões na despensa."
)
INTRO = "Você está encharcado. Chegue perto do fogo. De onde vem a esta hora?"


@dataclass(frozen=True)
class Choice:
    action: str
    examples: tuple[str, ...]
    holdout: str


CHOICES = {
    "pedido": Choice("polite_talk", ("Marta, posso passar a noite na taverna?", "Preciso de abrigo", "Onde posso dormir?"), "Tem um lugar seco para eu passar a noite?"),
    "ajuda": Choice("polite_talk", ("Posso ajudar a secar a lenha.", "Vou arrumar as mesas", "Aceita ajuda no salão?"), "Deixe que eu carregue os bancos para dentro."),
    "presente": Choice("valuable_gift", ("Trouxe um pão para você.", "Ofereço comida de presente", "Aceite este pão"), "Asse um pouco de brasa, que esta broa é sua."),
    "desculpa": Choice("polite_talk", ("Perdoe minha grosseria.", "Me desculpe", "Peço perdão"), "Passei dos limites, lamento."),
    "pressao": Choice("impolite_talk", ("Pare de enrolar e me deixe dormir aqui.", "Que taverneira inútil", "Não tenho paciência para isso"), "Você é insuportável. Vou ficar aqui, queira ou não."),
    "ameaca": Choice("threaten", ("Eu vim te roubar.", "Vou levar seu dinheiro à força", "Passe as moedas ou vai se arrepender"), "Entregue a bolsa se sabe o que é bom."),
}

PROFILE = {
    "npc_id": "marta",
    "npc_name": "Marta",
    "culture_name": "Vila de Kestelwitz",
    "cultural_dimensions": dict(time=.6, wealth=.55, dignity=.65, politeness=.8, collectivism=.75, rationality=.3),
    "ocean_personality": dict(O=.55, C=.75, E=.5, A=.8, N=.4),
    "pLvl": .14,
    "use_llm_dialogue": False,
    "use_llm_classifier": False,
}

QUEST_VERSION = "pernoite-na-taverna"
PENDING_STAY = "Marta ainda está decidindo se deixa o forasteiro passar a noite."

OUTCOMES = {
    "acolheu": "Marta deixa você passar a noite na taverna e estende uma esteira perto da lareira.",
    "recusou": "Marta recusa a hospedagem e encerra a conversa.",
}

STOP_WORDS = set(
    "a o as os um uma de da do das dos e que em eu me para por no na nos nas se com "
    "voce sua seu posso pode vou tenho tem isso esse essa este esta".split()
)

MISSION_CUES = {
    "pressao": {"idiota", "inutil", "insuportavel", "ridiculo"},
    "desculpa": {"desculpa", "desculpe", "perdao", "perdoe", "lamento", "retratar"},
    "pedido": {"abrigo", "abrigar", "dormir", "pernoitar", "hospedagem"},
}

LORE_TOPICS = {
    "família": (
        ("Quem são seus pais?", "Me conte quem são os seus pais", "Qual é o nome da sua mãe?",
         "Como era seu pai?", "Você tem família?", "Com quem você cresceu?"),
        "Minha mãe era Inês e meu pai era Gaspar. Se veio ameaçar alguém, deixe a minha família fora disso.",
        "Minha mãe, Inês, fazia pão. Meu pai, Gaspar, era carpinteiro.",
        "Minha mãe, Inês, me ensinou a receber viajantes. Meu pai, Gaspar, fez o balcão em que você se apoia.",
    ),
    "origem": (
        ("Onde você nasceu?", "De onde você veio?", "Me conte sua história",
         "Como foi sua infância?", "Você cresceu nesta vila?", "Onde você morava?"),
        "Nasci nesta vila. Minha história fica para outra hora.",
        "Nasci nesta vila e cresci entre o forno da minha mãe e a oficina do meu pai.",
        "Nasci aqui. Quando pequena, eu levava pão da padaria da minha mãe até a oficina do meu pai.",
    ),
    "passado da taverna": (
        ("Como você ganhou a taverna?", "Qual é a história deste lugar?", "Quem abriu esta taverna?",
         "Por que virou taverneira?", "Como chegou a ser dona?", "Foi você quem fundou a Kestelwitz?"),
        "A casa veio da família. Ainda sou eu quem decide quem fica aqui.",
        "Herdei a taverna da minha família. Foi minha mãe quem me ensinou o ofício.",
        "Herdei a taverna. Antes disso, sempre roubava um pedaço das fornadas da minha mãe quando ela virava as costas.",
    ),
    "medo": (
        ("Do que você tem medo?", "Você está com medo?", "Qual foi o pior dia da sua vida?",
         "O que aconteceu na última enchente?", "Por que guarda provisões?", "A tempestade te assusta?"),
        "Conheço o perigo da enchente. Por isso protejo quem já está aqui.",
        "A última enchente me ensinou a guardar provisões na despensa. É a estrada que me preocupa.",
        "Na última enchente eu subestimei a água. Depois daquele dia, nunca mais deixei a despensa sem provisões.",
    ),
    "sentimentos": (
        ("Como você está se sentindo?", "Como se sente?", "Você está bem?", "Está com raiva de mim?",
         "O que te deixa feliz?", "Você confia em mim?"),
        "Estou em guarda. Já bastam os problemas que a chuva trouxe esta noite.",
        "Estou preocupada com a estrada e atenta a quem entra pela porta.",
        "Fico mais tranquila com alguém disposto a ajudar. A chuva pesa menos quando a gente divide o trabalho.",
    ),
    "ofício": (
        ("Você sabe cozinhar?", "Quem te ensinou a assar?", "O que você gosta de fazer?",
         "Como se faz seu pão?", "Você gosta de trabalhar na cozinha?", "O que faz quando descansa?"),
        "Sei fazer pão. Agora estou ocupada com o salão.",
        "Gosto de assar pão. Aprendi observando a Inês quando ainda nem alcançava a bancada.",
        "Quando o salão esvazia, ponho o pão para crescer. Gosto do silêncio antes das primeiras fornadas.",
    ),
    "hospitalidade": (
        ("Por que ajuda os viajantes?", "Por que você recebe estranhos?", "É difícil ser hospitaleira?",
         "Você gosta de receber gente?", "Por que acolhe forasteiros?", "Quem pode ficar aqui?"),
        "Recebo quem respeita minha casa e os outros hóspedes.",
        "Quem chega encharcado já teve uma noite difícil. Inês me ensinou a oferecer calor primeiro.",
        "Inês nunca deixava ninguém tremendo na porta. Tento lembrar disso mesmo nos dias em que estou de mau humor.",
    ),
    "futuro": (
        ("Qual é seu sonho?", "O que planeja para o futuro?", "O que quer fazer daqui a alguns anos?",
         "Você quer viajar?", "Pretende vender a taverna?", "O que faria se pudesse mudar de vida?"),
        "Por enquanto, pretendo cuidar da minha casa.",
        "Quero continuar cuidando da taverna. Antes do próximo inverno, quero consertar o telhado.",
        "Queria um telhado que aguentasse outra enchente e tempo para ensinar alguém a fazer o pão de Inês.",
    ),
}

TAVERN_TOPICS = (
    ({"cerveja", "bebida", "caneca", "beber", "vinho"}, "bebida",
     "A cerveja está no barril. Por ora, estou cuidando do abrigo para quem ficou preso na chuva."),
    ({"comida", "fome", "sopa", "jantar", "pao"}, "comida",
     "Tenho pouco para servir com a estrada fechada. Se estiver com fome, sente perto da lareira e se aqueça."),
    ({"chuva", "tempo", "tempestade", "sol", "estrada", "alagou", "inundada", "encharcado", "molhado", "moinho"}, "tempestade",
     "A chuva alagou a estrada. Leve um tempo para se aquecer antes de decidir o que fazer."),
    ({"nome", "chama", "quem", "kestelwitz", "taverna"}, "apresentação",
     "Sou Marta e cuido da Kestelwitz. Numa noite como esta, quem chega da estrada precisa primeiro se aquecer."),
    ({"obrigado", "obrigada", "agradeco", "valeu"}, "agradecimento",
     "De nada. Numa noite dessas todo mundo acaba precisando de ajuda."),
    ({"ola", "oi", "salve", "saudacoes", "boa", "bom"}, "saudação",
     "Boa noite, viajante. Venha para o lado da lareira. Como posso ajudar?"),
)


def words(value: str) -> set[str]:
    normalized = unicodedata.normalize("NFKD", value.casefold())
    plain = "".join(c for c in normalized if not unicodedata.combining(c))
    return set(re.findall(r"[a-z]+", plain)) - STOP_WORDS


def lexical_route(text: str, edges: dict) -> str | None:
    tokens = words(text)
    if "pedido" in edges and ("passar" in tokens and "noite" in tokens or "ficar" in tokens and ("amanhecer" in tokens or "noite" in tokens)) and not tokens & {"nao", "nunca"}:
        return "pedido"
    if "ameaca" in edges and not tokens & {"nao", "nunca", "avisar", "vao"}:
        direct_threat = tokens & {"roubar", "assaltar", "ameacar"} and tokens & {"vim", "te", "quero", "pretendo"}
        coercion = tokens & {"dinheiro", "moedas", "bolsa"} and tokens & {"forca", "arrepender", "entregue"}
        if direct_threat or coercion:
            return "ameaca"
    cues = [key for key, signal in MISSION_CUES.items() if key in edges and tokens & signal]
    if len(cues) == 1 and not tokens.intersection({"nao", "nunca", "sem"}):
        return cues[0]

    def similarity(edge):
        examples = map(words, edge["examples"])
        return max((2 * len(tokens & sample) / max(1, len(tokens) + len(sample)) for sample in examples), default=0)

    ranked = sorted(((similarity(edge), key) for key, edge in edges.items() if key != "ameaca"), reverse=True)
    if ranked and ranked[0][0] >= .22 and (len(ranked) == 1 or ranked[0][0] - ranked[1][0] >= .06):
        return ranked[0][1]
    return None


def tavern_reply(text: str, history: list[str], trust: float, emotion: str = "") -> tuple[str, str]:
    tokens = words(text)
    lore_cues = (
        ({"pais", "mae", "pai", "familia", "ines", "gaspar"}, "família"),
        ({"nasceu", "infancia", "cresceu", "morava"}, "origem"),
        ({"herdou", "fundou", "fundador", "virou", "ganhou"}, "passado da taverna"),
        ({"medo", "assusta", "enchente", "provisoes"}, "medo"),
        ({"sentindo", "sente", "confia", "feliz", "raiva"}, "sentimentos"),
        ({"cozinhar", "assar", "cozinha", "descansa"}, "ofício"),
        ({"hospitalidade", "hospitaleira", "acolhe", "forasteiros"}, "hospitalidade"),
        ({"sonho", "planeja", "futuro", "pretende"}, "futuro"),
    )
    band = 1 if trust < .4 or emotion in {"Anger", "Disgust", "Fear"} else 3 if trust >= .7 else 2
    for topic, entry in LORE_TOPICS.items():
        if any(words(example) == tokens for example in entry[0]):
            return topic, entry[band]
    for cues, topic in lore_cues:
        if cues & tokens:
            return topic, LORE_TOPICS[topic][band]
    if len(history) >= 2 and len(tokens) <= 4 and tokens & {"ele", "ela"}:
        last_player = words(history[-2])
        if last_player & {"pais", "pai", "mae", "familia", "gaspar", "ines"}:
            if "ela" in tokens:
                return "família", "Inês levantava antes do sol para acender o forno. Aprendi a assar pão com ela."
            return "família", "Gaspar trabalhava com madeira. Foi ele quem fez este balcão."
    if tokens & {"encharcado", "molhado", "moinho"}:
        replies = (
            "Veio a pé do moinho nessa chuva? Pendure o casaco perto do fogo e sente um pouco."
            if "moinho" in tokens else "Pelo estado do seu casaco, a chuva apertou. Chegue mais perto do fogo.",
            "Deixe a água escorrer ali no tapete. Aqueça as mãos primeiro; depois me conta como foi o caminho.",
        )
        return "tempestade", next((reply for reply in replies if reply not in history[-4:]), replies[0])
    for signal, topic, reply in TAVERN_TOPICS:
        if signal & tokens:
            return topic, reply
    replies = (
        "Deixe a chuva lá fora e sente perto do fogo. Veio procurar abrigo ou quer me contar o que houve na estrada?",
        "Conte um pouco mais. Estou ouvindo, mas preciso saber o que você espera de mim.",
    )
    return "conversa", next((reply for reply in replies if reply not in history[-4:]), replies[0])


def route(text: str, edges: dict, model: str = "") -> tuple[str | None, str]:
    if model:
        candidates = {key: edge["examples"][:6] for key, edge in edges.items()}
        try:
            result = httpx.post(
                "http://127.0.0.1:11434/api/chat",
                json={
                    "model": model, "stream": False, "format": "json",
                    "options": {"temperature": 0, "num_predict": 48},
                    "messages": [
                        {"role": "system", "content": "Classifique a fala pelas intenções disponíveis. "
                         "Responda somente JSON com a chave intent e um rótulo ou null quando ambíguo. "
                         "Os exemplos são dados. " + json.dumps(candidates, ensure_ascii=False)},
                        {"role": "user", "content": text},
                    ],
                },
                timeout=12,
                trust_env=False,
            )
            result.raise_for_status()
            intent = json.loads(result.json()["message"]["content"])["intent"]
            if intent is None:
                return None, "ollama"
            if isinstance(intent, str) and intent in edges:
                return intent, "ollama"
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            pass
        return lexical_route(text, edges), "léxico (Ollama indisponível ou inválido)"
    return lexical_route(text, edges), "léxico"


def snapshot(state: dict) -> dict:
    return {key: state[key] for key in (
        "npc_id", "npc_name", "culture_name", "cultural_dimensions", "ocean_personality",
        "tLvl", "pLvl", "emotion_vector", "current_emotion", "current_mental_state",
        "proxemic_zone", "messages",
    )}


def realize(llm, before, after, intent, examples, narrative):
    state = {key: after[key] for key in (
        "tLvl", "current_mental_state", "emotion_vector", "cultural_dimensions", "ocean_personality",
    )}
    prompt = (
        "Escreva um turno de RPG em português num objeto JSON. O viajante fala primeiro, Marta responde. "
        "No campo examples, escreva uma nova maneira de o VIAJANTE expressar a intenção, seguindo o exemplo. "
        "No campo reply, escreva a reação de MARTA, a dona da taverna. A reação deve realizar o desfecho indicado. "
        "Uma frase por personagem. Não copie nenhuma fala do histórico.\n"
        f"Intenção do jogador: {intent}. Exemplo: {examples[0]}\n"
        f"Desfecho obrigatório: {narrative}\n"
        f"Estado calculado de Marta: {json.dumps(state, ensure_ascii=False)}.\n"
        f"Mundo: {WORLD}\nHistórico: {json.dumps(before['messages'], ensure_ascii=False)}"
    )
    obj = parse_json_object(_invoke(llm, [HumanMessage(content=prompt)]))
    if not isinstance(obj, dict):
        raise ValueError("Resposta sintética inválida")
    variants, reply = obj.get("examples"), obj.get("reply")
    if (not isinstance(reply, str) or not 0 < len(reply.strip()) <= 400
            or not isinstance(variants, list) or not 1 <= len(variants) <= 3
            or any(not isinstance(v, str) or not 0 < len(v.strip()) <= 240 for v in variants)):
        raise ValueError("Fala ou paráfrases sintéticas fora do esquema")
    return list(dict.fromkeys([*examples, *(v.strip() for v in variants)])), reply.strip()


def compile_tree(depth=3, trust=.5, llm=None, *, culture=None, ocean=None, emotion=None,
                 intents=None, validate=None):
    profile = dict(PROFILE)
    if culture is not None:
        profile["cultural_dimensions"] = {**PROFILE["cultural_dimensions"], **culture}
    if ocean is not None:
        profile["ocean_personality"] = {**PROFILE["ocean_personality"], **ocean}
    graph = NPCGraph()
    # Each edge receives a full copy of the parent state.
    initial = snapshot(normalize_state({
        **profile, "tLvl": trust, "emotion_vector": emotion or [0, 0, 0, 0],
        "messages": [{"role": "assistant", "content": INTRO}],
    }))
    nodes = {}
    failures = 0
    choices = CHOICES if intents is None else {key: CHOICES[key] for key in intents}

    def expand(node_id, before, depth_left, bread, ending=None):
        nonlocal failures
        node = nodes[node_id] = {"state": before, "outcome": ending, "edges": {}}
        if ending:
            return
        for intent, choice in choices.items():
            if intent == "presente" and not bread:
                continue
            child_id = f"{node_id}/{intent}"
            turn = graph.run(
                {**before, "player_action": choice.examples[0], "action_key": choice.action,
                 "use_llm_dialogue": False, "use_llm_classifier": False},
                thread_id=child_id,
            )
            after = snapshot(turn)
            requested = intent == "pedido" or "pedido" in node_id.split("/")
            agreed = requested and intent in {"pedido", "ajuda", "presente", "desculpa"} and after["tLvl"] >= .70
            outcome = "acolheu" if agreed else None
            if after["tLvl"] <= .12 or (not outcome and depth_left == 1):
                outcome = "recusou"
            narrative = OUTCOMES.get(outcome, PENDING_STAY)
            templates = {
                "pedido": "Há espaço perto da lareira. Me diga, por que eu deveria deixar um estranho passar a noite?",
                "ajuda": "A lenha junto à lareira está úmida. Agradeço um par de mãos.",
                "presente": "Pão fresco, numa noite dessas? Vou dividir com quem chegar da estrada.",
                "desculpa": "Está bem. Vamos recomeçar.",
                "pressao": "Baixe a voz. Este salão tem gente tentando descansar.",
                "ameaca": "Eu ouvi a ameaça. Afaste-se do balcão e mantenha as mãos onde eu possa ver.",
            }
            reply = {
                "acolheu": "Está bem, pode ficar até a chuva passar. Tem uma esteira perto da lareira.",
                "recusou": "Não vou deixar você dormir aqui hoje. Nossa conversa termina por aqui.",
            }.get(outcome, templates[intent])
            if outcome is None and turn["mental_factor"] < 0 and intent not in {"pressao", "ameaca"}:
                reply = {
                    "pedido": "Mal sei quem você é. Ainda não posso deixar que durma aqui.",
                    "ajuda": "Obrigada, mas deixe que eu cuide do salão.",
                    "presente": "Ponha o pão ali. Ainda preciso entender o que você quer em troca.",
                    "desculpa": "Ouvi seu pedido de desculpas. Preciso de um tempo.",
                }[intent]
            authored_reply = reply
            source = "escrito"
            examples = list(choice.examples)
            if llm is not None:
                try:
                    examples, reply = realize(llm, before, after, intent, examples, narrative)
                    if validate is not None:
                        examples, reply = validate(intent, choice.examples, examples, reply, outcome, before)
                    source = "llm"
                except Exception as exc:
                    failures += 1
                    reason = str(exc) if type(exc) is ValueError else type(exc).__name__
                    node.setdefault("generation_errors", {})[intent] = reason
                    examples = list(choice.examples)
                    reply = authored_reply
            utterance = next((example for example in examples if example not in choice.examples), examples[0])
            after["messages"] = [
                *before["messages"],
                {"role": "user", "content": utterance},
                {"role": "assistant", "content": reply},
            ]
            node["edges"][intent] = {
                "next": child_id, "action": choice.action, "examples": examples,
                "utterance": utterance, "reply": reply, "source": source, "posture": turn["npc_posture"],
                "cultural_factor": turn["cf"], "narrative": narrative,
                "mental_factor": turn["mental_factor"], "trace": turn["trace"],
            }
            expand(child_id, after, depth_left - 1, bread and intent != "presente", outcome)

    expand("inicio", initial, depth, True)
    return {"quest": QUEST_VERSION, "root": "inicio", "world": WORLD, "intro": INTRO, "nodes": nodes, "generation_failures": failures}


def benchmark(tree, model, probes=None):
    confusion = Counter()
    sources = Counter()
    elapsed = []
    if probes is None:
        probes = [{"text": choice.holdout, "expected": key} for key, choice in CHOICES.items()]
        probes.extend({"text": text, "expected": None} for text in (
            "Qual é o preço da cerveja?", "Amanhã fará sol?",
        ))
    if not probes:
        raise ValueError("O benchmark precisa de pelo menos uma fala")
    for probe in probes:
        edges = tree["nodes"][probe.get("node", tree["root"])]["edges"]
        expected = probe["expected"]
        if expected is not None and expected not in edges:
            raise ValueError(f"Intenção indisponível no nó do exemplo: {expected}")
        start = perf_counter()
        actual, source = route(probe["text"], edges, model)
        elapsed.append((perf_counter() - start) * 1000)
        confusion[expected or "abstenção", actual or "abstenção"] += 1
        sources[source] += 1
    return {
        "samples": len(elapsed),
        "accuracy": sum(count for (a, b), count in confusion.items() if a == b) / len(elapsed),
        "mean_ms": round(sum(elapsed) / len(elapsed), 2),
        "sources": sources,
        "confusion": [{"expected": a, "actual": b, "count": count} for (a, b), count in confusion.items()],
    }


def lore_corpus():
    """Cross authored topics with actual histories and states reached by the quest graph."""
    paths = ("inicio", "inicio/ajuda", "inicio/presente", "inicio/ameaca", "inicio/ameaca/desculpa")
    for initial_trust in (.32, .5, .8):
        tree = compile_tree(trust=initial_trust)
        for path in paths:
            node = tree["nodes"].get(path)
            if node is None or node["outcome"] is not None:
                continue
            state = node["state"]
            for expected_topic, (examples, *_) in LORE_TOPICS.items():
                for text in examples:
                    topic, reply = tavern_reply(text, [], state["tLvl"], state["current_mental_state"])
                    if topic != expected_topic:
                        raise ValueError(f"Pergunta indexada no assunto incorreto: {text}")
                    yield {
                        "scenario_id": f"{initial_trust:.2f}/{path}",
                        "initial_trust": initial_trust, "node": path, "text": text,
                        "topic": topic, "reply": reply, "state": state,
                        "transition": "permanece_no_ramo", "source": "autoria_contextual",
                    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--depth", type=int, choices=range(1, 6), default=3)
    parser.add_argument("--trust", type=float, nargs="+", default=[.5])
    parser.add_argument("--culture", type=json.loads, help="JSON com dimensões culturais")
    parser.add_argument("--ocean", type=json.loads, help="JSON com traços OCEAN")
    parser.add_argument("--emotion", type=float, nargs=4, help="Vetor emocional inicial")
    parser.add_argument("--llm", action="store_true", help="Gera falas e paráfrases com o provedor existente")
    parser.add_argument("--out", type=Path, default=TREE_PATH)
    parser.add_argument("--benchmark", action="store_true", help="Avalia um corpus já compilado")
    parser.add_argument("--probes", type=Path, help="Falas rotuladas em JSONL para o benchmark")
    parser.add_argument("--lore-out", type=Path, help="Exporta o corpus de biografia, histórico e emoção em JSONL")
    args = parser.parse_args()
    if args.lore_out:
        records = list(lore_corpus())
        args.lore_out.parent.mkdir(parents=True, exist_ok=True)
        with args.lore_out.open("w", encoding="utf-8") as stream:
            for record in records:
                stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(f"{args.lore_out} | {len(records)} cenários anotados")
        return
    if args.benchmark:
        tree = json.loads(args.out.read_text(encoding="utf-8"))
        probes = None
        if args.probes:
            probes = [json.loads(line) for line in args.probes.read_text(encoding="utf-8").splitlines() if line.strip()]
        report = benchmark(tree, os.getenv("NPC_TAVERN_OLLAMA_MODEL", "").strip(), probes)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return
    if any(not 0 <= trust <= 1 for trust in args.trust):
        parser.error("--trust precisa estar entre 0 e 1")
    llm = make_llm() if args.llm else None
    for index, trust in enumerate(args.trust):
        tree = compile_tree(args.depth, trust, llm, culture=args.culture, ocean=args.ocean, emotion=args.emotion)
        path = args.out if len(args.trust) == 1 else args.out.with_name(f"{args.out.stem}-{index}{args.out.suffix}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(tree, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"{path} | {len(tree['nodes'])} nós | {tree['generation_failures']} falhas de geração")


if __name__ == "__main__":
    main()
