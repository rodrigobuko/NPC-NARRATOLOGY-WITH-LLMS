const PIXELS_PER_METER = 45;
const WORLD_WIDTH = 760;
const WORLD_HEIGHT = 460;
const CULTURE_KEYS = ["time", "wealth", "dignity", "politeness", "collectivism", "rationality"];
const OCEAN_KEYS = ["O", "C", "E", "A", "N"];

const canvas = document.getElementById("game-canvas");
const ctx = canvas.getContext("2d");

const state = {
  backendUrl: (window.NPC_BACKEND_URL || location.origin || "http://127.0.0.1:8000").replace(/\/$/, ""),
  npcs: [createNpc("npc-1")],
  selectedNpcId: "npc-1",
  player: { x: 120, y: 230, targetX: null, targetY: null },
  keys: new Set(),
  messages: [],
  lastResult: null,
  sending: false,
  useLlmClassifier: true,
  useLlmDialogue: true,
  language: "pt-BR",
};

function createNpc(id = `npc-${Date.now()}`) {
  return {
    id,
    name: id === "npc-1" ? "Kaelen Vance" : `NPC ${id}`,
    culture_name: id === "npc-1" ? "Humanos" : "Humanos",
    culture: { time: 0.7, wealth: 0.75, dignity: 0.25, politeness: 0.8, collectivism: 0.65, rationality: 0.25 },
    ocean: { O: 0.65, C: 0.6, E: 0.7, A: 0.75, N: 0.35 },
    tLvl: 0.5,
    pLvl: 0.14,
    current_emotion: "Neutral",
    current_mental_state: "Neutral",
    emotion_vector: [0, 0, 0, 0],
    x: WORLD_WIDTH / 2,
    y: WORLD_HEIGHT / 2,
    color: id === "npc-1" ? "#5eead4" : "#fbbf24",
  };
}

function selectedNpc() {
  return state.npcs.find((n) => n.id === state.selectedNpcId) || state.npcs[0];
}

// ---------------- Tabs ----------------
document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    const tab = btn.dataset.tab;
    document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("is-active", b === btn));
    document.getElementById("tab-game").hidden = tab !== "game";
    document.getElementById("tab-settings").hidden = tab !== "settings";
    if (tab === "settings") syncSettingsFromState();
  });
});

// ---------------- Chat ----------------
document.getElementById("chat-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const input = document.getElementById("chat-input");
  const text = input.value.trim();
  if (text.length < 1) return;
  input.value = "";
  await sendPlayerInput(text, null);
});

document.querySelectorAll(".quick-actions button").forEach((btn) => {
  btn.addEventListener("click", async () => {
    const actionKey = btn.dataset.action;
    const input = document.getElementById("chat-input");
    const text = input.value.trim() || defaultTextForAction(actionKey);
    input.value = "";
    await sendPlayerInput(text, actionKey);
  });
});

function defaultTextForAction(actionKey) {
  return {
    polite_talk: "Por favor, quero conversar com respeito.",
    impolite_talk: "Você é inútil.",
    give_item: "Aqui está um item.",
    useless_gift: "Aqui está um item inútil.",
    give_money: "Aqui está um presente valioso.",
    valuable_gift: "Aqui está um presente valioso.",
    steal_item: "Eu quero te roubar.",
    steal_money: "Eu quero roubar seu ouro.",
    steal: "Eu quero te roubar.",
    threaten: "Vou te ameaçar.",
    shoot: "Vou atirar.",
    harm: "Vou te ferir.",
    injured: "Você está ferido.",
    proxemic_touch: "Desculpe, estou chegando perto.",
  }[actionKey] || actionKey;
}

