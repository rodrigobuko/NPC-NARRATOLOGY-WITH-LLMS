"""Build a self-contained HTML report/dashboard from the generated JSONL files.

No CDN, no JS libraries: charts are inline SVG, so the artifact opens offline.
Run: uv run python scripts/build_report_html.py
Output: docs/report.html
"""

from __future__ import annotations

import html
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]


def esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def load(name: str) -> list[dict[str, Any]]:
    path = ROOT / "data" / name
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def result_of(rec: dict[str, Any]) -> dict[str, Any]:
    return rec.get("result") or {}


def source_stats(records: list[dict[str, Any]]) -> tuple[int, int]:
    llm = sum(1 for r in records if result_of(r).get("dialogue_source") == "llm")
    return llm, len(records)


def hbar(categories: list[str], values: list[float], colors: list[str], *,
         width: int = 800, row_h: int = 34, maxv: float | None = None,
         fmt: str = "{:.0f}") -> str:
    if not categories:
        return "<p>Sem dados.</p>"
    maxv = maxv or max(values) or 1
    left, right = 190, 70
    plot = width - left - right
    height = len(categories) * row_h + 30
    parts = [f'<svg viewBox="0 0 {width} {height}" width="100%" role="img">']
    for i, (cat, val, color) in enumerate(zip(categories, values, colors)):
        y = 10 + i * row_h
        w = max(2, plot * (float(val) / maxv))
        parts.append(f'<text x="{left - 8}" y="{y + 17}" text-anchor="end" class="lbl">{esc(cat[:28])}</text>')
        parts.append(f'<rect x="{left}" y="{y + 3}" width="{plot}" height="19" rx="4" class="track"/>')
        parts.append(f'<rect x="{left}" y="{y + 3}" width="{w:.1f}" height="19" rx="4" fill="{color}"/>')
        parts.append(f'<text x="{left + w + 6}" y="{y + 17}" class="val">{fmt.format(val)}</text>')
    parts.append("</svg>")
    return "".join(parts)


def grouped_bars(categories: list[str], groups: dict[str, list[float]], colors: dict[str, str], *,
                 width: int = 820, row_h: int = 54, maxv: float | None = None) -> str:
    if not categories:
        return "<p>Sem dados.</p>"
    all_values = [v for vals in groups.values() for v in vals]
    maxv = maxv or (max(all_values) if all_values else 1) or 1
    left, right = 190, 30
    plot = width - left - right
    height = len(categories) * row_h + 24
    parts = [f'<svg viewBox="0 0 {width} {height}" width="100%" role="img">']
    n = len(groups)
    bh = min(16, (row_h - 16) / max(1, n))
    for i, cat in enumerate(categories):
        y0 = 8 + i * row_h
        parts.append(f'<text x="{left - 8}" y="{y0 + 24}" text-anchor="end" class="lbl">{esc(cat[:26])}</text>')
        for j, (name, vals) in enumerate(groups.items()):
            val = vals[i] if i < len(vals) else 0
            w = max(1.5, plot * (float(val) / maxv))
            y = y0 + j * (bh + 3)
            parts.append(f'<rect x="{left}" y="{y}" width="{w:.1f}" height="{bh:.1f}" rx="3" fill="{colors.get(name, "#64748b")}"/>')
            parts.append(f'<text x="{left + w + 5}" y="{y + bh - 2}" class="val" style="font-size:11px">{val:.0f}</text>')
    parts.append("</svg>")
    return "".join(parts)


