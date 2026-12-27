/* Dual-engine Voice Controller: STT (SpeechRecognition) + Free Neural TTS (edge-tts) + Browser fallback */
window.MyAIVoice = (() => {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition || null;
  const synth = window.speechSynthesis || null;

  let recognition = null;
  let isListening = false;
  let isSpeaking = false;
  let activeAudio = null;
  let audioCtx = null;
  let analyser = null;
  let energyRaf = null;
  let activeObjectUrl = null;
  let boundaryTimer = null;

  let neuralVoices = [];
  let browserVoices = [];
  let mediaRecorder = null;
  let sampleChunks = [];
  let sampleUrl = null;

  let callbacks = {
    onTranscriptFinal: () => {},
    onTranscriptInterim: () => {},
    onStateChange: () => {},
    onPrefsChange: () => {},
    onToast: () => {},
  };

  let prefs = {
    voice_engine: "edge",
    voice_id: "en-US-AriaNeural",
    browser_voice_name: "",
    voice_ref_url: "",
    voice_ref_name: "",
    voice_ref_text: "",
    voice_ref_consent: false,
    voice_speed: 1.0,
    voice_pitch: 0,
    auto_speak: true,
    muted: false,
  };

  function init(opts = {}) {
    callbacks = { ...callbacks, ...opts };
    updateSupportBadge();
    loadBrowserVoices();
    if (synth && typeof synth.onvoiceschanged !== "undefined") {
      synth.onvoiceschanged = () => loadBrowserVoices();
    }
    bindVoiceConsentRecorder();
  }

  function updateSupportBadge() {
    const badge = document.getElementById("speechSupportBadge");
    if (!badge) return;
    if (SpeechRecognition && synth) badge.textContent = "Mic + Voice Ready";
    else if (synth) badge.textContent = "TTS Ready · No Mic API";
    else badge.textContent = "Limited Browser Voice";
  }

  function setNeuralVoices(list) {
    neuralVoices = Array.isArray(list) ? list : [];
  }

  function setPrefs(next) {
    prefs = { ...prefs, ...next };
    updateVoiceChip();
    syncCloneUI();
  }

  function updateVoiceChip() {
    const chip = document.getElementById("voiceChipLabel");
    if (!chip) return;
    if (prefs.voice_engine === "clone") {
      chip.textContent = prefs.voice_ref_name ? "Custom Clone" : "Clone (Upload)";
    } else if (prefs.voice_engine === "browser") {
      chip.textContent = prefs.browser_voice_name
        ? prefs.browser_voice_name.split(" ").slice(0, 2).join(" ")
        : "Browser Voice";
    } else {
      const found = neuralVoices.find((v) => v.id === prefs.voice_id);
      chip.textContent = found ? found.name : "Aria";
    }
  }

  function syncCloneUI() {
    const consentCheck = document.getElementById("voiceConsentCheck");
    const uploadBtn = document.getElementById("uploadVoiceFileBtn");
    const recBtn = document.getElementById("recordVoiceSampleBtn");
    const dropzone = document.getElementById("voiceDropzone");
    const card = document.getElementById("activeVoiceRefCard");
    const nameEl = document.getElementById("activeVoiceRefName");
    const playback = document.getElementById("voiceSamplePlayback");
    const useBtn = document.getElementById("useClonedVoiceBtn");
    const previewBtn = document.getElementById("previewClonedVoiceBtn");
    const delBtn = document.getElementById("deleteVoiceSampleBtn");
    const refTextInput = document.getElementById("voiceRefTextInput");

    const hasRef = Boolean(prefs.voice_ref_url);
    if (consentCheck && prefs.voice_ref_consent && hasRef && !consentCheck.checked) {
      consentCheck.checked = true;
    }
    const consented = Boolean(consentCheck?.checked);
    if (uploadBtn) uploadBtn.disabled = !consented;
    if (recBtn) recBtn.disabled = !consented;
    if (dropzone) dropzone.classList.toggle("disabled", !consented);

    if (card) card.hidden = !hasRef;
    if (useBtn) useBtn.hidden = !hasRef;
    if (previewBtn) previewBtn.hidden = !hasRef;
    if (delBtn) delBtn.hidden = !hasRef;

    if (hasRef) {
      if (nameEl) nameEl.textContent = prefs.voice_ref_name || "reference-audio";
      if (playback && playback.getAttribute("src") !== prefs.voice_ref_url) {
        playback.src = prefs.voice_ref_url;
      }
      if (useBtn) {
        useBtn.textContent = prefs.voice_engine === "clone" ? "✓ Cloned Voice Active" : "Use Cloned Voice";
      }
    } else if (playback) {
      playback.removeAttribute("src");
    }

    if (refTextInput && document.activeElement !== refTextInput) {
      refTextInput.value = prefs.voice_ref_text || "";
    }
  }

  function loadBrowserVoices() {
    if (!synth) return;
    browserVoices = synth.getVoices().filter((v) => v.lang && v.lang.toLowerCase().startsWith("en"));
    if (!browserVoices.length) browserVoices = synth.getVoices();
    const sel = document.getElementById("browserVoiceSelect");
    if (!sel) return;
    sel.innerHTML = "";
    browserVoices.forEach((v) => {
      const opt = document.createElement("option");
      opt.value = v.name;
      opt.textContent = `${v.name} (${v.lang})`;
      if (v.name === prefs.browser_voice_name) opt.selected = true;
      sel.appendChild(opt);
    });
  }

  function cleanForSpeech(text) {
    return String(text || "")
      .replace(/```[\s\S]*?```/g, " I've included the code block on screen for you. ")
      .replace(/`([^`]+)`/g, "$1")
      .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
      .replace(/\[\d+\]/g, "")
      .replace(/[#*_~>]+/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  }

  // ---------------- Speech-to-Text (Microphone) ----------------
  function toggleListening() {
    if (isListening) {
      stopListening();
      return;
    }
    if (!SpeechRecognition) {
      callbacks.onToast("Voice input isn't supported in this browser. Try Chrome or Edge, or type your message.", "error");
      return;
    }
    stopSpeaking();

    try {
      recognition = new SpeechRecognition();
      recognition.lang = navigator.language || "en-US";
      recognition.interimResults = true;
      recognition.continuous = false;
      recognition.maxAlternatives = 1;

      let finalTranscript = "";
      recognition.onstart = () => {
        isListening = true;
        setMicButtonsActive(true);
        callbacks.onStateChange("listening");
        callbacks.onTranscriptInterim("Listening... speak naturally.");
        MyAIAvatar.setCaption("Listening to you...");
      };

      recognition.onresult = (event) => {
        let interim = "";
        for (let i = event.resultIndex; i < event.results.length; i++) {
          const piece = event.results[i][0].transcript;
          if (event.results[i].isFinal) finalTranscript += piece + " ";
          else interim += piece;
        }
        const preview = (finalTranscript + interim).trim();
        if (preview) {
          callbacks.onTranscriptInterim(preview);
          MyAIAvatar.setCaption(`“${preview}”`);
        }
      };

      recognition.onerror = (event) => {
        isListening = false;
        setMicButtonsActive(false);
        callbacks.onTranscriptInterim("");
        if (event.error === "not-allowed" || event.error === "service-not-allowed") {
          callbacks.onToast("Microphone permission denied. Please allow mic access in your browser settings.", "error");
        } else if (event.error !== "no-speech" && event.error !== "aborted") {
          callbacks.onToast(`Microphone error: ${event.error}`, "error");
        }
        callbacks.onStateChange("idle");
      };

      recognition.onend = () => {
        isListening = false;
        setMicButtonsActive(false);
        const text = finalTranscript.trim();
        callbacks.onTranscriptInterim("");
        if (text) {
          callbacks.onTranscriptFinal(text);
        } else if (MyAIAvatar.getState() === "listening") {
          callbacks.onStateChange("idle");
        }
      };

      recognition.start();
    } catch (err) {
      isListening = false;
      setMicButtonsActive(false);
      callbacks.onToast(`Could not start microphone: ${err.message}`, "error");
      callbacks.onStateChange("idle");
    }
  }

  function stopListening() {
    if (recognition && isListening) {
      try {
        recognition.stop();
      } catch {
        /* ignore */
      }
    }
    isListening = false;
    setMicButtonsActive(false);
    callbacks.onTranscriptInterim("");
  }

  function setMicButtonsActive(active) {
    ["stageMicBtn", "composerMicBtn"].forEach((id) => {
      const btn = document.getElementById(id);
      if (btn) btn.classList.toggle("recording", active);
    });
  }

  // ---------------- Text-to-Speech (Neural + Browser Fallback) ----------------
  function stopSpeaking() {
    isSpeaking = false;
    if (energyRaf) {
      cancelAnimationFrame(energyRaf);
      energyRaf = null;
    }
    if (boundaryTimer) {
      clearTimeout(boundaryTimer);
      boundaryTimer = null;
    }
    if (activeAudio) {
      try {
        activeAudio.pause();
        activeAudio.currentTime = 0;
      } catch {
        /* ignore */
      }
      activeAudio = null;
    }
    if (activeObjectUrl) {
      URL.revokeObjectURL(activeObjectUrl);
      activeObjectUrl = null;
    }
    if (synth) {
      try {
        synth.cancel();
      } catch {
        /* ignore */
      }
    }
    MyAIAvatar.setEnergy(0);
    const inline = document.getElementById("speakingMiniControl");
    if (inline) inline.hidden = true;
    if (!isListening && MyAIAvatar.getState() === "speaking") {
      callbacks.onStateChange("idle");
    }
  }

  async function speak(text, options = {}) {
    const force = Boolean(options.force);
    if (!force && (prefs.muted || !prefs.auto_speak)) return;

    const spoken = cleanForSpeech(text);
    if (!spoken) return;

    stopListening();
    stopSpeaking();

    const voiceId = options.voiceId || prefs.voice_id;
    const engine = options.engine || prefs.voice_engine;
    const speed = Number(prefs.voice_speed) || 1.0;
    const pitch = Number(prefs.voice_pitch) || 0;

    isSpeaking = true;
    callbacks.onStateChange("speaking");
    MyAIAvatar.setCaption(`“${spoken.slice(0, 220)}${spoken.length > 220 ? "..." : ""}”`);
    const inline = document.getElementById("speakingMiniControl");
    if (inline) inline.hidden = false;

    let activeEngine = engine;
    if (activeEngine === "clone") {
      if (!prefs.voice_ref_url) {
        callbacks.onToast("Upload a WAV/MP3 reference clip in Voice Studio first — using neural voice.", "info");
        activeEngine = "edge";
      } else {
        try {
          callbacks.onToast("Generating speech with your reference voice (free queue may take a few seconds)...", "info");
          const res = await fetch("/api/tts", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ text: spoken, engine: "clone", voice_id: voiceId, speed, pitch }),
          });
          if (!res.ok) {
            const errData = await res.json().catch(() => ({}));
            throw new Error(errData.error || "Cloning engine unavailable");
          }
          const blob = await res.blob();
          if (!isSpeaking) return;
          activeObjectUrl = URL.createObjectURL(blob);
          const audio = new Audio(activeObjectUrl);
          audio.crossOrigin = "anonymous";
          activeAudio = audio;
          attachEnergyAnalyser(audio);

          audio.onended = () => stopSpeaking();
          audio.onerror = () => {
            stopSpeaking();
            speakBrowser(spoken, speed, pitch);
          };
          await audio.play();
          return;
        } catch (err) {
          if (!isSpeaking) return;
          callbacks.onToast(
            err.message || "Free voice-cloning Space is busy — falling back to neural voice.",
            "info"
          );
          activeEngine = "edge";
        }
      }
    }

    if (activeEngine === "edge") {
      try {
        const res = await fetch("/api/tts", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ text: spoken, engine: "edge", voice_id: voiceId, speed, pitch }),
        });
        if (!res.ok) {
          throw new Error("Neural TTS unavailable");
        }
        const blob = await res.blob();
        if (!isSpeaking) return; // cancelled while fetching
        activeObjectUrl = URL.createObjectURL(blob);
        const audio = new Audio(activeObjectUrl);
        audio.crossOrigin = "anonymous";
        activeAudio = audio;
        attachEnergyAnalyser(audio);

        audio.onended = () => stopSpeaking();
        audio.onerror = () => {
          stopSpeaking();
          speakBrowser(spoken, speed, pitch);
        };
        await audio.play();
        return;
      } catch {
        if (!isSpeaking) return;
        callbacks.onToast("Neural voice unavailable right now — using your browser voice.", "info");
      }
    }

    speakBrowser(spoken, speed, pitch);
  }

  function attachEnergyAnalyser(audioEl) {
    try {
      if (!audioCtx) {
        const AudioContext = window.AudioContext || window.webkitAudioContext;
        if (!AudioContext) return;
        audioCtx = new AudioContext();
      }
      if (audioCtx.state === "suspended") audioCtx.resume();
      const source = audioCtx.createMediaElementSource(audioEl);
      analyser = audioCtx.createAnalyser();
      analyser.fftSize = 128;
      source.connect(analyser);
      analyser.connect(audioCtx.destination);

      const data = new Uint8Array(analyser.frequencyBinCount);
      const tick = () => {
        if (!isSpeaking || !activeAudio) return;
        analyser.getByteFrequencyData(data);
        let sum = 0;
        for (let i = 0; i < data.length; i++) sum += data[i];
        const avg = sum / data.length / 170;
        MyAIAvatar.setEnergy(Math.min(1, avg * 1.4));
        energyRaf = requestAnimationFrame(tick);
      };
      energyRaf = requestAnimationFrame(tick);
    } catch {
      // Fallback simulated speaking pulse
      pulseSpeakingEnergy();
    }
  }

  function pulseSpeakingEnergy() {
    if (!isSpeaking) return;
    MyAIAvatar.setEnergy(0.35 + Math.random() * 0.55);
    boundaryTimer = setTimeout(pulseSpeakingEnergy, 140);
  }

  function speakBrowser(spoken, speed, pitchPercent) {
    if (!synth) {
      stopSpeaking();
      callbacks.onToast("Speech synthesis is not available in this browser.", "error");
      return;
    }
    const utter = new SpeechSynthesisUtterance(spoken);
    utter.rate = Math.max(0.6, Math.min(1.6, speed || 1.0));
    utter.pitch = Math.max(0.6, Math.min(1.4, 1 + (Number(pitchPercent) || 0) / 50));

    if (prefs.browser_voice_name) {
      const match = browserVoices.find((v) => v.name === prefs.browser_voice_name);
      if (match) utter.voice = match;
    }

    utter.onstart = () => {
      isSpeaking = true;
      callbacks.onStateChange("speaking");
      pulseSpeakingEnergy();
    };
    utter.onboundary = () => {
      MyAIAvatar.setEnergy(0.5 + Math.random() * 0.5);
    };
    utter.onend = () => stopSpeaking();
    utter.onerror = () => stopSpeaking();
    synth.speak(utter);
  }

  // ---------------- Consent-Based Reference Audio Upload & Recorder ----------------
  async function uploadReferenceAudio(file, filenameOverride = "") {
    const consentCheck = document.getElementById("voiceConsentCheck");
    if (!consentCheck?.checked) {
      callbacks.onToast("Please confirm consent before uploading a reference voice clip.", "error");
      return;
    }
    if (!file) return;
    const validExts = ["wav", "mp3", "m4a", "ogg", "webm", "flac"];
    const name = filenameOverride || file.name || "reference.wav";
    const ext = name.includes(".") ? name.split(".").pop().toLowerCase() : "";
    if (!validExts.includes(ext)) {
      callbacks.onToast("Unsupported format. Upload a WAV, MP3, M4A, OGG, WEBM, or FLAC audio file.", "error");
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      callbacks.onToast("Audio file exceeds the 10 MB limit.", "error");
      return;
    }

    const refText = document.getElementById("voiceRefTextInput")?.value?.trim() || "";
    const form = new FormData();
    form.append("audio", file, name);
    form.append("consent_confirmed", "true");
    if (refText) form.append("ref_text", refText);

    try {
      callbacks.onToast("Uploading reference voice clip...", "info");
      const res = await fetch("/api/voice-reference", { method: "POST", body: form });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Upload failed.");

      if (data.preferences) {
        prefs = { ...prefs, ...data.preferences };
        callbacks.onPrefsChange(data.preferences);
      } else {
        prefs.voice_ref_url = data.voice_ref_url;
        prefs.voice_ref_name = data.voice_ref_name;
        prefs.voice_ref_consent = true;
      }
      syncCloneUI();
      updateVoiceChip();
      callbacks.onToast(
        data.note || "Reference voice uploaded! Click 'Use Cloned Voice' or 'Test Clone' to try it.",
        "success"
      );
    } catch (err) {
      callbacks.onToast(err.message || "Could not upload reference voice clip.", "error");
    }
  }

  function bindVoiceConsentRecorder() {
    const consentCheck = document.getElementById("voiceConsentCheck");
    const uploadBtn = document.getElementById("uploadVoiceFileBtn");
    const fileInput = document.getElementById("voiceRefInput");
    const dropzone = document.getElementById("voiceDropzone");
    const recBtn = document.getElementById("recordVoiceSampleBtn");
    const useBtn = document.getElementById("useClonedVoiceBtn");
    const previewBtn = document.getElementById("previewClonedVoiceBtn");
    const delBtn = document.getElementById("deleteVoiceSampleBtn");
    const refTextInput = document.getElementById("voiceRefTextInput");
    if (!consentCheck) return;

    consentCheck.addEventListener("change", () => syncCloneUI());

    uploadBtn?.addEventListener("click", () => {
      if (consentCheck.checked) fileInput?.click();
    });
    dropzone?.addEventListener("click", () => {
      if (!consentCheck.checked) {
        callbacks.onToast("Check the consent confirmation box first.", "info");
        return;
      }
      fileInput?.click();
    });
    dropzone?.addEventListener("dragover", (e) => {
      e.preventDefault();
      if (consentCheck.checked) dropzone.classList.add("dragover");
    });
    dropzone?.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
    dropzone?.addEventListener("drop", (e) => {
      e.preventDefault();
      dropzone.classList.remove("dragover");
      const file = e.dataTransfer?.files?.[0];
      if (file) uploadReferenceAudio(file);
    });
    fileInput?.addEventListener("change", (e) => {
      const file = e.target.files?.[0];
      if (file) uploadReferenceAudio(file);
      e.target.value = "";
    });

    recBtn?.addEventListener("click", async () => {
      if (mediaRecorder && mediaRecorder.state === "recording") {
        mediaRecorder.stop();
        recBtn.textContent = "Record Sample";
        return;
      }
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        callbacks.onToast("Audio recording isn't supported in this browser.", "error");
        return;
      }
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        sampleChunks = [];
        mediaRecorder = new MediaRecorder(stream);
        mediaRecorder.ondataavailable = (e) => {
          if (e.data && e.data.size > 0) sampleChunks.push(e.data);
        };
        mediaRecorder.onstop = () => {
          stream.getTracks().forEach((t) => t.stop());
          const blob = new Blob(sampleChunks, { type: "audio/webm" });
          if (sampleUrl) URL.revokeObjectURL(sampleUrl);
          sampleUrl = URL.createObjectURL(blob);
          uploadReferenceAudio(blob, "recorded_voice_sample.webm");
        };
        mediaRecorder.start();
        recBtn.textContent = "Stop Recording";
      } catch {
        callbacks.onToast("Microphone permission required to record a reference clip.", "error");
      }
    });

    useBtn?.addEventListener("click", () => {
      if (!prefs.voice_ref_url) return;
      callbacks.onPrefsChange({ voice_engine: "clone" }, true);
      callbacks.onToast("Switched to Custom Cloned Voice engine.", "success");
    });

    previewBtn?.addEventListener("click", () => {
      if (!prefs.voice_ref_url) return;
      speak("Hello! This is a test using your uploaded reference voice clip.", { force: true, engine: "clone" });
    });

    refTextInput?.addEventListener("change", () => {
      callbacks.onPrefsChange({ voice_ref_text: refTextInput.value.trim() }, true);
    });

    delBtn?.addEventListener("click", async () => {
      try {
        const res = await fetch("/api/voice-reference", { method: "DELETE" });
        const data = await res.json();
        if (sampleUrl) URL.revokeObjectURL(sampleUrl);
        sampleUrl = null;
        if (data.preferences) {
          prefs = { ...prefs, ...data.preferences };
          callbacks.onPrefsChange(data.preferences);
        } else {
          prefs.voice_ref_url = "";
          prefs.voice_ref_name = "";
          prefs.voice_ref_text = "";
        }
        syncCloneUI();
        updateVoiceChip();
        callbacks.onToast("Reference voice clip removed.", "info");
      } catch {
        callbacks.onToast("Failed to remove reference voice clip.", "error");
      }
    });
  }

  return {
    init,
    setNeuralVoices,
    setPrefs,
    loadBrowserVoices,
    toggleListening,
    stopListening,
    speak,
    stopSpeaking,
    isSpeaking: () => isSpeaking,
    isListening: () => isListening,
    hasSpeechRecognition: () => Boolean(SpeechRecognition),
  };
})();