async function sendPlayerInput(text, actionKey = null) {
  if (state.sending) return;
  const npc = selectedNpc();
  if (!npc) return;

  state.sending = true;
  setStatus("Enviando para LangGraph…");
  appendMessage("Você", text, true);
  appendLog("info", "interact.start", { npc_id: npc.id, actionKey: actionKey, text });

  const payload = {
    npc_id: npc.id,
    npc_name: npc.name,
    culture_name: npc.culture_name,
    player_action: text,
    cultural_dimensions: npc.culture,
    ocean_personality: npc.ocean,
    tLvl: npc.tLvl,
    pLvl: npc.pLvl,
    current_emotion: npc.current_emotion,
    current_mental_state: npc.current_mental_state,
    emotion_vector: npc.emotion_vector,
    proxemic_zone: getProxemicZone(state.player, npc),
    action_key: actionKey || null,
    thread_id: npc.id,
    // Quick actions are explicit paper actions: procedural, not LLM-classified.
    use_llm_classifier: actionKey ? false : state.useLlmClassifier,
    use_llm_dialogue: state.useLlmDialogue,
    language: state.language,
  };

  appendLog("request", "POST /interact payload", payload);
  try {
    const res = await fetch(`${state.backendUrl}/interact`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const rawText = await res.text();
    appendLog(res.ok ? "info" : "error", `HTTP ${res.status}`, rawText.slice(0, 4000));
    if (!res.ok) throw new Error(`HTTP ${res.status} ${rawText.slice(0, 300)}`);
    const data = rawText ? JSON.parse(rawText) : {};
    applyBackendResult(npc, data);
    appendMessage(npc.name, data.npc_response || "(sem resposta)", false, data.posture || "");
    setStatus(`OK · source=${data.dialogue_source || "?"} · action=${data.action_key || "?"}`);
    document.getElementById("last-payload").textContent = JSON.stringify(data, null, 2);
    appendLog("response", "interact.response", {
      action_key: data.action_key,
      paper_action: data.state?.paper_action,
      picked_emotion: data.picked_emotion,
      dominant_emotion: data.dominant_emotion,
      emotion: data.emotion,
      mental_state: data.mental_state,
      mental_factor: data.mental_factor,
      cultural_factor: data.cultural_factor,
      cd_key: data.cd_key,
      cd_value: data.cd_value,
      new_tLvl: data.new_tLvl,
      new_emotion_vector: data.new_emotion_vector,
      dialogue_source: data.dialogue_source,
      dialogue_error: data.dialogue_error,
      classifier_error: data.classifier_error,
      npc_response: data.npc_response,
      posture: data.posture,
    });
    for (const item of data.trace || []) appendLog("stage", `stage.${item.node}`, item);
    if (data.dialogue_error) appendLog("error", "dialogue_error", data.dialogue_error);
    if (data.classifier_error) appendLog("error", "classifier_error", data.classifier_error);
    updateHud();
  } catch (err) {
    appendLog("error", "interact.error", { message: String(err), payload });
    appendMessage("Sistema", `Falha no backend: ${err}. O jogo ainda funciona local, mas sem LangGraph.`, false);
    setStatus(`Erro: ${err}`);
  } finally {
    state.sending = false;
  }
}

function applyBackendResult(npc, data) {
  if (typeof data.new_tLvl === "number") npc.tLvl = data.new_tLvl;
  if (Array.isArray(data.new_emotion_vector)) npc.emotion_vector = data.new_emotion_vector;
  if (data.dominant_emotion) npc.current_emotion = data.dominant_emotion;
  if (data.mental_state) npc.current_mental_state = data.mental_state;
  state.lastResult = data;
}

function appendMessage(speaker, text, isPlayer, posture = "") {
  const log = document.getElementById("dialogue-log");
  const el = document.createElement("div");
  el.className = `msg ${isPlayer ? "player" : ""}`;
  el.innerHTML = `<span class="speaker">${escapeHtml(speaker)}</span>${escapeHtml(text)}${posture ? `<span class="posture">${escapeHtml(posture)}</span>` : ""}`;
  log.appendChild(el);
  log.scrollTop = log.scrollHeight;
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
function setStatus(s) { document.getElementById("chat-status").textContent = s; appendLog("info", "status", s); }

function appendLog(level, event, data) {
  const el = document.getElementById("activity-log");
  if (!el) return;
  const line = document.createElement("div");
  line.className = `log-line level-${level}`;
  const time = new Date().toLocaleTimeString();
  const body = typeof data === "string" ? data : JSON.stringify(data, null, 2);
  line.textContent = `[${time}] ${level.toUpperCase()} ${event}${body !== undefined ? "\n" + body : ""}`;
  el.appendChild(line);
  el.scrollTop = el.scrollHeight;
}

// ---------------- Game canvas ----------------
function getDistanceMeters(a, b) {
  return Math.hypot(a.x - b.x, a.y - b.y) / PIXELS_PER_METER;
}
function getProxemicZone(player, npc) {
  const d = getDistanceMeters(player, npc);
  if (d < 0.45) return "intimate";
  if (d < 1.2) return "personal";
  if (d < 3.6) return "social";
  return "public";
}

function draw() {
  ctx.clearRect(0, 0, WORLD_WIDTH, WORLD_HEIGHT);
  // floor
  ctx.fillStyle = "#101820";
  ctx.fillRect(0, 0, WORLD_WIDTH, WORLD_HEIGHT);
  ctx.strokeStyle = "#1d2a36";
  ctx.lineWidth = 1;
  for (let x = 0; x < WORLD_WIDTH; x += 45) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, WORLD_HEIGHT); ctx.stroke(); }
  for (let y = 0; y < WORLD_HEIGHT; y += 45) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(WORLD_WIDTH, y); ctx.stroke(); }

  // landmarks
  drawLandmark(110, 105, 120, 65, "MERCADO");
  drawLandmark(525, 80, 155, 55, "GUILDA");
  drawLandmark(140, 390, 150, 48, "ARQUIVO");
  drawLandmark(515, 390, 165, 48, "FRONTEIRA");

  // NPCs + proxemic rings
  for (const npc of state.npcs) {
    drawRing(npc.x, npc.y, 0.45 * PIXELS_PER_METER, "#fb718544");
    drawRing(npc.x, npc.y, 1.2 * PIXELS_PER_METER, "#fbbf2444");
    drawRing(npc.x, npc.y, 3.6 * PIXELS_PER_METER, "#5eead433");
    drawNpc(npc, npc.id === state.selectedNpcId);
  }

  // player
  const p = state.player;
  ctx.fillStyle = "#e8edf5";
  ctx.beginPath(); ctx.arc(p.x, p.y, 12, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = "#5eead4"; ctx.beginPath(); ctx.arc(p.x, p.y, 5, 0, Math.PI * 2); ctx.fill();
}

