/* Backend integration for the local FastAPI + LangGraph server. */
(function () {
  const BACKEND_URL = window.NPC_BACKEND_URL || "http://127.0.0.1:8000";
  window.NPC_BACKEND_URL = BACKEND_URL;

  function cultureFromNpc(npc) {
    const c = npc.culture || {};
    return {
      time: Number(c.time ?? 0.5),
      wealth: Number(c.wealth ?? 0.5),
      dignity: Number(c.dignity ?? 0.5),
      politeness: Number(c.politeness ?? 0.5),
      collectivism: Number(c.collectivism ?? 0.5),
      rationality: Number(c.rationality ?? 0.5),
    };
  }

  function oceanFromNpc(npc) {
    const o = npc.ocean || {};
    return {
      O: Number(o.O ?? 0.5),
      C: Number(o.C ?? 0.5),
      E: Number(o.E ?? 0.5),
      A: Number(o.A ?? 0.5),
      N: Number(o.N ?? 0.5),
    };
  }

  async function callBackend(npc, actionKey, customPlayerText) {
    const payload = {
      npc_id: npc.id || "npc",
      npc_name: npc.name || "NPC",
      culture_name: npc.race || "Unknown",
      player_action: customPlayerText || `[${actionKey}]`,
      cultural_dimensions: cultureFromNpc(npc),
      ocean_personality: oceanFromNpc(npc),
      tLvl: Number(npc.tLvl ?? 0.5),
      pLvl: Number(npc.pLvl ?? 0.1),
      current_emotion: npc.dominantEmotion || "Neutral",
      current_mental_state: npc.mentalState || "Neutral",
      emotion_vector: Array.isArray(npc.ce) ? npc.ce : [0, 0, 0, 0],
      proxemic_zone: npc.lastZone || "social",
      action_key: actionKey || null,
      thread_id: npc.id || "default",
      use_llm_classifier: true,
      use_llm_dialogue: true,
      language: "pt-BR",
    };

    const res = await fetch(`${BACKEND_URL}/interact`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(`backend ${res.status}`);
    return res.json();
  }

  function applyBackendResult(npc, data) {
    if (typeof data.new_tLvl === "number") npc.tLvl = data.new_tLvl;
    if (Array.isArray(data.new_emotion_vector)) npc.ce = data.new_emotion_vector;
    if (data.dominant_emotion) npc.dominantEmotion = data.dominant_emotion;
    if (data.mental_state) npc.mentalState = data.mental_state;
    npc.lastMath = { ...(npc.lastMath || {}), backend: data, langgraph: data.trace || [] };
    window.lastBackendResult = data;
    if (typeof window.renderAllUI === "function") window.renderAllUI();
  }

  const originalExecute = window.executeNpcInteraction;
  if (typeof originalExecute === "function") {
    window.executeNpcInteraction = function (npc, actionKey, customPlayerText) {
      const result = originalExecute.apply(this, arguments);
      callBackend(npc, actionKey, customPlayerText)
        .then((data) => applyBackendResult(npc, data))
        .catch((err) => {
          console.warn("LangGraph backend unavailable; using local deterministic fallback.", err);
          window.lastBackendError = String(err);
        });
      return result;
    };
  }
})();
