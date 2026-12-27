/* Main MY AI Application Bootstrap & Settings Studio Controller */
(() => {
  let state = {
    preferences: {},
    providers: [],
    voices: [],
    configuredCount: 0,
  };

  function showToast(message, type = "info") {
    const container = document.getElementById("toastContainer");
    if (!container) return;
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      setTimeout(() => el.remove(), 220);
    }, 3600);
  }

  async function savePrefs(partial) {
    state.preferences = { ...state.preferences, ...partial };
    applyPreferences(state.preferences);
    try {
      const res = await fetch("/api/preferences", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(partial),
      });
      if (res.ok) {
        const data = await res.json();
        state.preferences = data.preferences || state.preferences;
        const status = document.getElementById("settingsSaveStatus");
        if (status) {
          status.textContent = "Saved.";
          setTimeout(() => { status.textContent = "All changes save automatically."; }, 1400);
        }
      }
    } catch {
      /* keep local preference active even if transient network drop */
    }
  }

  function applyPreferences(p) {
    // Theme
    const theme = p.theme === "light" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", theme);
    const sun = document.getElementById("themeIconSun");
    const moon = document.getElementById("themeIconMoon");
    if (sun && moon) {
      sun.hidden = theme !== "light";
      moon.hidden = theme === "light";
    }

    // Reduced motion
    document.body.classList.toggle("reduced-motion", Boolean(p.reduced_motion));

    // View mode (split | call)
    const mode = p.ui_mode === "call" ? "call" : "split";
    document.body.classList.toggle("mode-call", mode === "call");
    document.body.classList.toggle("mode-split", mode !== "call");
    document.getElementById("viewSplitBtn")?.classList.toggle("active", mode === "split");
    document.getElementById("viewCallBtn")?.classList.toggle("active", mode === "call");

    // Assistant Name
    const name = p.assistant_name || "MY AI";
    MyAIChat.setAssistantName(name);
    const brandName = document.getElementById("brandName");
    const welcomeName = document.getElementById("welcomeAssistantName");
    if (brandName) brandName.textContent = name;
    if (welcomeName) welcomeName.textContent = name;

    // Provider badge
    const badge = document.getElementById("activeProviderBadge");
    if (badge) {
      const label = { auto: "Auto Failover", gemini: "Gemini", groq: "Groq", openrouter: "OpenRouter" }[p.ai_provider] || "Auto";
      badge.textContent = `Provider: ${label}`;
    }

    // Avatar prefs
    MyAIAvatar.setStyle(p.avatar_style || "frame");
    MyAIAvatar.setFitY(p.avatar_fit_y ?? 22);

    // Captions & Mute buttons
    const captionBar = document.getElementById("captionBar");
    const showCaptions = p.show_captions !== false;
    if (captionBar) captionBar.hidden = !showCaptions;
    document.getElementById("stageCaptionBtn")?.classList.toggle("active", showCaptions);

    const muted = Boolean(p.muted);
    const muteBtn = document.getElementById("stageMuteBtn");
    const spOn = document.getElementById("iconSpeakerOn");
    const spOff = document.getElementById("iconSpeakerOff");
    if (muteBtn) muteBtn.classList.toggle("muted", muted);
    if (spOn) spOn.hidden = muted;
    if (spOff) spOff.hidden = !muted;

    MyAIVoice.setPrefs(p);
    syncSettingsForm(p);
  }

  function syncSettingsForm(p) {
    const setVal = (id, v) => { const el = document.getElementById(id); if (el) el.value = v; };
    const setChk = (id, v) => { const el = document.getElementById(id); if (el) el.checked = Boolean(v); };

    setVal("avatarStyleSelect", p.avatar_style || "frame");
    setVal("avatarFitYRange", p.avatar_fit_y ?? 22);
    const fitLabel = document.getElementById("avatarFitYVal");
    if (fitLabel) fitLabel.textContent = `${p.avatar_fit_y ?? 22}%`;

    setVal("voiceEngineSelect", p.voice_engine || "edge");
    setChk("autoSpeakToggle", p.auto_speak !== false);
    setChk("showCaptionsToggle", p.show_captions !== false);
    setVal("voiceSpeedRange", p.voice_speed ?? 1.0);
    const speedVal = document.getElementById("voiceSpeedVal");
    if (speedVal) speedVal.textContent = `${Number(p.voice_speed ?? 1.0).toFixed(2)}×`;
    setVal("voicePitchRange", p.voice_pitch ?? 0);
    const pitchVal = document.getElementById("voicePitchVal");
    if (pitchVal) {
      const pv = Number(p.voice_pitch ?? 0);
      pitchVal.textContent = pv > 0 ? `+${pv}%` : `${pv}%`;
    }

    const edgeSec = document.getElementById("edgeVoiceSection");
    const browserSec = document.getElementById("browserVoiceSection");
    const eng = p.voice_engine || "edge";
    if (edgeSec) edgeSec.hidden = eng !== "edge";
    if (browserSec) browserSec.hidden = eng !== "browser";

    setVal("aiProviderSelect", p.ai_provider || "auto");
    setVal("responseStyleSelect", p.response_style || "balanced");
    setVal("webSearchModeSelect", p.web_search_mode || "auto");
    setVal("assistantNameInput", p.assistant_name || "MY AI");
    setVal("themeSelect", p.theme || "dark");
    setChk("reducedMotionToggle", Boolean(p.reduced_motion));
  }

  function renderProviderStatuses() {
    const pill = document.getElementById("providerSummaryPill");
    const pillText = document.getElementById("providerSummaryText");
    const banner = document.getElementById("setupBanner");
    const list = document.getElementById("providerStatusList");

    if (state.configuredCount > 0) {
      pill?.classList.add("ok");
      if (pillText) pillText.textContent = `${state.configuredCount} free AI provider${state.configuredCount > 1 ? "s" : ""} ready`;
      if (banner) banner.hidden = true;
    } else {
      pill?.classList.remove("ok");
      if (pillText) pillText.textContent = "Add free API key to start";
      if (banner) banner.hidden = false;
    }

    if (!list) return;
    list.innerHTML = "";
    state.providers.forEach((prov) => {
      const row = document.createElement("div");
      row.className = "provider-row";
      row.innerHTML = `
        <div class="provider-row-info">
          <strong>${MyAIMarkdown.escapeHtml(prov.name)} <span style="font-weight:400;color:var(--text-muted)">(${MyAIMarkdown.escapeHtml(prov.model)})</span></strong>
          <small>${MyAIMarkdown.escapeHtml(prov.free_tier_note)}</small>
        </div>
        <div class="provider-row-side">
          <span class="provider-state-pill ${prov.configured ? "ready" : "missing"}">${prov.configured ? "Ready" : "Not Set"}</span>
          <a class="provider-key-link" href="${MyAIMarkdown.escapeHtml(prov.key_url)}" target="_blank" rel="noopener noreferrer">Get Free Key ↗</a>
        </div>
      `;
      list.appendChild(row);
    });
  }

  function populateAccentFilter() {
    const sel = document.getElementById("voiceAccentFilter");
    if (!sel) return;
    const accents = [...new Set(state.voices.map((v) => v.accent))];
    sel.innerHTML = `<option value="all">All Accents</option>`;
    accents.forEach((acc) => {
      const opt = document.createElement("option");
      opt.value = acc;
      opt.textContent = acc;
      sel.appendChild(opt);
    });
  }

  function renderVoiceGrid() {
    const grid = document.getElementById("neuralVoiceGrid");
    if (!grid) return;
    const gender = document.getElementById("voiceGenderFilter")?.value || "all";
    const accent = document.getElementById("voiceAccentFilter")?.value || "all";
    const style = document.getElementById("voiceStyleFilter")?.value || "all";

    const filtered = state.voices.filter((v) => {
      if (gender !== "all" && v.gender !== gender) return false;
      if (accent !== "all" && v.accent !== accent) return false;
      if (style !== "all" && !v.style.toLowerCase().includes(style)) return false;
      return true;
    });

    grid.innerHTML = "";
    if (!filtered.length) {
      grid.innerHTML = `<div class="empty-list-hint">No voices match those filters.</div>`;
      return;
    }

    filtered.forEach((voice) => {
      const card = document.createElement("div");
      card.className = `voice-card${state.preferences.voice_id === voice.id ? " selected" : ""}`;
      card.innerHTML = `
        <div class="voice-card-head">
          <span class="voice-name">${MyAIMarkdown.escapeHtml(voice.name)}</span>
          <span class="voice-tag">${MyAIMarkdown.escapeHtml(voice.gender)}</span>
        </div>
        <div class="voice-meta">${MyAIMarkdown.escapeHtml(voice.accent)} · ${MyAIMarkdown.escapeHtml(voice.style)}</div>
        <div class="voice-desc">${MyAIMarkdown.escapeHtml(voice.description)}</div>
        <button type="button" class="voice-preview-btn">▶ Preview</button>
      `;

      card.addEventListener("click", (e) => {
        if (e.target.closest(".voice-preview-btn")) return;
        savePrefs({ voice_id: voice.id, voice_engine: "edge" });
        renderVoiceGrid();
        showToast(`Selected voice: ${voice.name} (${voice.accent})`, "success");
      });

      card.querySelector(".voice-preview-btn").addEventListener("click", (e) => {
        e.stopPropagation();
        const sample = `Hello! I am ${voice.name}, your personal AI voice in ${voice.accent}.`;
        MyAIVoice.speak(sample, { force: true, voiceId: voice.id, engine: "edge" });
      });

      grid.appendChild(card);
    });
  }

  function openSettings(tab = "avatar") {
    const modal = document.getElementById("settingsModal");
    if (!modal) return;
    modal.hidden = false;
    modal.setAttribute("aria-hidden", "false");
    switchTab(tab);
  }

  function closeSettings() {
    const modal = document.getElementById("settingsModal");
    if (!modal) return;
    modal.hidden = true;
    modal.setAttribute("aria-hidden", "true");
  }

  function switchTab(tab) {
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      const active = btn.dataset.tab === tab;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", String(active));
    });
    document.querySelectorAll(".tab-panel").forEach((panel) => {
      panel.classList.toggle("active", panel.dataset.panel === tab);
    });
    if (tab === "voice") {
      MyAIVoice.loadBrowserVoices();
      renderVoiceGrid();
    }
  }

  async function handleAvatarUpload(file) {
    if (!file) return;
    try {
      showToast("Updating avatar face...", "info");
      const result = await MyAIAvatar.uploadFile(file);
      if (result) {
        state.preferences.avatar_url = result.avatar_url;
        showToast("Custom avatar saved! Facial identity preserved.", "success");
      }
    } catch (err) {
      showToast(err.message || "Avatar upload failed.", "error");
    }
  }

  function bindControls() {
    // Sidebar toggle
    const sidebar = document.getElementById("sidebar");
    const backdrop = document.getElementById("sidebarBackdrop");
    document.getElementById("toggleSidebarBtn")?.addEventListener("click", () => {
      if (window.innerWidth <= 860) {
        const open = sidebar?.classList.toggle("open");
        if (backdrop) backdrop.hidden = !open;
      } else {
        sidebar?.classList.toggle("collapsed");
      }
    });
    const closeMobileSidebar = () => {
      sidebar?.classList.remove("open");
      if (backdrop) backdrop.hidden = true;
    };
    document.getElementById("closeSidebarBtn")?.addEventListener("click", closeMobileSidebar);
    backdrop?.addEventListener("click", closeMobileSidebar);

    // Conversations actions
    document.getElementById("newChatBtn")?.addEventListener("click", () => MyAIChat.startNewConversation());
    document.getElementById("clearChatBtn")?.addEventListener("click", () => MyAIChat.clearCurrentConversation());
    document.getElementById("regenerateBtn")?.addEventListener("click", () => MyAIChat.regenerateLast());

    const confirmClearAll = () => {
      if (window.confirm("Delete all conversations permanently? This cannot be undone.")) {
        MyAIChat.clearAllConversations();
      }
    };
    document.getElementById("clearAllChatsBtn")?.addEventListener("click", confirmClearAll);
    document.getElementById("clearAllModalBtn")?.addEventListener("click", confirmClearAll);

    // View switchers
    document.getElementById("viewSplitBtn")?.addEventListener("click", () => savePrefs({ ui_mode: "split" }));
    document.getElementById("viewCallBtn")?.addEventListener("click", () => savePrefs({ ui_mode: "call" }));

    // Theme toggle
    document.getElementById("themeToggleBtn")?.addEventListener("click", () => {
      savePrefs({ theme: state.preferences.theme === "light" ? "dark" : "light" });
    });

    // Settings triggers
    document.getElementById("openSettingsBtn")?.addEventListener("click", () => openSettings("avatar"));
    document.getElementById("openSettingsSidebarBtn")?.addEventListener("click", () => openSettings("avatar"));
    document.getElementById("stageSettingsBtn")?.addEventListener("click", () => openSettings("voice"));
    document.getElementById("openVoiceBtn")?.addEventListener("click", () => openSettings("voice"));
    document.getElementById("providerSummaryPill")?.addEventListener("click", () => openSettings("brain"));
    document.getElementById("setupBannerBtn")?.addEventListener("click", () => openSettings("brain"));
    document.getElementById("closeSettingsBtn")?.addEventListener("click", closeSettings);
    document.getElementById("doneSettingsBtn")?.addEventListener("click", closeSettings);
    document.getElementById("settingsModal")?.addEventListener("click", (e) => {
      if (e.target.id === "settingsModal") closeSettings();
    });
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });

    // Voice & Stage Controls
    document.getElementById("stageMicBtn")?.addEventListener("click", () => MyAIVoice.toggleListening());
    document.getElementById("composerMicBtn")?.addEventListener("click", () => MyAIVoice.toggleListening());
    document.getElementById("stageMuteBtn")?.addEventListener("click", () => {
      const nextMuted = !state.preferences.muted;
      if (nextMuted) MyAIVoice.stopSpeaking();
      savePrefs({ muted: nextMuted });
      showToast(nextMuted ? "Voice output muted." : "Voice output unmuted.", "info");
    });
    document.getElementById("stageCaptionBtn")?.addEventListener("click", () => {
      savePrefs({ show_captions: state.preferences.show_captions === false });
    });
    const stopAll = () => {
      MyAIVoice.stopListening();
      MyAIVoice.stopSpeaking();
      MyAIAvatar.setState("idle");
      showToast("Stopped.", "info");
    };
    document.getElementById("stageStopBtn")?.addEventListener("click", stopAll);
    document.getElementById("stopSpeechInlineBtn")?.addEventListener("click", stopAll);

    // Quick Avatar Upload
    const quickInput = document.getElementById("quickAvatarInput");
    document.getElementById("quickAvatarUploadBtn")?.addEventListener("click", () => quickInput?.click());
    document.getElementById("stageUploadBtn")?.addEventListener("click", () => quickInput?.click());
    quickInput?.addEventListener("change", (e) => {
      const file = e.target.files?.[0];
      if (file) handleAvatarUpload(file);
      e.target.value = "";
    });

    // Studio Avatar Upload & Drag-Drop
    const studioInput = document.getElementById("studioAvatarInput");
    const dropzone = document.getElementById("avatarDropzone");
    document.getElementById("studioUploadBtn")?.addEventListener("click", () => studioInput?.click());
    dropzone?.addEventListener("click", () => studioInput?.click());
    dropzone?.addEventListener("dragover", (e) => { e.preventDefault(); dropzone.classList.add("dragover"); });
    dropzone?.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
    dropzone?.addEventListener("drop", (e) => {
      e.preventDefault();
      dropzone.classList.remove("dragover");
      const file = e.dataTransfer?.files?.[0];
      if (file) handleAvatarUpload(file);
    });
    studioInput?.addEventListener("change", (e) => {
      const file = e.target.files?.[0];
      if (file) handleAvatarUpload(file);
      e.target.value = "";
    });
    document.getElementById("studioRemoveAvatarBtn")?.addEventListener("click", async () => {
      try {
        await MyAIAvatar.resetAvatar();
        state.preferences.avatar_url = "";
        showToast("Avatar reset to default humanoid.", "info");
      } catch (err) {
        showToast(err.message, "error");
      }
    });

    document.getElementById("avatarStyleSelect")?.addEventListener("change", (e) => savePrefs({ avatar_style: e.target.value }));
    document.getElementById("avatarFitYRange")?.addEventListener("input", (e) => {
      document.getElementById("avatarFitYVal").textContent = `${e.target.value}%`;
      MyAIAvatar.setFitY(e.target.value);
    });
    document.getElementById("avatarFitYRange")?.addEventListener("change", (e) => savePrefs({ avatar_fit_y: Number(e.target.value) }));

    document.querySelectorAll(".demo-state-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const s = btn.dataset.demoState;
        MyAIAvatar.setState(s);
        if (s === "speaking") MyAIAvatar.setEnergy(0.75);
        showToast(`Previewing avatar state: ${s}`, "info");
      });
    });

    // Voice studio controls
    document.getElementById("voiceEngineSelect")?.addEventListener("change", (e) => savePrefs({ voice_engine: e.target.value }));
    document.getElementById("autoSpeakToggle")?.addEventListener("change", (e) => savePrefs({ auto_speak: e.target.checked }));
    document.getElementById("showCaptionsToggle")?.addEventListener("change", (e) => savePrefs({ show_captions: e.target.checked }));
    document.getElementById("voiceSpeedRange")?.addEventListener("input", (e) => {
      document.getElementById("voiceSpeedVal").textContent = `${Number(e.target.value).toFixed(2)}×`;
    });
    document.getElementById("voiceSpeedRange")?.addEventListener("change", (e) => savePrefs({ voice_speed: Number(e.target.value) }));
    document.getElementById("voicePitchRange")?.addEventListener("input", (e) => {
      const v = Number(e.target.value);
      document.getElementById("voicePitchVal").textContent = v > 0 ? `+${v}%` : `${v}%`;
    });
    document.getElementById("voicePitchRange")?.addEventListener("change", (e) => savePrefs({ voice_pitch: Number(e.target.value) }));

    ["voiceGenderFilter", "voiceAccentFilter", "voiceStyleFilter"].forEach((id) => {
      document.getElementById(id)?.addEventListener("change", renderVoiceGrid);
    });
    document.getElementById("browserVoiceSelect")?.addEventListener("change", (e) => savePrefs({ browser_voice_name: e.target.value }));
    document.getElementById("previewBrowserVoiceBtn")?.addEventListener("click", () => {
      MyAIVoice.speak("Hello! This is a preview of your selected browser voice.", { force: true, engine: "browser" });
    });

    // AI Brain & Appearance settings
    document.getElementById("aiProviderSelect")?.addEventListener("change", (e) => savePrefs({ ai_provider: e.target.value }));
    document.getElementById("responseStyleSelect")?.addEventListener("change", (e) => savePrefs({ response_style: e.target.value }));
    document.getElementById("webSearchModeSelect")?.addEventListener("change", (e) => savePrefs({ web_search_mode: e.target.value }));
    document.getElementById("themeSelect")?.addEventListener("change", (e) => savePrefs({ theme: e.target.value }));
    document.getElementById("reducedMotionToggle")?.addEventListener("change", (e) => savePrefs({ reduced_motion: e.target.checked }));
    document.getElementById("assistantNameInput")?.addEventListener("change", (e) => savePrefs({ assistant_name: e.target.value.trim() || "MY AI" }));

    // Export data
    document.getElementById("exportDataBtn")?.addEventListener("click", async () => {
      try {
        const res = await fetch("/api/export");
        const data = await res.json();
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `my-ai-backup-${new Date().toISOString().slice(0, 10)}.json`;
        a.click();
        URL.revokeObjectURL(url);
        showToast("Conversations exported as JSON.", "success");
      } catch {
        showToast("Export failed.", "error");
      }
    });

    // Escape closes modal
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") closeSettings();
    });
  }

  async function bootstrap() {
    MyAIAvatar.init();
    MyAIVoice.init({
      onStateChange: (s) => MyAIAvatar.setState(s),
      onToast: showToast,
      onPrefsChange: (updated, shouldSave = false) => {
        if (shouldSave) {
          savePrefs(updated);
        } else {
          state.preferences = { ...state.preferences, ...updated };
          applyPreferences(state.preferences);
        }
      },
      onTranscriptInterim: (txt) => {
        const banner = document.getElementById("liveTranscriptBanner");
        const span = document.getElementById("liveTranscriptText");
        if (!banner || !span) return;
        if (txt) {
          banner.hidden = false;
          span.textContent = txt;
        } else {
          banner.hidden = true;
        }
      },
      onTranscriptFinal: (txt) => {
        MyAIChat.sendMessage(txt, "voice");
      },
    });
    MyAIChat.init({
      onStateChange: (s) => MyAIAvatar.setState(s),
      onToast: showToast,
      onAssistantReply: (msg) => {
        if (state.preferences.muted || state.preferences.auto_speak === false) {
          MyAIAvatar.setState("idle");
          MyAIAvatar.setCaption(`“${String(msg.content || "").replace(/[#*`]/g, "").slice(0, 190)}”`);
        } else {
          MyAIVoice.speak(msg.content);
        }
      },
    });

    bindControls();

    try {
      const res = await fetch("/api/bootstrap");
      if (!res.ok) throw new Error("Failed to initialize backend.");
      const data = await res.json();
      state.preferences = data.preferences || {};
      state.providers = data.providers || [];
      state.voices = data.voices || [];
      state.configuredCount = data.configured_count || 0;

      MyAIVoice.setNeuralVoices(state.voices);
      const cloneLabel = document.getElementById("cloneSpaceLabel");
      if (cloneLabel && data.capabilities?.voice_clone_space) {
        cloneLabel.textContent = data.capabilities.voice_clone_space;
      }
      populateAccentFilter();
      applyPreferences(state.preferences);
      MyAIAvatar.loadInitial(state.preferences.avatar_url || "");
      renderProviderStatuses();
      renderVoiceGrid();
      MyAIChat.setConversations(data.conversations || []);
    } catch (err) {
      MyAIAvatar.loadInitial("");
      MyAIAvatar.setState("error");
      showToast(`Startup issue: ${err.message}`, "error");
    }
  }

  document.addEventListener("DOMContentLoaded", bootstrap);
})();