function drawLandmark(x, y, w, h, label) {
  ctx.fillStyle = "#182230"; ctx.fillRect(x, y, w, h);
  ctx.strokeStyle = "#2b3442"; ctx.strokeRect(x, y, w, h);
  ctx.fillStyle = "#9aa6b8"; ctx.font = "11px system-ui"; ctx.fillText(label, x + 6, y + 18);
}
function drawRing(x, y, r, color) { ctx.strokeStyle = color; ctx.lineWidth = 1; ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.stroke(); }
function drawNpc(npc, selected) {
  ctx.fillStyle = npc.color; ctx.beginPath(); ctx.arc(npc.x, npc.y, 14, 0, Math.PI * 2); ctx.fill();
  if (selected) { ctx.strokeStyle = "#ffffff"; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(npc.x, npc.y, 18, 0, Math.PI * 2); ctx.stroke(); }
  ctx.fillStyle = "#e8edf5"; ctx.font = "11px system-ui"; ctx.fillText(npc.name, npc.x + 16, npc.y + 4);
  ctx.fillStyle = "#9aa6b8"; ctx.fillText(`${Math.round(npc.tLvl * 100)}%`, npc.x + 16, npc.y + 16);
}

function movePlayer(dx, dy) {
  state.player.x = clamp(state.player.x + dx, 20, WORLD_WIDTH - 20);
  state.player.y = clamp(state.player.y + dy, 20, WORLD_HEIGHT - 20);
  updateZone();
}
function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
function updateZone() {
  const npc = selectedNpc();
  if (!npc) return;
  document.getElementById("zone-badge").textContent = `Zona: ${getProxemicZone(state.player, npc)}`;
}

