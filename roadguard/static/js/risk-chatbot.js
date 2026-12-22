(() => {
  const MAX_CONTEXT_AGE_MS = 10000;
  const widget = document.getElementById("risk-chatbot");
  if (!widget) return;

  const panel = document.getElementById("risk-chat-panel");
  const launcher = document.getElementById("risk-chat-launcher");
  const statusBadge = document.getElementById("risk-chat-status");
  const liveLabel = document.getElementById("risk-chat-live");
  const messages = document.getElementById("risk-chat-messages");
  const alertBanner = document.getElementById("risk-chat-alert");
  const alertText = document.getElementById("risk-chat-alert-text");
  const toast = document.getElementById("risk-chat-toast");
  const toastText = document.getElementById("risk-chat-toast-text");
  const soundButton = document.getElementById("risk-chat-sound");
  const storageKey = "roadguard-high-risk-alert";
  const acknowledgementKey = `${storageKey}-acknowledged`;
  let context = null;
  let highSources = [];
  let activeAlert = null;
  let currentAlertKey = sessionStorage.getItem(storageKey) || "";
  let acknowledgedKey = sessionStorage.getItem(acknowledgementKey) || "";
  let soundEnabled = false;
  let audioContext = null;
  let siren = null;
  let sirenTimer = null;

  function setPanelOpen(open) {
    panel.hidden = !open;
    launcher.setAttribute("aria-expanded", String(open));
    launcher.setAttribute(
      "aria-label",
      `${open ? "Close" : "Open"} road safety assistant (${statusBadge.textContent})`,
    );
  }

  function addMessage(text, sender = "assistant") {
    const message = document.createElement("div");
    message.className = `rg-message rg-message-${sender}`;
    message.textContent = text;
    messages.appendChild(message);
    while (messages.children.length > 50) messages.firstElementChild.remove();
    messages.scrollTop = messages.scrollHeight;
  }

  function setStatus(level, detail) {
    statusBadge.textContent = level;
    const color = level === "HIGH RISK" ? "high" : level.toLowerCase();
    statusBadge.className = `rg-status rg-status-${color}`;
    launcher.setAttribute(
      "aria-label",
      `${panel.hidden ? "Open" : "Close"} road safety assistant (${level})`,
    );
    liveLabel.classList.toggle("rg-connected", Boolean(detail));
    liveLabel.classList.toggle("rg-unavailable", detail === false);
    liveLabel.lastChild.textContent = detail === false
      ? "Local modules unavailable"
      : detail
        ? "Live local module context"
        : "Risk state unknown";
  }

  function isRecent(timestamp, limitMs = MAX_CONTEXT_AGE_MS) {
    const time = Date.parse(timestamp || "");
    const age = Date.now() - time;
    return Number.isFinite(time) && age >= 0 && age <= limitMs;
  }

  function isHigh(category) {
    return ["HIGH", "CRITICAL"].includes(String(category || "").toUpperCase());
  }

  function addSource(sources, key, module, detail, simulated = false) {
    if (!sources.some((source) => source.key === key)) {
      sources.push({key, module, detail, simulated});
    }
  }

  function collectHighSources(data) {
    const sources = [];
    const risk = data.recorded_risk || {};
    if (isRecent(risk.timestamp) && isHigh(risk.category)) {
      addSource(
        sources,
        `recorded-risk:${risk.category}`,
        "M3 validated sensor risk",
        `Rule-based API risk is ${risk.category}; this is not a probability.`,
      );
    }

    const sensor = data.sensor || {};
    const experimentalRisk = data.modules && data.modules.M3;
    if (sensor.source === "SIMULATED_SENSOR" && isHigh(experimentalRisk && experimentalRisk.category)) {
      addSource(
        sources,
        `experimental-risk:${experimentalRisk.category}`,
        "M3 experimental risk estimate",
        `Simulated sensor estimate: ${experimentalRisk.category}, ${experimentalRisk.score} rule-based points.`,
        true,
      );
    }

    const demo = data.demo || {};
    const latestDemo = (demo.history || []).slice(-1)[0];
    if (latestDemo && isRecent(latestDemo.timestamp) && isHigh(demo.risk && demo.risk.category)) {
      addSource(
        sources,
        `demo-risk:${demo.risk.category}`,
        "Shared demo simulation",
        `Simulated risk is ${demo.risk.category}, ${demo.risk.score}/100.`,
        true,
      );
    }

    if (
      data.camera && data.camera.status === "LIVE_CAMERA"
      && !data.drowsiness_simulated
      && data.drowsiness && data.drowsiness.status === "DROWSY"
    ) {
      addSource(
        sources,
        "webcam-drowsiness:DROWSY",
        "M4 live driver monitoring",
        "Local webcam eye analysis reports DROWSY.",
      );
    }

    for (const alert of data.alerts || []) {
      if (isHigh(alert.severity)) {
        addSource(
          sources,
          `api-alert:${alert.category}:${alert.title}:${alert.severity}`,
          `${alert.category || "System"} alert: ${alert.title}`,
          alert.message || `Severity ${alert.severity}.`,
        );
      }
    }
    for (const alert of demo.alerts || []) {
      if (alert.status === "ACTIVE" && isHigh(alert.severity)) {
        addSource(
          sources,
          `demo-alert:${alert.title}:${alert.severity}`,
          `Demo alert: ${alert.title}`,
          alert.description || `Simulated severity ${alert.severity}.`,
          true,
        );
      }
    }
    return sources;
  }

  function currentRiskLevel(data, sources) {
    if (sources.length) return "HIGH RISK";
    const risk = data.recorded_risk || {};
    if (isRecent(risk.timestamp)) {
      if (String(risk.category).toUpperCase() === "MEDIUM") return "ELEVATED";
      if (String(risk.category).toUpperCase() === "LOW") return "NORMAL";
    }
    const demo = data.demo || {};
    const latestDemo = (demo.history || []).slice(-1)[0];
    if (latestDemo && isRecent(latestDemo.timestamp)) {
      const category = String(demo.risk && demo.risk.category).toUpperCase();
      if (category === "MODERATE" || category === "HIGH") return "ELEVATED";
      if (category === "LOW") return "NORMAL";
    }
    const simulatedRisk = data.modules && data.modules.M3;
    if (
      data.sensor && data.sensor.source === "SIMULATED_SENSOR"
      && simulatedRisk && simulatedRisk.category === "MEDIUM"
    ) return "ELEVATED";
    if (
      data.camera && data.camera.status === "LIVE_CAMERA"
      && !data.drowsiness_simulated
      && data.drowsiness && data.drowsiness.status === "WARNING"
    ) return "ELEVATED";
    return "UNKNOWN";
  }

  function preventionAdvice(sources) {
    const advice = [];
    if (sources.some((source) => /drowsy|driver monitoring/i.test(source.module))) {
      advice.push("Pull over at a safe, designated place and rest; do not continue driving while drowsy.");
    }
    if (sources.some((source) => /obstacle/i.test(`${source.module} ${source.detail}`))) {
      advice.push("Reduce speed smoothly, increase following distance, and stop safely if the obstacle remains a hazard.");
    }
    if (sources.length && advice.length === 0) {
      advice.push("Reduce speed, increase following distance, and move to a safe stopping place if conditions are unsafe.");
    }
    if (!sources.length) {
      advice.push("No current high-risk trigger is available.");
      advice.push("If the status is UNKNOWN or inputs are stale, do not treat that as a safe-road assessment; use normal road-safety precautions and check the connected sensors.");
    }
    return `${advice.join(" ")} These are advisory steps, not a guarantee or substitute for official instructions.`;
  }

  function formatAlert(sources) {
    const affected = sources.map((source) =>
      `${source.module}${source.simulated ? " (SIMULATED)" : ""}: ${source.detail}`
    );
    return `${affected.join(" | ")} Recommended: ${preventionAdvice(sources)}`;
  }

  function stopSiren() {
    if (sirenTimer !== null) {
      window.clearInterval(sirenTimer);
      sirenTimer = null;
    }
    if (siren) {
      siren.stop();
      siren.disconnect();
      siren = null;
    }
  }

  async function startSiren() {
    if (!soundEnabled || !activeAlert || activeAlert.acknowledged || siren) return;
    const Audio = window.AudioContext || window.webkitAudioContext;
    if (!Audio) {
      addMessage("This browser does not support Web Audio alerts.");
      return;
    }
    try {
      audioContext = audioContext || new Audio();
      if (audioContext.state === "suspended") await audioContext.resume();
      siren = audioContext.createOscillator();
      const gain = audioContext.createGain();
      siren.type = "sine";
      siren.frequency.value = 740;
      gain.gain.value = 0.035;
      siren.connect(gain);
      gain.connect(audioContext.destination);
      siren.start();
      let rising = false;
      sirenTimer = window.setInterval(() => {
        if (siren && audioContext) {
          siren.frequency.setTargetAtTime(rising ? 740 : 980, audioContext.currentTime, 0.08);
          rising = !rising;
        }
      }, 450);
    } catch (error) {
      addMessage("Browser audio could not start. The on-screen alert remains active.");
    }
  }

  function showHighRisk(sources) {
    const key = sources.map((source) => source.key).sort().join("|");
    activeAlert = {key, sources, acknowledged: acknowledgedKey === key};
    alertText.textContent = formatAlert(sources);
    alertBanner.hidden = false;
    widget.classList.toggle("rg-is-alerting", !activeAlert.acknowledged);
    const acknowledgeButton = document.getElementById("risk-chat-acknowledge");
    acknowledgeButton.textContent = activeAlert.acknowledged ? "Alert acknowledged" : "Acknowledge alert";
    acknowledgeButton.disabled = activeAlert.acknowledged;

    if (key !== currentAlertKey) {
      currentAlertKey = key;
      acknowledgedKey = "";
      sessionStorage.removeItem(acknowledgementKey);
      activeAlert.acknowledged = false;
      sessionStorage.setItem(storageKey, key);
      setPanelOpen(true);
      toastText.textContent = formatAlert(sources);
      toast.hidden = false;
      addMessage(`HIGH SAFETY ALERT — ${formatAlert(sources)}`);
      if (soundEnabled) startSiren();
    } else if (activeAlert.acknowledged) {
      stopSiren();
    } else if (soundEnabled) {
      startSiren();
    }
  }

  function clearHighRisk() {
    currentAlertKey = "";
    acknowledgedKey = "";
    activeAlert = null;
    sessionStorage.removeItem(storageKey);
    sessionStorage.removeItem(acknowledgementKey);
    alertBanner.hidden = true;
    toast.hidden = true;
    widget.classList.remove("rg-is-alerting");
    stopSiren();
  }

  function update(data) {
    context = data;
    highSources = collectHighSources(data);
    setStatus(currentRiskLevel(data, highSources), true);
    if (highSources.length) showHighRisk(highSources);
    else clearHighRisk();
  }

  function riskSummary() {
    if (!context) return "Live system context is unavailable. Risk is UNKNOWN.";
    if (highSources.length) return `HIGH RISK: ${formatAlert(highSources)}`;
    const risk = context.recorded_risk || {};
    if (isRecent(risk.timestamp)) {
      return `Latest validated sensor risk: ${risk.category}. This is a rule-based category, not a trained-model probability. ${(
        risk.reasons || []
      ).join(" ")}`;
    }
    const latestDemo = ((context.demo || {}).history || []).slice(-1)[0];
    if (latestDemo && isRecent(latestDemo.timestamp)) {
      const demoRisk = context.demo.risk || {};
      return `Shared demo risk: ${demoRisk.category}, ${demoRisk.score}/100 (SIMULATED, not a real measurement or trained prediction).`;
    }
    const sensor = context.sensor || {};
    const moduleRisk = context.modules && context.modules.M3;
    if (sensor.source === "SIMULATED_SENSOR" && moduleRisk) {
      return `Experimental rule-based risk: ${moduleRisk.category}, ${moduleRisk.score ?? "unknown"} points (SIMULATED; not a trained prediction).`;
    }
    return "Risk is UNKNOWN: there is no fresh validated risk estimate. Missing or stale input is not a LOW-risk result.";
  }

  function activeAlertSummary() {
    if (!context) return "Live alert state is unavailable.";
    const alerts = [
      ...(context.alerts || []).map((alert) =>
        `${alert.severity}: ${alert.title} — ${alert.message}`
      ),
      ...((context.demo || {}).alerts || [])
        .filter((alert) => alert.status === "ACTIVE")
        .map((alert) => `${alert.severity}: ${alert.title} (SIMULATED)`),
    ];
    if (highSources.length) alerts.unshift(...highSources.map((source) =>
      `${source.module}${source.simulated ? " (SIMULATED)" : ""}: ${source.detail}`
    ));
    return alerts.length ? alerts.join("\n") : "No active alerts are reported by the available modules.";
  }

  function driverSummary() {
    if (!context) return "Driver-monitoring status is unavailable.";
    const camera = context.camera || {};
    const driver = context.drowsiness || {};
    if (camera.status !== "LIVE_CAMERA") {
      return `Camera ${camera.status || "UNKNOWN"}; driver state ${driver.status || "UNKNOWN"}. Camera starts only after you use the existing Webcam Start control on the dashboard.`;
    }
    return `Camera LIVE_CAMERA; face detected: ${driver.face_detected ? "yes" : "no"}; eye state: ${driver.eye_status || "UNKNOWN"}; drowsiness: ${driver.status || "UNKNOWN"}; blink count: ${driver.blink_count ?? "unknown"}. Processing is local; the preview keeps eyes visible and blurs the rest of the frame.`;
  }

  function moduleSummary() {
    if (!context || !context.modules) return "Module states are unavailable.";
    return Object.entries(context.modules).map(([name, module]) => {
      const state = module.status || module.category || module.visibility_status || "UNKNOWN";
      return `${name}: ${state}${module.simulated ? " (SIMULATED)" : ""}`;
    }).join("\n");
  }

  function answer(question) {
    if (!context) return "The local backend has not provided a live context yet. Risk remains UNKNOWN.";
    const text = question.toLowerCase();
    if (text.includes("weather")) {
      return "No weather query is currently loaded into the live context. Use the existing Analytics city search to request public weather; this assistant does not access GPS or infer weather.";
    }
    if (/prevent|advice|should|safe|steps/.test(text)) return preventionAdvice(highSources);
    if (/alert|warning|trigger|module.*warn|warn.*module/.test(text)) {
      const summary = activeAlertSummary();
      return `${summary}\n${highSources.length ? preventionAdvice(highSources) : "No high-risk module trigger is currently reported."}`;
    }
    if (/driver|drows|eye|face|camera|blink/.test(text)) return driverSummary();
    if (/module|sensor|traffic/.test(text)) {
      const traffic = context.traffic || {};
      const trafficText = traffic.status === "SIMULATED"
        ? `Traffic-related speed input: ${traffic.speed_kmh ?? "unknown"} km/h (SIMULATED; no real traffic density feed).`
        : "Real traffic density is NOT MEASURED.";
      return `${moduleSummary()}\n${trafficText}`;
    }
    if (/risk|level|summary|score|predict/.test(text)) return riskSummary();
    return `${riskSummary()}\nAsk about active alerts, module status, driver monitoring, weather, or prevention advice.`;
  }

  async function poll() {
    try {
      const response = await fetch("/api/laptop/safety/context", {cache: "no-store"});
      if (!response.ok) throw new Error(`Local context returned ${response.status}`);
      update(await response.json());
    } catch (error) {
      setStatus("UNKNOWN", false);
      if (activeAlert) stopSiren();
    } finally {
      window.setTimeout(poll, document.hidden ? 10000 : 3000);
    }
  }

  launcher.addEventListener("click", () => setPanelOpen(panel.hidden));
  document.getElementById("risk-chat-close").addEventListener("click", () => setPanelOpen(false));
  document.getElementById("risk-chat-toast-dismiss").addEventListener("click", () => {
    toast.hidden = true;
  });
  document.getElementById("risk-chat-acknowledge").addEventListener("click", () => {
    if (!activeAlert) return;
    acknowledgedKey = activeAlert.key;
    activeAlert.acknowledged = true;
    sessionStorage.setItem(storageKey, activeAlert.key);
    sessionStorage.setItem(acknowledgementKey, activeAlert.key);
    document.getElementById("risk-chat-acknowledge").textContent = "Alert acknowledged";
    document.getElementById("risk-chat-acknowledge").disabled = true;
    widget.classList.remove("rg-is-alerting");
    stopSiren();
    addMessage("Alert acknowledged. Monitoring continues; a changed or new high-risk condition will alert again.");
  });
  soundButton.addEventListener("click", async () => {
    soundEnabled = !soundEnabled;
    soundButton.textContent = soundEnabled ? "Mute sound" : "Unmute sound";
    soundButton.setAttribute("aria-pressed", String(soundEnabled));
    if (soundEnabled && activeAlert && !activeAlert.acknowledged) await startSiren();
    else if (!soundEnabled) stopSiren();
  });
  document.getElementById("risk-chat-form").addEventListener("submit", (event) => {
    event.preventDefault();
    const input = document.getElementById("risk-chat-input");
    const question = input.value.trim();
    if (!question) return;
    addMessage(question, "user");
    addMessage(answer(question));
    input.value = "";
  });
  document.querySelectorAll("[data-risk-question]").forEach((button) => {
    button.addEventListener("click", () => {
      const question = button.dataset.riskQuestion;
      addMessage(question, "user");
      addMessage(answer(question));
    });
  });

  poll();
})();
