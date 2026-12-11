import { buildScene } from "./scene.js";

const byId = id => document.getElementById(id);
const transcript = byId("transcript");
const choices = byId("choices");
const utterance = byId("utterance");
const form = byId("dialogue");
const mode = byId("mode");
const feedback = byId("feedback");
const objective = byId("objective");
const shelterButton = byId("shelter");
const approach = byId("approach");
const download = byId("download");
const openingObjective = objective.textContent;
let state, scene, near = false, sheltered = false, busy = false, session = [];

function addLine(text, kind = "marta") {
  const entry = document.createElement("p");
  entry.className = `line ${kind}`;
  entry.textContent = text;
  transcript.append(entry);
  transcript.scrollTop = transcript.scrollHeight;
}

function updateControls() {
  const canSpeak = Boolean(state && !busy && !state.outcome && Object.keys(state.choices).length);
  utterance.disabled = !canSpeak;
  form.querySelector("button").disabled = !canSpeak;
  for (const button of choices.querySelectorAll("button")) button.disabled = !canSpeak;
  byId("restart").disabled = busy;
  mode.disabled = busy;
  approach.disabled = busy || !state;
  shelterButton.disabled = busy;
  download.disabled = session.length <= 1;
}

function updatePosition(close, atRest) {
  if (close !== near) {
    near = close;
    updateControls();
  }
  if (!state?.outcome) {
    byId("scene-help").textContent = near ? "Marta está ouvindo." : "Clique no chão ou use WASD para andar.";
  }
  if (state?.outcome === "acolheu" && atRest && !sheltered) {
    sheltered = true;
    objective.textContent = "Você encontrou abrigo.";
    shelterButton.hidden = true;
    byId("scene-help").textContent = "Missão concluída";
    addLine("Você se acomoda na esteira junto à lareira. Do lado de fora, a chuva continua.", "event");
    session.push({ event: "abrigo" });
  }
}

try {
  scene = buildScene(updatePosition);
} catch {
  byId("marker").hidden = true;
  near = true;
  approach.hidden = true;
  byId("scene-help").textContent = "3D indisponível neste navegador. A conversa está aberta.";
}

async function request(body) {
  const response = await fetch("/api/taverna", body ? {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  } : undefined);
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  return response.json();
}

function render() {
  const percent = Math.round(state.trust * 100);
  byId("trust").value = percent;
  byId("trust-value").textContent = `${percent}%`;
  byId("inventory").textContent = state.bread ? "Na bolsa · 1 pão" : "Na bolsa · sem pão";
  choices.replaceChildren();
  for (const [intent, text] of Object.entries(state.choices)) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = text;
    button.addEventListener("click", () => send(text, intent));
    choices.append(button);
  }
  updateControls();
}

async function start() {
  busy = true;
  updateControls();
  feedback.textContent = "Abrindo a taverna…";
  try {
    state = await request();
    mode.querySelector('option[value="live"]').disabled = !state.live_available;
    mode.querySelector('option[value="qwen"]').disabled = !state.qwen_available;
    if ((mode.value === "live" && !state.live_available) || (mode.value === "qwen" && !state.qwen_available)) mode.value = "tree";
    byId("mode-status").textContent = mode.value === "tree" && state.experiment
      ? 'Experimento · falas compiladas com LLM offline'
      : mode.value === "live"
      ? "O modelo escreve a fala durante a partida."
      : mode.value === "qwen" ? "Qwen só escolhe a intenção. A fala vem do corpus."
      : state.live_available ? "A fala vem da árvore já gerada."
        : "Modo ao vivo requer um modelo local configurado.";
    session = [{ world: state.world, initial: state, mode: mode.value }];
    near = !scene;
    sheltered = false;
    scene?.reset();
    scene?.allowRest(false);
    objective.textContent = openingObjective;
    approach.hidden = !scene;
    shelterButton.hidden = true;
    transcript.replaceChildren();
    if (!scene) byId("scene-help").textContent = "3D indisponível neste navegador. A conversa está aberta.";
    byId("evidence").textContent = "";
    utterance.value = "";
    feedback.textContent = "";
    addLine(state.reply);
    render();
  } catch {
    state = null;
    feedback.textContent = "Não foi possível abrir a taverna. Tente reiniciar.";
  } finally {
    busy = false;
    updateControls();
  }
}

