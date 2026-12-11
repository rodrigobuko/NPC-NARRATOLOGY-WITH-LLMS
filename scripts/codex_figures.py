"""Generate paper figures and the corresponding tidy CSV/JSON data."""
import csv
from collections import Counter, defaultdict
import json
from pathlib import Path
from random import Random
from statistics import mean, median, quantiles

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path("entregaveis/experimento-codex-offline")
FIG = ROOT / "graficos"
FIG.mkdir(exist_ok=True)
plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})


def read(file):
    return json.loads((ROOT / file).read_text())


def tidy(name, rows, fields=None):
    (FIG / f"{name}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")
    if not rows:
        return
    with (FIG / f"{name}.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields or list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def save(name, fig):
    fig.tight_layout()
    for ext in ("png", "svg"):
        fig.savefig(FIG / f"{name}.{ext}", dpi=170)
    svg = FIG / f"{name}.svg"
    svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")
    plt.close(fig)


def bars(name, title, rows, y):
    tidy(name, rows)
    fig, ax = plt.subplots(figsize=(max(7.5, len(rows) * .83), 4.7))
    vals = [r["valor"] for r in rows]
    rectangles = ax.bar(range(len(rows)), [v if v is not None else 0 for v in vals], color="#3e7472")
    for rect, r in zip(rectangles, rows):
        value = r["valor"]
        ax.annotate(r.get("rotulo", "indisponível" if value is None else f"{value:.3g}"),
                    (rect.get_x() + rect.get_width() / 2, rect.get_height()), xytext=(0, 5),
                    textcoords="offset points", ha="center", fontsize=9)
    ax.set(title=title, ylabel=y)
    ax.set_xticks(range(len(rows)), [r["condicao"] for r in rows], rotation=21, ha="right")
    ax.margins(y=.22)
    save(name, fig)


def item(condition, value, n, label=None):
    return {"condicao": condition, "valor": value, "n": n,
            "rotulo": label if label is not None else ("indisponível" if value is None else f"{value:.3g}")}


corpus = [json.loads(line) for line in (ROOT / "corpus.jsonl").read_text().splitlines()]
paired = [r for r in corpus if r["profile"].startswith("pareado")]
accepted = sum(r["origin"] == "codex_offline" for r in paired)
historic = json.loads((ROOT.parent / "experimento-arvore-llm/resumo.json").read_text())
old_n = sum(r["arestas"] for r in historic)
old_npc = sum(r["llm"] for r in historic)
bars("01_comparacao_offline", "Arestas pareadas com fala de Marta aproveitada\nQwen histórico em uma chamada · Codex em fases",
     [item("Qwen 1,5B histórico", old_npc, old_n, f"{old_npc}/{old_n}"),
      item("Codex na sessão", accepted, len(paired), f"{accepted}/{len(paired)}")], "Falas aproveitadas")
bars("02_pares", "Pares novos sob verificação automática · 21 arestas por método",
     [item("Qwen aceitos", 0, old_n, "0/21"), item("Qwen rejeitados", 21, old_n, "21/21"),
      item("Codex aceitos", accepted, len(paired), f"{accepted}/21"),
      item("Codex rejeitados", len(paired) - accepted, len(paired), f"{len(paired)-accepted}/21")], "Pares")
bars("03_marta", "Marta · falas geradas e aproveitadas no piloto pareado",
     [item("Qwen: tentadas", old_n, old_n, "21 tentativas"), item("Qwen: aproveitadas", old_npc, old_n, f"{old_npc}/21"),
      item("Codex: redigidas", len(paired), len(paired), "21 redigidas"),
      item("Codex: aproveitadas", accepted, len(paired), f"{accepted}/21")], "Falas ou tentativas")
variants = defaultdict(set)
passing = defaultdict(set)
for r in corpus:
    variants[r["intent"]].update(r["variants"])
    passing[r["intent"]].update(r["lexical_passing"])
bars("04_variantes", "Codex offline · formulações únicas por rótulo, com passagem lexical",
     [item(k, len(v), len(v), f"{len(v)} ({len(passing[k])} léx.)") for k, v in variants.items()], "Formulações distintas")
dist = Counter((r["profile"], r["after"]["current_mental_state"]) for r in corpus)
dist_rows = [{"condicao": k, "estado": label, "valor": n} for (k, label), n in sorted(dist.items())]
tidy("05_estados", dist_rows)
fig, ax = plt.subplots(figsize=(9, 5))
profiles = sorted({r["profile"] for r in corpus})
bottom = [0] * len(profiles)
for label in sorted({key[1] for key in dist}):
    values = [dist[(profile, label)] for profile in profiles]
    ax.bar(profiles, values, bottom=bottom, label=label)
    bottom = [a + b for a, b in zip(bottom, values)]
ax.legend()
ax.set(title=f"Estados mentais após transição · Codex e LangGraph (n={len(corpus)})", ylabel="Transições")
save("05_estados", fig)

selected = {
    "pedido e ajuda": ("expansao", "inicio/pedido/ajuda"),
    "pressão e retratação": ("expansao", "inicio/pressao/desculpa/pedido"),
    "ameaça repetida": ("expansao", "inicio/ameaca/ameaca"),
}
table = {(r["profile"], r["child"]): r for r in corpus}
trust_rows = []
fig, ax = plt.subplots(figsize=(8, 4.7))
for label, (profile, path) in selected.items():
    parts = path.split("/")
    data = [table[profile, "/".join(parts[:i])] for i in range(2, len(parts) + 1)]
    ys = [data[0]["before"]["tLvl"], *[r["after"]["tLvl"] for r in data]]
    ax.plot(range(len(ys)), ys, "-o", label=label)
    trust_rows.extend({"trajetoria": label, "turno": i, "confianca": y} for i, y in enumerate(ys))
tidy("06_confianca", trust_rows)
ax.legend()
ax.set(title="Confiança por turno · Codex offline / LangGraph (3 trajetórias)", xlabel="Turno", ylabel="Confiança", ylim=(0, 1))
save("06_confianca", fig)

controls = [r for r in corpus if r["profile"] in {"controle", "cultura", "ocean"}]
bars("07_perfis", "Mesma ação, um parâmetro alterado · Codex / LangGraph (n=6)",
     [item(r["profile"] + " · " + r["intent"], r["after"]["tLvl"], 1,
           f'{r["after"]["tLvl"]:.2f} {r["after"]["current_mental_state"]}') for r in controls], "Confiança posterior")
depth = Counter((r["profile"], r["child"].count("/")) for r in corpus)
bars("08_profundidade", f"Codex offline · nós por profundidade ({len(corpus)} arestas, 6 raízes)",
     [item(f"{name} d{d}", value, value) for (name, d), value in sorted(depth.items())], "Nós novos (= arestas)")
routers = [read(f"roteador-{key}.json") for key in ("lexical", "qwen05", "qwen15")]
bars("09_acuracia", "Acurácia nas mesmas 216 sondas sintéticas inéditas (Codex)",
     [item(r["model"], r["metrics"]["accuracy"], r["metrics"]["n"],
           f'{round(r["metrics"]["accuracy"]*r["metrics"]["n"])}/{r["metrics"]["n"]}') for r in routers], "Acurácia")
for r in routers:
    matrix = r["metrics"]["confusion"]
    labels = list(matrix)
    grid = [[matrix[a][b] for b in labels] for a in labels]
    name = "10_confusao_" + r["model"]
    tidy(name, [{"esperado": a, "previsto": b, "valor": matrix[a][b]} for a in labels for b in labels])
    fig, ax = plt.subplots(figsize=(8, 6.4))
    ax.imshow(grid, cmap="GnBu")
    for i, row in enumerate(grid):
        for j, val in enumerate(row):
            ax.text(j, i, val, ha="center", va="center", color="black")
    ax.set(title=f'Matriz de confusão · {r["model"]} (n={r["metrics"]["n"]})',
           xlabel="Previsão", ylabel="Rótulo esperado")
    ax.set_xticks(range(len(labels)), labels, rotation=35, ha="right")
    ax.set_yticks(range(len(labels)), labels)
    save(name, fig)

runtime = [r for r in read("desempenho.json") if "state" in r]
runtime_summary = {}
comparisons = {}
for mode in ("live", "tree", "qwen"):
    rows = [r for r in runtime if r["mode"] == mode]
    comparisons[mode] = rows
    times = [r["http_ms"] for r in rows]
    runtime_summary[mode] = {"n": len(rows), "mean_ms": mean(times), "median_ms": median(times),
                             "p95_ms": quantiles(times, n=20, method="inclusive")[18],
                             **{k: sum(r["state"]["telemetry"][k] for r in rows)
                                for k in ("classification_calls", "generation_calls")},
                             "fallbacks": sum(r["state"]["source"] == "fallback_arvore" for r in rows),
                             "turn_sources": dict(Counter(r["state"]["source"] for r in rows)),
                             "tokens": {k: sum(v for r in rows for kind in ("generation_usage", "classification_usage")
                                               if isinstance(v := r["state"]["telemetry"][kind].get(k), int))
                                        for k in ("prompt_tokens", "completion_tokens")}}
(ROOT / "resumo-desempenho.json").write_text(json.dumps(runtime_summary, indent=2) + "\n")
bars("11_latencia", "Mediana HTTP por turno · corpus Codex / Qwen1,5B quando ativo",
     [item(k, s["median_ms"], s["n"], f'{s["median_ms"]:.1f} ms (n={s["n"]})') for k, s in runtime_summary.items()], "milissegundos")
bars("12_tokens_jogo", "Tokens totais da execução · corpus Codex / Qwen1,5B",
     [item(k + " " + label, s["tokens"][key], s["n"], f'{s["tokens"][key]} (n={s["n"]})')
      for k, s in runtime_summary.items() for key, label in (("prompt_tokens", "entrada"), ("completion_tokens", "saída"))], "tokens")
bars("13_custo_inicial", "Custo inicial · tokens observados na compilação pareada",
     [item("Qwen 1,5B histórico", sum(r["total_tokens"] for r in historic), old_n, "13.578 (n=21)"),
      item("Codex na sessão", None, len(paired), "indisponível (n=21)")], "tokens")
reasons = Counter(r["validation"]["reason"] for r in corpus if r["validation"]["reason"])
historic_reasons = Counter()
for condition in ("incerta", "confiante"):
    a = json.loads((ROOT.parent / "experimento-arvore-llm" / f"auditoria-{condition}.json").read_text())
    historic_reasons.update(r["generation_error"] for r in a["records"] if r["generation_error"])
bars("14_rejeicoes", "Motivos registrados · Qwen histórico n=21; Codex n=46",
     [item("Qwen: " + k, v, old_n) for k, v in historic_reasons.items()] +
     [item("Codex: " + k, v, len(corpus)) for k, v in reasons.items()], "Rejeições")

# Kept apart; do not distribute the mapping with the review packet.
groups = defaultdict(list)
for r in runtime:
    groups[(r["scenario"], r["mode"])].append({"viajante": r["text"], "marta": r["state"]["reply"]})
blind = [(scenario, mode, turns) for (scenario, mode), turns in groups.items()]
Random(42).shuffle(blind)
(ROOT / "avaliacao-cega.json").write_text(json.dumps(
    [{"id": f"C{i:02d}", "turnos": turns} for i, (_, _, turns) in enumerate(blind, 1)],
    ensure_ascii=False, indent=2) + "\n")
(ROOT / "chave-avaliacao-cega.json").write_text(json.dumps(
    [{"id": f"C{i:02d}", "scenario": scenario, "mode": mode} for i, (scenario, mode, _) in enumerate(blind, 1)],
    ensure_ascii=False, indent=2) + "\n")
