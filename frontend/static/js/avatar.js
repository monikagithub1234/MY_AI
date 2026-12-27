/* Avatar state controller, custom face persistence, and reactive waveform canvas */
window.MyAIAvatar = (() => {
  const DEFAULT_AVATAR = "/static/images/default-humanoid.svg";
  const BACKUP_KEY = "myai_avatar_backup_dataurl";

  const STATE_LABELS = {
    idle: "Idle",
    listening: "Listening",
    thinking: "Thinking",
    speaking: "Speaking",
    error: "Error",
  };

  let stageEl, imgEl, studioImgEl, stateLabelEl, identityNoteEl, canvas, ctx;
  let lipBars = [];
  let currentState = "idle";
  let speakEnergy = 0;
  let targetEnergy = 0;
  let phase = 0;
  let rafId = null;

  function init() {
    stageEl = document.getElementById("avatarStage");
    imgEl = document.getElementById("avatarImg");
    studioImgEl = document.getElementById("studioAvatarPreview");
    stateLabelEl = document.getElementById("avatarStateLabel");
    identityNoteEl = document.getElementById("avatarIdentityNote");
    lipBars = Array.from(document.querySelectorAll("#lipSyncOverlay .lip-bar"));
    canvas = document.getElementById("waveformCanvas");
    ctx = canvas ? canvas.getContext("2d") : null;

    if (imgEl) {
      imgEl.addEventListener("error", () => {
        const backup = safeGetBackup();
        if (backup && imgEl.src !== backup) {
          applySrc(backup, true);
        } else {
          applySrc(DEFAULT_AVATAR, false);
        }
      });
    }

    startWaveformLoop();
  }

  function safeGetBackup() {
    try {
      return localStorage.getItem(BACKUP_KEY) || "";
    } catch {
      return "";
    }
  }

  function safeSetBackup(dataUrl) {
    try {
      if (dataUrl) localStorage.setItem(BACKUP_KEY, dataUrl);
      else localStorage.removeItem(BACKUP_KEY);
    } catch {
      /* ignore quota errors */
    }
  }

  function applySrc(src, isCustom) {
    const finalSrc = src || DEFAULT_AVATAR;
    if (imgEl) imgEl.src = finalSrc;
    if (studioImgEl) studioImgEl.src = finalSrc;
    if (identityNoteEl) identityNoteEl.hidden = !isCustom;
  }

  function loadInitial(serverAvatarUrl) {
    const backup = safeGetBackup();
    if (serverAvatarUrl) {
      // Append cache-buster only for local upload URLs
      const url = serverAvatarUrl.startsWith("/static/uploads/")
        ? `${serverAvatarUrl}?v=${Date.now()}`
        : serverAvatarUrl;
      applySrc(url, true);
    } else if (backup) {
      applySrc(backup, true);
    } else {
      applySrc(DEFAULT_AVATAR, false);
    }
  }

  function setStyle(style) {
    if (stageEl && ["frame", "orb", "portrait"].includes(style)) {
      stageEl.dataset.style = style;
    }
  }

  function setFitY(percent) {
    const val = Math.max(0, Math.min(100, Number(percent) || 22));
    document.documentElement.style.setProperty("--avatar-fit-y", `${val}%`);
  }

  function setState(state) {
    const next = STATE_LABELS[state] ? state : "idle";
    currentState = next;
    if (stageEl) stageEl.dataset.state = next;
    if (stateLabelEl) stateLabelEl.textContent = STATE_LABELS[next];
    if (next !== "speaking" && next !== "listening") {
      targetEnergy = 0;
    }
  }

  function setEnergy(level) {
    targetEnergy = Math.max(0, Math.min(1, Number(level) || 0));
  }

  function setCaption(text) {
    const el = document.getElementById("captionText");
    if (el) el.textContent = text;
  }

  function updateLipBars(energy) {
    if (!lipBars.length) return;
    if (currentState !== "speaking") return;
    const weights = [0.55, 0.9, 1.15, 0.85, 0.5];
    lipBars.forEach((bar, i) => {
      const wobble = 0.75 + Math.abs(Math.sin(phase * 2.6 + i * 0.9)) * 0.45;
      const h = Math.round(5 + energy * 17 * weights[i] * wobble);
      bar.style.height = `${Math.max(4, Math.min(22, h))}px`;
    });
  }

  function startWaveformLoop() {
    if (!canvas || !ctx) return;
    const draw = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const rect = canvas.getBoundingClientRect();
      if (rect.width > 0 && rect.height > 0) {
        const w = Math.round(rect.width * dpr);
        const h = Math.round(rect.height * dpr);
        if (canvas.width !== w || canvas.height !== h) {
          canvas.width = w;
          canvas.height = h;
        }
        ctx.clearRect(0, 0, w, h);

        // Smooth energy interpolation
        const idlePulse = currentState === "thinking" ? 0.28 : 0.05;
        const goal = currentState === "speaking" || currentState === "listening"
          ? Math.max(targetEnergy, 0.22)
          : idlePulse;
        speakEnergy += (goal - speakEnergy) * 0.18;
        phase += currentState === "speaking" ? 0.12 : currentState === "thinking" ? 0.09 : 0.035;

        if (stageEl) {
          stageEl.style.setProperty("--speak-energy", speakEnergy.toFixed(3));
        }
        updateLipBars(speakEnergy);

        const midY = h / 2;
        const grad = ctx.createLinearGradient(0, 0, w, 0);
        if (currentState === "listening") {
          grad.addColorStop(0, "rgba(16,185,129,0.08)");
          grad.addColorStop(0.5, "rgba(52,211,153,0.95)");
          grad.addColorStop(1, "rgba(16,185,129,0.08)");
        } else if (currentState === "thinking") {
          grad.addColorStop(0, "rgba(139,92,246,0.08)");
          grad.addColorStop(0.5, "rgba(192,132,252,0.92)");
          grad.addColorStop(1, "rgba(139,92,246,0.08)");
        } else if (currentState === "error") {
          grad.addColorStop(0, "rgba(244,63,94,0.08)");
          grad.addColorStop(0.5, "rgba(251,113,133,0.9)");
          grad.addColorStop(1, "rgba(244,63,94,0.08)");
        } else {
          grad.addColorStop(0, "rgba(34,211,238,0.05)");
          grad.addColorStop(0.32, "rgba(56,189,248,0.85)");
          grad.addColorStop(0.5, "rgba(129,140,248,0.95)");
          grad.addColorStop(0.68, "rgba(56,189,248,0.85)");
          grad.addColorStop(1, "rgba(34,211,238,0.05)");
        }

        // Draw crisp glowing waveform bars (matches live humanoid call aesthetic)
        const barCount = Math.min(72, Math.max(36, Math.floor(rect.width / 8)));
        const step = w / barCount;
        const barW = Math.max(2 * dpr, step * 0.44);
        ctx.fillStyle = grad;

        for (let i = 0; i < barCount; i++) {
          const norm = i / (barCount - 1);
          const env = Math.sin(norm * Math.PI); // taper smoothly at edges
          const wave =
            Math.abs(Math.sin(phase * 1.4 + i * 0.35)) * 0.65 +
            Math.abs(Math.cos(phase * 0.9 - i * 0.18)) * 0.35;
          const amp = (2.5 * dpr) + env * wave * speakEnergy * (h * 0.78);
          const x = i * step + (step - barW) / 2;
          const y = midY - amp / 2;
          ctx.beginPath();
          ctx.roundRect ? ctx.roundRect(x, y, barW, amp, barW / 2) : ctx.rect(x, y, barW, amp);
          ctx.fill();
        }
      }
      rafId = requestAnimationFrame(draw);
    };
    rafId = requestAnimationFrame(draw);
  }

  async function uploadFile(file) {
    if (!file) return null;
    const validTypes = ["image/png", "image/jpeg", "image/webp", "image/gif"];
    if (file.type && !validTypes.includes(file.type)) {
      throw new Error("Please choose a PNG, JPG, WEBP, or GIF image.");
    }
    if (file.size > 5 * 1024 * 1024) {
      throw new Error("Image must be 5 MB or smaller.");
    }
    const form = new FormData();
    form.append("avatar", file);
    const res = await fetch("/api/avatar", { method: "POST", body: form });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Failed to upload avatar.");

    safeSetBackup(data.backup_data_url || "");
    applySrc(`${data.avatar_url}?v=${Date.now()}`, true);
    return data;
  }

  async function resetAvatar() {
    const res = await fetch("/api/avatar", { method: "DELETE" });
    if (!res.ok) throw new Error("Failed to reset avatar.");
    safeSetBackup("");
    applySrc(DEFAULT_AVATAR, false);
  }

  return {
    init,
    loadInitial,
    setState,
    setStyle,
    setFitY,
    setEnergy,
    setCaption,
    uploadFile,
    resetAvatar,
    getState: () => currentState,
  };
})();