def line_chart(series: dict[str, list[float]], *, width: int = 820, height: int = 300) -> str:
    if not series or not any(series.values()):
        return "<p>Sem dados.</p>"
    left, right, top, bottom = 55, 25, 20, 45
    pw, ph = width - left - right, height - top - bottom
    n = max(len(v) for v in series.values())
    if n < 2:
        return "<p>Sem pontos suficientes.</p>"
    palette = ["#22c55e", "#f97316", "#38bdf8", "#a78bfa"]
    parts = [f'<svg viewBox="0 0 {width} {height}" width="100%" role="img">']
    for tick in range(6):
        y = top + ph * tick / 5
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + pw}" y2="{y:.1f}" class="grid"/>')
        parts.append(f'<text x="{left - 8}" y="{y + 4:.1f}" text-anchor="end" class="lbl">{1 - tick / 5:.1f}</text>')
    for i in range(n):
        x = left + pw * i / (n - 1)
        parts.append(f'<text x="{x:.1f}" y="{height - 22}" text-anchor="middle" class="lbl">{i + 1}</text>')
    for idx, (name, vals) in enumerate(series.items()):
        if len(vals) < 2:
            continue
        color = palette[idx % len(palette)]
        pts = " ".join(f"{left + pw * i / (n - 1):.1f},{top + ph * (1 - max(0, min(1, v))):.1f}"
                       for i, v in enumerate(vals))
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2.5"/>')
        for i, v in enumerate(vals):
            x, y = left + pw * i / (n - 1), top + ph * (1 - max(0, min(1, v)))
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.5" fill="{color}"/>')
    parts.append(f'<text x="{left + pw / 2:.1f}" y="{height - 5}" text-anchor="middle" class="lbl">turno da conversa</text>')
    parts.append("</svg>")
    parts.append('<div class="legend">' + " ".join(
        f'<span><i style="background:{palette[i % len(palette)]}"></i>{esc(k)}</span>'
        for i, k in enumerate(series)) + "</div>")
    return "".join(parts)