async function send(text, intent = null) {
  if (busy || !state || state.outcome || !text.trim()) return;
  busy = true;
  updateControls();
  feedback.textContent = "Marta está ouvindo…";
  const input = {
    node: state.node, text: text.trim(), intent, local_model: false, mode: mode.value,
    history: Array.from(transcript.querySelectorAll(".line:not(.event)"), line => line.textContent).slice(-10),
  };
  const before = state;
  try {
    const result = await request(input);
    session.push({ input, before, result });
    state = result;
    utterance.value = "";
    addLine(input.text, "player");
    addLine(state.reply);
    byId("evidence").textContent = [
      `Ramo · ${state.node}`, `Roteador · ${state.router}`,
      state.intent ? `Intenção · ${state.intent}` : `Assunto · ${state.topic}`,
      state.action ? `Ação · ${state.action}` : "Conversa sem mudança na missão",
      `Confiança · ${before.trust.toFixed(2)} → ${state.trust.toFixed(2)}`,
      `Estado mental · ${state.emotion}`,
      ...(state.intent ? [`Fator cultural · ${state.cultural_factor.toFixed(3)}`, `Postura · ${state.posture}`] : []),
      `Origem da fala · ${["llm", "codex_offline"].includes(state.source) ? state.source + " (árvore offline)" : state.source}`,
      `Antes · ${before.node} · ${before.emotion} · ${before.emotion_vector.join(", ")}`,
      `Depois · ${state.node} · ${state.emotion} · ${state.emotion_vector.join(", ")}`,
      `Classificação · ${state.telemetry.classification_ms} ms · turno ${state.telemetry.total_ms} ms`,
      `Chamadas de geração · ${state.telemetry.generation_calls}`,
      ...(state.classification?.error ? [`Erro do classificador · ${state.classification.error}`] : []),
      ...(state.model ? [`Modelo · ${state.model}`, `Latência da LLM · ${state.latency_ms} ms`,
        `Tokens · ${state.usage?.prompt_tokens ?? "–"} entrada / ${state.usage?.completion_tokens ?? "–"} saída`,
        `Tentativas · ${state.attempts}`, ...(state.fallback_reason ? [`Motivo da substituição · ${state.fallback_reason}`] : [])] : []),
    ].join("\n");
    if (state.outcome) {
      addLine(state.narrative, "event");
      approach.hidden = true;
      if (state.outcome === "acolheu") {
        objective.textContent = "Descanse na esteira perto da lareira.";
        byId("scene-help").textContent = "Marta deixou você ficar até de manhã.";
        shelterButton.hidden = false;
        scene?.allowRest(true);
      } else {
        objective.textContent = "Marta recusou a hospedagem.";
        byId("scene-help").textContent = "Reinicie para tentar outra abordagem.";
      }
    }
    feedback.textContent = state.source === "fallback_arvore"
      ? "O modelo não retornou uma fala válida. A resposta veio da árvore."
      : !state.outcome && !Object.keys(state.choices).length
        ? "A amostra termina aqui, com a negociação ainda em aberto." : "";
    render();
  } catch {
    feedback.textContent = "A conversa foi interrompida. Tente enviar a fala novamente.";
  } finally {
    busy = false;
    updateControls();
  }
}

form.addEventListener("submit", event => {
  event.preventDefault();
  send(utterance.value);
});
approach.addEventListener("click", () => scene?.approach());
shelterButton.addEventListener("click", () => scene ? scene.shelter() : updatePosition(true, true));
byId("restart").addEventListener("click", start);
mode.addEventListener("change", async () => {
  await start();
  if (!utterance.disabled) utterance.focus();
});
download.addEventListener("click", () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(session, null, 2)], { type: "application/json" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "partida-taverna.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
start();