function updateHud() {
  const npc = selectedNpc();
  if (!npc) return;
  document.getElementById("npc-title").textContent = `${npc.name} · ${npc.culture_name}`;
  document.getElementById("mental-badge").textContent = `Estado: ${npc.current_mental_state}`;
  document.getElementById("emotion-badge").textContent = `Emoção: ${npc.current_emotion}`;
  document.getElementById("tlvl-value").textContent = `${(npc.tLvl * 100).toFixed(1)}%`;
  document.getElementById("tlvl-bar").style.width = `${npc.tLvl * 100}%`;
  document.getElementById("plvl-value").textContent = npc.pLvl.toFixed(3);
  updateZone();
  if (state.lastResult) {
    document.getElementById("cf-value").textContent = Number(state.lastResult.cultural_factor || 0).toFixed(3);
    document.getElementById("cd-value").textContent = Number(state.lastResult.cd_value || 0).toFixed(3);
    document.getElementById("factor-value").textContent = String(state.lastResult.mental_factor ?? 0);
  }
}

// keyboard
window.addEventListener("keydown", (e) => {
  const k = e.key.toLowerCase();
  if (!["w", "a", "s", "d", "arrowup", "arrowleft", "arrowdown", "arrowright"].includes(k)) return;
  if (document.activeElement && ["INPUT", "TEXTAREA"].includes(document.activeElement.tagName)) return;
  state.keys.add(k);
  e.preventDefault();
});
window.addEventListener("keyup", (e) => state.keys.delete(e.key.toLowerCase()));

function processKeys() {
  const s = 3;
  if (state.keys.has("w") || state.keys.has("arrowup")) movePlayer(0, -s);
  if (state.keys.has("s") || state.keys.has("arrowdown")) movePlayer(0, s);
  if (state.keys.has("a") || state.keys.has("arrowleft")) movePlayer(-s, 0);
  if (state.keys.has("d") || state.keys.has("arrowright")) movePlayer(s, 0);
}

// move pad
document.querySelectorAll(".move-pad button").forEach((btn) => {
  btn.addEventListener("click", () => {
    const d = btn.dataset.move;
    if (d === "up") movePlayer(0, -24);
    if (d === "down") movePlayer(0, 24);
    if (d === "left") movePlayer(-24, 0);
    if (d === "right") movePlayer(24, 0);
  });
});

// canvas click
canvas.addEventListener("pointerdown", (e) => {
  const rect = canvas.getBoundingClientRect();
  const cx = (e.clientX - rect.left) * (WORLD_WIDTH / rect.width);
  const cy = (e.clientY - rect.top) * (WORLD_HEIGHT / rect.height);
  const clicked = state.npcs.find((n) => Math.hypot(n.x - cx, n.y - cy) <= 22);
  if (clicked) { state.selectedNpcId = clicked.id; updateHud(); renderNpcList(); return; }
  state.player.x = clamp(cx, 20, WORLD_WIDTH - 20);
  state.player.y = clamp(cy, 20, WORLD_HEIGHT - 20);
  updateZone();
});

document.getElementById("reset-game").addEventListener("click", resetGame);
document.getElementById("clear-logs").addEventListener("click", () => { document.getElementById("activity-log").innerHTML = ""; });
function resetGame() {
  state.player = { x: 120, y: 230, targetX: null, targetY: null };
  state.messages = [];
  document.getElementById("dialogue-log").innerHTML = "";
  for (const npc of state.npcs) {
    npc.tLvl = 0.5; npc.current_emotion = "Neutral"; npc.current_mental_state = "Neutral"; npc.emotion_vector = [0, 0, 0, 0];
  }
  updateHud();
  appendLog("info", "reset", "jogo resetado");
}

function gameLoop() {
  processKeys();
  draw();
  updateHud();
  requestAnimationFrame(gameLoop);
}

// ---------------- Settings ----------------
function renderSettingsShell() {
  document.getElementById("culture-sliders").innerHTML = CULTURE_KEYS.map((k) => `
    <label>${k}
      <input type="range" min="0" max="1" step="0.01" id="culture-${k}" />
      <span id="culture-${k}-val"></span>
    </label>`).join("");
  document.getElementById("ocean-sliders").innerHTML = OCEAN_KEYS.map((k) => `
    <label>${k}
      <input type="range" min="0" max="1" step="0.01" id="ocean-${k}" />
      <span id="ocean-${k}-val"></span>
    </label>`).join("");
  for (const k of CULTURE_KEYS) document.getElementById(`culture-${k}`).addEventListener("input", (e) => { selectedNpc().culture[k] = Number(e.target.value); });
  for (const k of OCEAN_KEYS) document.getElementById(`ocean-${k}`).addEventListener("input", (e) => { selectedNpc().ocean[k] = Number(e.target.value); });
}