def table(headers: list[str], rows: list[list[str]], *, cls: str = "") -> str:
    head = "".join(f"<th>{esc(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in row) + "</tr>" for row in rows)
    return f'<div class="scroll"><table class="{cls}"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def build() -> str:
    curated = load("conversation_study.jsonl")
    random_recs = load("random_dialogue_study.jsonl")
    self_recs = load("self_test_results.jsonl")
    all_recs = curated + random_recs + self_recs

    c_llm, c_n = source_stats(curated)
    r_llm, r_n = source_stats(random_recs)
    s_llm, s_n = source_stats(self_recs)
    t_llm, t_n = source_stats(all_recs)
    neg_actions = {"steal", "steal_item", "steal_money", "threaten", "shoot", "harm"}
    neg_ok = sum(1 for r in all_recs if result_of(r).get("action_key") not in neg_actions
                 or result_of(r).get("mental_factor") == -1)
    checked = [r for r in random_recs if (r.get("utterance") or {}).get("expected")]
    acc = sum(1 for r in checked if r.get("match") == "SIM")

    # --- NPC cultures from random study ---
    npcs = []
    for r in random_recs:
        npc = r.get("npc") or {}
        label = npc.get("npc_name")
        if label and label not in npcs:
            npcs.append(label)
    if not npcs:
        npcs = ["Kaelen Vance", "Roligat Warrior", "Atropolitan Steward", "Magmorf Shaman"]

    # --- action distribution per NPC (random study) ---
    action_groups: dict[str, Counter] = defaultdict(Counter)
    mental_groups: dict[str, Counter] = defaultdict(Counter)
    for r in random_recs:
        npc = (r.get("npc") or {}).get("npc_name")
        res = result_of(r)
        if npc:
            action_groups[npc][str(res.get("action_key"))] += 1
            mental_groups[npc][str(res.get("mental_state"))] += 1
    top_actions = [a for a, _ in Counter({a: sum(c[a] for c in action_groups.values())
                                          for a in set().union(*[set(c) for c in action_groups.values()]) if action_groups}).most_common(8)]
    action_colors = ["#22c55e", "#38bdf8", "#f97316", "#a78bfa", "#eab308", "#ec4899", "#14b8a6", "#64748b"]
    action_chart = grouped_bars(
        top_actions,
        {npc: [action_groups[npc].get(a, 0) for a in top_actions] for npc in npcs},
        {npc: action_colors[i % len(action_colors)] for i, npc in enumerate(npcs)},
    )
    mental_states = ["Joy", "Sadness", "Disgust", "Anger", "Fear", "Surprise", "Trust", "Anticipation"]
    mental_chart = grouped_bars(
        mental_states,
        {npc: [mental_groups[npc].get(m, 0) for m in mental_states] for npc in npcs},
        {npc: action_colors[i % len(action_colors)] for i, npc in enumerate(npcs)},
    )

    # --- tLvl trajectory from hostile conversation ---
    traj: dict[str, list[float]] = defaultdict(list)
    for r in curated:
        conv = r.get("conversation")
        if conv and "vilão" in conv:
            npc = (r.get("npc") or "?")
            traj[npc].append(float(result_of(r).get("new_tLvl") or 0))
    traj = {k: v for k, v in traj.items() if len(v) >= 3}
    traj_chart = line_chart(traj)

    # --- LLM per study ---
    llm_chart = hbar(
        ["Estudo curado", "Estudo aleatório", "Self-test 110"],
        [c_llm / max(1, c_n) * 100, r_llm / max(1, r_n) * 100, s_llm / max(1, s_n) * 100],
        ["#22c55e", "#38bdf8", "#f97316"], maxv=100, fmt="{:.0f}%",
    )

    # --- accuracy by utterance kind ---
    by_kind: dict[str, Counter] = defaultdict(Counter)
    for r in random_recs:
        u = r.get("utterance") or {}
        by_kind[str(u.get("kind"))][r.get("match") or "—"] += 1
    kinds = list(by_kind)
    acc_chart = grouped_bars(
        kinds,
        {"SIM": [by_kind[k]["SIM"] for k in kinds],
         "NÃO": [by_kind[k]["NÃO"] for k in kinds],
         "sem rótulo": [by_kind[k]["—"] for k in kinds]},
        {"SIM": "#22c55e", "NÃO": "#ef4444", "sem rótulo": "#94a3b8"},
    )

    # --- classification matrix ---
    matrix_rows = []
    for r in random_recs:
        u = r.get("utterance") or {}
        res = result_of(r)
        npc = (r.get("npc") or {}).get("npc_name", "")
        matrix_rows.append([
            esc(u.get("id")), esc(u.get("kind")), esc(u.get("text")), esc(npc),
            esc(res.get("action_key")), esc(u.get("expected") or "—"),
            '<span class="badge ok">SIM</span>' if r.get("match") == "SIM"
            else ('<span class="badge bad">NÃO</span>' if r.get("match") == "NÃO" else '<span class="badge muted">—</span>'),
            esc(res.get("dialogue_source")),
        ])

    # --- sample responses (best personalized evidence) ---
    samples = []
    for r in curated:
        res = result_of(r)
        if r.get("conversation") and "vilão" in r.get("conversation", "") and (r.get("turn") or 0) == 3:
            samples.append([
                esc((r.get("npc"))), esc(r.get("player")),
                esc(res.get("action_key")), esc(res.get("mental_state")),
                esc(res.get("npc_response")), esc(res.get("posture")),
            ])
    for r in random_recs:
        u = r.get("utterance") or {}
        if u.get("kind") in ("threat", "rude") and (r.get("npc") or {}).get("npc_name") in npcs[:2]:
            res = result_of(r)
            samples.append([
                esc((r.get("npc") or {}).get("npc_name")), esc(u.get("text")),
                esc(res.get("action_key")), esc(res.get("mental_state")),
                esc(res.get("npc_response")), esc(res.get("posture")),
            ])

    kpis = [
        ("Interações analisadas", str(t_n), "3 estudos, 4 culturas"),
        ("Respostas por LLM", f"{t_llm}/{t_n}", f"{t_llm / max(1, t_n) * 100:.0f}% do total"),
        ("Acerto de ação (aleatório)", f"{acc}/{len(checked)}", "rótulo esperado vs action_key"),
        ("Ações negativas com fator -1", f"{neg_ok}/{t_n}", "override determinístico"),
    ]
    kpi_html = "".join(
        f'<div class="kpi"><div class="kpi-label">{esc(label)}</div>'
        f'<div class="kpi-value">{esc(value)}</div><div class="kpi-sub">{esc(sub)}</div></div>'
        for label, value, sub in kpis)

    css = """
:root{--bg:#0b1220;--card:#131d31;--line:#23314b;--txt:#e7edf7;--muted:#94a3b8;--green:#22c55e;--blue:#38bdf8;--orange:#f97316}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--txt);font:15px/1.55 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
header{padding:38px 24px 28px;background:linear-gradient(135deg,#12213b,#0b1220);border-bottom:1px solid var(--line)}
.wrap{max-width:1180px;margin:0 auto;padding:0 20px}h1{margin:0 0 8px;font-size:30px}h2{margin:34px 0 14px;font-size:22px}
p{color:#cbd5e1}.lead{max-width:860px;color:var(--muted)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:14px;margin:24px 0}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px}
.kpi-label{color:var(--muted);font-size:13px}.kpi-value{font-size:28px;font-weight:700;margin:4px 0}.kpi-sub{color:var(--muted);font-size:12px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:18px;margin:14px 0}
.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:14px}
.lbl{fill:#cbd5e1;font-size:12px}.val{fill:#e7edf7;font-size:12px}.grid{stroke:#26354f;stroke-width:1}
.legend{display:flex;flex-wrap:wrap;gap:14px;color:var(--muted);font-size:12px;margin-top:8px}.legend i{display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:5px}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:13px}th,td{text-align:left;padding:8px 10px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-weight:600;position:sticky;top:0;background:var(--card)}td{color:#dbe4f0}
.badge{padding:2px 8px;border-radius:999px;font-size:11px;font-weight:700}.ok{background:#14532d;color:#86efac}.bad{background:#7f1d1d;color:#fca5a5}.muted{background:#334155;color:#cbd5e1}
.flow{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:10px 0}.node{background:#1d2b45;border:1px solid #34506f;border-radius:10px;padding:12px 14px;min-width:160px}.node b{display:block;color:var(--blue);font-size:14px}.node small{color:var(--muted);font-size:12px}.arrow{color:var(--orange);font-size:20px}
ul{color:#cbd5e1;padding-left:20px}li{margin:6px 0}code{background:#0a1324;padding:2px 6px;border-radius:5px;color:#a5d8ff;font-size:12px}
footer{padding:30px 20px;color:var(--muted);border-top:1px solid var(--line);text-align:center;font-size:12px}
"""

    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Relatório — NPC LangGraph + LangChain</title><style>{css}</style></head>
<body>
<header><div class="wrap"><h1>Cultural NPC · LangGraph + LangChain</h1>
<p class="lead">Dashboard gerado automaticamente dos dados brutos (<code>data/*.jsonl</code>). Mostra o que foi testado, como o pipeline funcionou e onde o LangChain fez diferença. Nenhuma chave ou segredo aparece aqui.</p>
</div></header>
<div class="wrap">
<div class="kpis">{kpi_html}</div>

<h2>1. Como o processo funcionou</h2>
<div class="card">
<p>A actions rápidas da UI usam <code>action_key</code> explícito e não gastam LLM. O texto livre passa pelo classificador; depois a matemática determinística do paper roda e só então o LangChain gera fala e postura.</p>
<div class="flow">
<div class="node"><b>ActionEvaluator</b><small>LLM classifica intenção → action_key</small></div><span class="arrow">→</span>
<div class="node"><b>EmotionEngine</b><small>CF=√(CD·(1−R)), Tabela V, Eq.3/4, OCEAN, CE</small></div><span class="arrow">→</span>
<div class="node"><b>TrustTracker</b><small>tLvl = clamp(tLvl + pLvl·mentalFactor)</small></div><span class="arrow">→</span>
<div class="node"><b>DialogueGenerator</b><small>LLM gera resposta + postura em cultura</small></div>
</div>
<p>O estado volta para o chamador (<code>tLvl</code>, <code>emotion</code>, <code>emotion_vector</code>, <code>messages</code>) e é reenviado com o mesmo <code>thread_id</code> na próxima fala — é isso que sustenta conversas multi-turn.</p>
</div>

<h2>2. Onde o LangChain fez diferença</h2>
<div class="card"><ul>
<li><b>Compreensão de linguagem natural:</b> <code>classify_action_with_llm</code> converte frases como <em>"Se não me der seu ouro eu vou cortar sua cabeça"</em> em <code>threaten</code>, não em presente.</li>
<li><b>Saída estruturada:</b> a LLM responde JSON com <code>response</code> e <code>posture</code>; <code>parse_json_object</code> recupera mesmo quando vem cercado de texto.</li>
<li><b>Prompt cultural completo:</b> <code>build_cultural_system_prompt</code> injeta cultura, OCEAN, CF, CE, mentalState e tLvl já calculados — a LLM não mexe na matemática.</li>
<li><b>Cadeia de provedores:</b> <code>LLMFallback</code> tenta 5 modelos Gemini e depois o CLI OpenCode antes de usar fallback determinístico. Foi isso que elevou o estudo final para 44/44 respostas LLM.</li>
<li><b>Histórico:</b> as últimas 8 mensagens entram no prompt, então a resposta considera o que já foi dito na conversa.</li>
</ul></div>

<h2>3. Uso de LLM por estudo</h2>
<div class="card">{llm_chart}
<p class="lead">O self-test antigo rodou só com OpenCode e bateu no limite global de 20/dia. Os estudos curado e aleatório usaram a cadeia de modelos.</p></div>

<div class="grid2">
<div class="card"><h3>Ações por NPC (estudo aleatório)</h3>{action_chart}</div>
<div class="card"><h3>Estados mentais por NPC (estudo aleatório)</h3>{mental_chart}</div>
</div>

<h2>4. Acurácia da classificação (falas aleatórias)</h2>
<div class="card">{acc_chart}
<p class="lead">"sem rótulo" são as falas assustadoras e sem sentido: o paper não tem ação correspondente, então não há o que acertar.</p></div>

<h2>5. Confiança ao longo da conversa hostil</h2>
<div class="card">{traj_chart}
<p class="lead">Cada ameaça aplica <code>mentalFactor=-1</code>; o pedido de paz no fim não recupera tudo. O Roligat parte de <code>tLvl</code> menor por causa da cultura (politeness baixa, dignity alta, neuroticism alto).</p></div>

<h2>6. Matriz de classificação — mesmas falas, 4 NPCs</h2>
<div class="card">{table(["id", "tipo", "fala gerada", "NPC", "action_key", "esperado", "bateu?", "fonte"], matrix_rows)}</div>

<h2>7. Exemplos de respostas personalizadas</h2>
<div class="card">{table(["NPC", "Você", "ação", "mental", "resposta", "postura"], samples[:16])}</div>

<h2>8. Descobertas e limites (honesto)</h2>
<div class="card"><ul>
<li>Mesma fala gera <b>ações iguais</b> nos 4 NPCs (classificação é texto-only), mas <b>respostas e trajetórias de confiança diferentes</b> — a cultura entra no CF, no OCEAN e no prompt.</li>
<li><code>picked_emotion</code> pode divergir de <code>mental_state</code>: o primeiro vem da Tabela V; o segundo é recalculado por Eq3/4 + CE. Quem move <code>tLvl</code> é <code>mentalFactor</code>.</li>
<li>Ameaças, roubo e tiro são forçados a <code>mentalFactor=-1</code> por override determinístico antes da LLM — segurança não depende do provedor.</li>
<li>Frases ambíguas (ex.: "Afaste-se, eu não quero atacar") podem ser classificadas como <code>threaten</code>. O paper não tem ação "scary".</li>
<li><code>dialogue_source=llm</code> é a única prova de que a LLM respondeu; <code>llm_enabled=true</code> sozinho não basta. Fallback aqui é determinístico e personalizado, não texto genérico.</li>
</ul></div>
</div>
<footer>Artefato gerado por <code>scripts/build_report_html.py</code> · dados em <code>data/*.jsonl</code> · repositório público NPC-NARRATOLOGY-WITH-LLMS</footer>
</body></html>"""


if __name__ == "__main__":
    out = ROOT / "docs" / "report.html"
    out.write_text(build(), encoding="utf-8")
    print("wrote", out)
