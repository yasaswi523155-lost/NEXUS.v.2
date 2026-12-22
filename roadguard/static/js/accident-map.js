(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const API = "/api/backend/api/accident-spots";
  const state = { map: null, spots: [], markers: new Map(), circles: new Map(), spotsLayer: null, zonesLayer: null, userMarker: null, nearest: null, position: null, watchId: null, simTimer: null, sim: null, muted: false, acknowledged: false, lastAlarmSignature: null, lastAlarmAt: 0, audioContext: null, soundEnabled: false, alarmTimer: null, dangerActive: false, sirenNodes: null };
  const thresholds = { critical: 100, high: 500, medium: 1000 };

  function escapeHtml(value) {
    const el = document.createElement("div");
    el.textContent = value == null ? "" : String(value);
    return el.innerHTML;
  }

  function haversine(lat1, lon1, lat2, lon2) {
    const r = 6371000, p1 = lat1 * Math.PI / 180, p2 = lat2 * Math.PI / 180;
    const dp = (lat2 - lat1) * Math.PI / 180, dl = (lon2 - lon1) * Math.PI / 180;
    const a = Math.sin(dp / 2) ** 2 + Math.cos(p1) * Math.cos(p2) * Math.sin(dl / 2) ** 2;
    return r * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  }

  function spotRisk(distance, recorded) {
    const levels = { LOW: 1, MEDIUM: 2, HIGH: 3, CRITICAL: 4 };
    let proximity = 1;
    if (distance < thresholds.critical) proximity = 4;
    else if (distance <= thresholds.high) proximity = 3;
    else if (distance <= thresholds.medium) proximity = 2;
    const combined = Math.max(proximity, levels[String(recorded).toUpperCase()] || 1);
    return combined >= 4 ? "CRITICAL" : combined === 3 ? "HIGH" : combined === 2 ? "MEDIUM" : "LOW";
  }

  function formatDistance(meters) {
    return meters >= 1000 ? `${(meters / 1000).toFixed(2)} km` : `${Math.round(meters)} m`;
  }

  async function fetchJson(url, options) {
    const response = await fetch(url, options);
    if (!response.ok) throw new Error(`Request failed (${response.status})`);
    return response.json();
  }

  function initMap() {
    const node = $("accident-map");
    if (!window.L) {
      node.innerHTML = '<div class="offline-map"><div><strong>Offline schematic map</strong><br><small>Map tiles unavailable. Accident spots are still calculated locally.<br>Use manual coordinates or the demo controls.</small></div></div>';
      return;
    }
    state.map = L.map(node, { zoomControl: true }).setView([15.5058714, 80.0499454], 10);
    const street = L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: "&copy; OpenStreetMap contributors"
    }).on("tileerror", () => node.classList.add("offline-tiles"));
    const topo = L.tileLayer("https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png", {
      maxZoom: 17,
      attribution: "Map data &copy; OpenStreetMap contributors, SRTM | Map style &copy; OpenTopoMap"
    });
    const dark = L.tileLayer("https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png", {
      maxZoom: 20,
      attribution: "&copy; OpenStreetMap contributors &copy; CARTO"
    });
    const satellite = L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}", {
      maxZoom: 19,
      attribution: "Tiles &copy; Esri"
    });
    street.addTo(state.map);
    // Accident spots are persistent map annotations and must not disappear
    // when the user changes basemaps or toggles optional overlays.
    state.spotsLayer = L.layerGroup().addTo(state.map);
    state.zonesLayer = L.layerGroup().addTo(state.map);
    L.control.layers(
      { "Street map": street, "Topographic": topo, "Dark map": dark, "Satellite": satellite },
      { "Risk zones": state.zonesLayer },
      { collapsed: true }
    ).addTo(state.map);
    [street, topo, dark, satellite].forEach((layer) => layer.on("tileerror", () => node.classList.add("offline-tiles")));
    state.map.on("click", (event) => setPosition(event.latlng.lat, event.latlng.lng, "Map selection"));
  }

  function riskColor(risk) {
    return ({ HIGH: "#dc2626", CRITICAL: "#dc2626", MEDIUM: "#eab308", LOW: "#16a34a" })[risk] || "#64748b";
  }

  function renderSpots() {
    if (!state.map) return;
    state.markers.forEach((marker) => marker.remove());
    state.circles.forEach((circle) => circle.remove());
    state.markers.clear();
    state.circles.clear();
    if (state.spotsLayer) state.spotsLayer.clearLayers();
    if (state.zonesLayer) state.zonesLayer.clearLayers();
    state.spots.forEach((spot) => {
      const red = "#dc2626";
      const zoneColor = riskColor(spot.risk_level);
      const marker = L.circleMarker([spot.latitude, spot.longitude], {
        radius: 8, color: "#fff", weight: 2, fillColor: red, fillOpacity: 1
      }).bindPopup(`<strong>${escapeHtml(spot.location_name)}</strong><br>Recorded risk: ${escapeHtml(spot.risk_level)}<br>Accidents: ${spot.accident_count}<br><small>${escapeHtml(spot.description)}</small><br><em>${escapeHtml(spot.data_source)}</em>`);
      (state.spotsLayer || L.featureGroup().addTo(state.map)).addLayer(marker);
      marker.bringToFront?.();
      const circle = L.circle([spot.latitude, spot.longitude], { radius: spot.risk_radius_meters, color: zoneColor, fillColor: zoneColor, fillOpacity: .12 });
      (state.zonesLayer || L.featureGroup().addTo(state.map)).addLayer(circle);
      state.markers.set(spot.id, marker);
      state.circles.set(spot.id, circle);
    });
  }

  async function loadSpots() {
    try {
      const payload = await fetchJson(API);
      state.spots = payload.spots || [];
      renderSpots();
    } catch (error) {
      $("gps-status-text").textContent = "Backend unavailable";
      console.warn("Accident spot API unavailable:", error);
    }
  }

  function setGpsStatus(text, className) {
    const status = $("gps-status");
    status.className = `gps-status ${className || ""}`;
    $("gps-status-text").textContent = text;
  }

  function setPosition(lat, lon, source) {
    if (!Number.isFinite(lat) || !Number.isFinite(lon)) return;
    state.position = { lat, lon, source };
    $("manual-lat").value = lat.toFixed(6);
    $("manual-lon").value = lon.toFixed(6);
    if (state.map && window.L) {
      if (!state.userMarker) {
        state.userMarker = L.circleMarker([lat, lon], { radius: 9, color: "#fff", weight: 3, fillColor: "#00d4ff", fillOpacity: 1 }).addTo(state.map);
      } else state.userMarker.setLatLng([lat, lon]);
      if (source !== "Map selection") state.map.setView([lat, lon], Math.max(state.map.getZoom(), 13), { animate: true });
    }
    updateNearest();
  }

  function updateNearest() {
    if (!state.position || !state.spots.length) return;
    let nearest = null;
    state.spots.forEach((spot) => {
      const distance = haversine(state.position.lat, state.position.lon, spot.latitude, spot.longitude);
      const item = { ...spot, distance };
      if (!nearest || distance < nearest.distance) nearest = item;
    });
    state.nearest = nearest;
    const risk = spotRisk(nearest.distance, nearest.risk_level);
    $("nearest-spot").textContent = nearest.location_name;
    $("nearest-distance").textContent = formatDistance(nearest.distance);
    $("current-risk").textContent = risk;
    $("current-risk").style.color = riskColor(risk);
    state.markers.forEach((marker, id) => {
      if (id === nearest.id) marker.setStyle({ radius: 13, weight: 4, fillColor: "#ff0000" });
      else marker.setStyle({ radius: 8, weight: 2, fillColor: "#dc2626" });
    });
    // The alarm is zone-entry based: proximity bands outside the spot's
    // configured radius must not trigger it.
    const insideConfiguredZone = nearest.distance <= Number(nearest.risk_radius_meters || 0);
    const danger = insideConfiguredZone && (risk === "HIGH" || risk === "CRITICAL");
    $("accident-map").classList.toggle("map-flash", danger);
    if (danger) showAlert(nearest, risk);
    else clearAlert();
  }

  function showAlert(spot, risk) {
    state.dangerActive = true;
    const banner = $("accident-alert-banner");
    banner.hidden = state.acknowledged;
    $("alert-title").textContent = risk === "CRITICAL" ? "⚠ CRITICAL ACCIDENT ZONE" : "⚠ HIGH-RISK ACCIDENT ZONE";
    $("alert-detail").textContent = `${spot.location_name} • ${formatDistance(spot.distance)} • Risk: ${risk}. Reduce speed and proceed with caution.`;
    if (!state.acknowledged) startAlarm();
  }

  function clearAlert() {
    state.dangerActive = false;
    stopAlarm();
    $("accident-alert-banner").hidden = true;
    $("accident-map").classList.remove("map-flash");
    state.acknowledged = false;
  }

  async function enableSound() {
    const AudioContextType = window.AudioContext || window.webkitAudioContext;
    if (!AudioContextType) return;
    state.audioContext = state.audioContext || new AudioContextType();
    if (state.audioContext.state === "suspended") await state.audioContext.resume();
    state.soundEnabled = state.audioContext.state === "running";
    $("enable-sound").textContent = "Sound enabled";
    if (state.soundEnabled && state.dangerActive && !state.acknowledged) startAlarm();
  }

  function startAlarm() {
    if (state.muted || state.acknowledged || state.sirenNodes) return;
    if (!state.soundEnabled || !state.audioContext || state.audioContext.state !== "running") {
      $("enable-sound").textContent = "Enable sound";
      return;
    }
    const now = state.audioContext.currentTime;
    const oscillator = state.audioContext.createOscillator();
    const gain = state.audioContext.createGain();
    oscillator.type = "sawtooth";
    oscillator.frequency.setValueAtTime(650, now);
    gain.gain.setValueAtTime(.001, now);
    gain.gain.linearRampToValueAtTime(.32, now + .08);
    oscillator.connect(gain);
    gain.connect(state.audioContext.destination);
    oscillator.start(now);
    state.sirenNodes = { oscillator, gain };

    // A repeating continuous sweep produces a sustained emergency siren,
    // rather than isolated beep pulses.
    oscillator.frequency.cancelScheduledValues(now);
    oscillator.frequency.setValueAtTime(650, now);
    for (let cycle = 0; cycle < 1000; cycle += 1) {
      const start = now + cycle * 1.2;
      oscillator.frequency.setValueAtTime(650, start);
      oscillator.frequency.linearRampToValueAtTime(1050, start + .6);
      oscillator.frequency.linearRampToValueAtTime(650, start + 1.2);
    }
  }

  function stopAlarm() {
    if (!state.sirenNodes) return;
    const { oscillator, gain } = state.sirenNodes;
    const now = state.audioContext ? state.audioContext.currentTime : 0;
    try {
      gain.gain.cancelScheduledValues(now);
      gain.gain.setValueAtTime(.32, now);
      gain.gain.linearRampToValueAtTime(.001, now + .12);
      oscillator.stop(now + .13);
    } catch (error) {
      console.debug("Siren oscillator already stopped.", error);
    }
    oscillator.onended = () => {
      oscillator.disconnect();
      gain.disconnect();
    };
    state.sirenNodes = null;
  }

  function startGps() {
    if (!navigator.geolocation) {
      setGpsStatus("Geolocation unavailable", "off");
      return;
    }
    setGpsStatus("Requesting permission…", "");
    state.watchId = navigator.geolocation.watchPosition(
      (position) => {
        setGpsStatus("Connected", "connected");
        setPosition(position.coords.latitude, position.coords.longitude, "GPS");
      },
      (error) => setGpsStatus(error.code === 1 ? "Permission denied" : "GPS unavailable", "off"),
      { enableHighAccuracy: true, maximumAge: 3000, timeout: 12000 }
    );
  }

  function stopGps() {
    if (state.watchId !== null) navigator.geolocation.clearWatch(state.watchId);
    state.watchId = null;
    setGpsStatus("Stopped", "off");
  }

  function stopSimulation() {
    if (state.simTimer) clearInterval(state.simTimer);
    state.simTimer = null;
    state.sim = null;
  }

  function startSimulation() {
    if (!state.spots.length) return;
    stopSimulation();
    const target = state.spots.slice().sort((a, b) => (a.risk_level === "LOW") - (b.risk_level === "LOW"))[0];
    const start = { lat: target.latitude - .018, lon: target.longitude - .018 };
    state.sim = { lat: start.lat, lon: start.lon, target, step: 0 };
    const speed = Math.max(.0001, Number($("sim-speed").value) || .0001);
    state.simTimer = setInterval(() => {
      if (!state.sim) return;
      state.sim.step += speed;
      state.sim.lat += (target.latitude - state.sim.lat) * speed * 18;
      state.sim.lon += (target.longitude - state.sim.lon) * speed * 18;
      setPosition(state.sim.lat, state.sim.lon, "Simulation");
      if (haversine(state.sim.lat, state.sim.lon, target.latitude, target.longitude) < 25) stopSimulation();
    }, 500);
  }

  function bindControls() {
    $("start-gps").addEventListener("click", startGps);
    $("stop-gps").addEventListener("click", stopGps);
    $("recenter-map").addEventListener("click", () => state.position && state.map && state.map.setView([state.position.lat, state.position.lon], 15));
    $("fullscreen-map").addEventListener("click", () => {
      const node = $("accident-map");
      if (document.fullscreenElement) document.exitFullscreen();
      else node.requestFullscreen?.();
    });
    $("apply-manual").addEventListener("click", () => setPosition(Number($("manual-lat").value), Number($("manual-lon").value), "Manual"));
    $("sim-start").addEventListener("click", startSimulation);
    $("sim-pause").addEventListener("click", () => {
      if (state.simTimer) { clearInterval(state.simTimer); state.simTimer = null; }
      else if (state.sim) startSimulation();
    });
    $("sim-reset").addEventListener("click", () => { stopSimulation(); setPosition(15.5058714, 80.0499454, "Simulation reset"); });
    $("sim-stop").addEventListener("click", stopSimulation);
    $("enable-sound").addEventListener("click", enableSound);
    $("mute-alarm").addEventListener("click", () => {
      state.muted = !state.muted;
      $("mute-alarm").textContent = state.muted ? "Unmute alarm" : "Mute alarm";
      if (state.muted) stopAlarm();
      else if (state.dangerActive && !state.acknowledged) startAlarm();
    });
    $("acknowledge-alert").addEventListener("click", () => {
      state.acknowledged = true;
      stopAlarm();
      $("accident-alert-banner").hidden = true;
    });
    document.querySelectorAll("[data-demo-risk]").forEach((button) => button.addEventListener("click", () => {
      if (!state.spots.length) return;
      const risk = button.dataset.demoRisk;
      const spot = state.spots.find((item) => item.risk_level === (risk === "CRITICAL" ? "CRITICAL" : risk)) || state.spots[0];
      const distanceByRisk = { LOW: 1500, MEDIUM: 750, HIGH: 300, CRITICAL: 50 };
      const meters = distanceByRisk[risk];
      setPosition(spot.latitude + meters / 111320, spot.longitude, `${risk} demo scenario`);
    }));
    $("map-search-form").addEventListener("submit", async (event) => {
      event.preventDefault();
      const query = $("map-search").value.trim();
      if (!query) return;
      try {
        const results = await fetchJson(`https://nominatim.openstreetmap.org/search?format=json&q=${encodeURIComponent(query)}&limit=1`);
        if (!results.length) return;
        const result = results[0];
        setPosition(Number(result.lat), Number(result.lon), "Location search");
        if (state.map) state.map.setView([result.lat, result.lon], 14);
      } catch (error) {
        console.warn("Location search unavailable:", error);
      }
    });
  }

  function initChat() {
    const fab = $("nexus-chat-fab");
    const windowNode = $("nexus-chat-window");
    fab.addEventListener("click", () => { windowNode.hidden = false; fab.hidden = true; });
    $("chat-close").addEventListener("click", () => { windowNode.hidden = true; fab.hidden = false; });
    $("chat-minimize").addEventListener("click", () => { windowNode.hidden = true; fab.hidden = false; });
  }

  initMap();
  bindControls();
  initChat();
  loadSpots();
  setGpsStatus("Not started", "off");
})();