function syncSettingsFromState() {
  const npc = selectedNpc();
  document.getElementById("backend-url").value = state.backendUrl;
  document.getElementById("npc-name").value = npc.name;
  document.getElementById("culture-name").value = npc.culture_name;
  document.getElementById("tlvl").value = npc.tLvl;
  document.getElementById("plvl").value = npc.pLvl;
  document.getElementById("use-llm-classifier").checked = state.useLlmClassifier;
  document.getElementById("use-llm-dialogue").checked = state.useLlmDialogue;
  document.getElementById("language").value = state.language;
  for (const k of CULTURE_KEYS) {
    const el = document.getElementById(`culture-${k}`);
    el.value = npc.culture[k];
    document.getElementById(`culture-${k}-val`).textContent = npc.culture[k].toFixed(2);
  }
  for (const k of OCEAN_KEYS) {
    const el = document.getElementById(`ocean-${k}`);
    el.value = npc.ocean[k];
    document.getElementById(`ocean-${k}-val`).textContent = npc.ocean[k].toFixed(2);
  }
  renderNpcList();
}

document.getElementById("backend-url").addEventListener("change", (e) => { state.backendUrl = e.target.value.replace(/\/$/, ""); checkBackend(); });
document.getElementById("npc-name").addEventListener("input", (e) => { selectedNpc().name = e.target.value; });
document.getElementById("culture-name").addEventListener("input", (e) => { selectedNpc().culture_name = e.target.value; });
document.getElementById("tlvl").addEventListener("input", (e) => { selectedNpc().tLvl = Number(e.target.value); });
document.getElementById("plvl").addEventListener("input", (e) => { selectedNpc().pLvl = Number(e.target.value); });
document.getElementById("use-llm-classifier").addEventListener("change", (e) => { state.useLlmClassifier = e.target.checked; });
document.getElementById("use-llm-dialogue").addEventListener("change", (e) => { state.useLlmDialogue = e.target.checked; });
document.getElementById("language").addEventListener("input", (e) => { state.language = e.target.value; });
document.getElementById("check-backend").addEventListener("click", checkBackend);
document.getElementById("reset-state").addEventListener("click", resetGame);

document.getElementById("add-npc").addEventListener("click", () => {
  const id = `npc-${state.npcs.length + 1}`;
  const npc = createNpc(id);
  npc.x = clamp(selectedNpc().x + 60, 45, WORLD_WIDTH - 45);
  npc.y = selectedNpc().y;
  state.npcs.push(npc);
  state.selectedNpcId = id;
  syncSettingsFromState();
});
document.getElementById("remove-npc").addEventListener("click", () => {
  if (state.npcs.length <= 1) return;
  state.npcs = state.npcs.filter((n) => n.id !== state.selectedNpcId);
  state.selectedNpcId = state.npcs[0].id;
  syncSettingsFromState();
});

function renderNpcList() {
  const list = document.getElementById("npc-list");
  list.innerHTML = state.npcs.map((n) => `<button type="button" data-id="${n.id}" class="${n.id === state.selectedNpcId ? "is-active" : ""}">${escapeHtml(n.name)} · ${escapeHtml(n.culture_name)}</button>`).join("");
  list.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => { state.selectedNpcId = b.dataset.id; syncSettingsFromState(); }));
}

async function checkBackend() {
  const el = document.getElementById("backend-status");
  try {
    const res = await fetch(`${state.backendUrl}/health`);
    const data = await res.json();
    el.textContent = `backend: ok · llm=${data.llm_enabled}${data.llm_error ? " · " + data.llm_error : ""}`;
    el.className = "backend-status ok";
    appendLog("info", "GET /health", data);
  } catch (err) {
    el.textContent = `backend: erro (${err})`;
    el.className = "backend-status err";
    appendLog("error", "GET /health error", String(err));
  }
}

// init
renderSettingsShell();
syncSettingsFromState();
resetGame();
checkBackend();
gameLoop();

// simple initial message
appendMessage(selectedNpc().name, "Olá.", false);
