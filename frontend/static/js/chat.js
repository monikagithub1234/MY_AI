/* Conversation history, message rendering, web source citations, and send/regenerate logic */
window.MyAIChat = (() => {
  let activeConversationId = null;
  let conversations = [];
  let isBusy = false;
  let forceWebSearch = false;
  let assistantName = "MY AI";
  let lastFailedPayload = null;

  let callbacks = {
    onStateChange: () => {},
    onAssistantReply: () => {},
    onToast: () => {},
  };

  function init(opts = {}) {
    callbacks = { ...callbacks, ...opts };
    bindEvents();
  }

  function setAssistantName(name) {
    assistantName = name || "MY AI";
  }

  function setConversations(list) {
    conversations = Array.isArray(list) ? list : [];
    renderConversationList();
  }

  function formatTime(iso) {
    if (!iso) return "";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return "";
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }

  function formatShortDate(iso) {
    if (!iso) return "";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return "";
    const today = new Date();
    if (d.toDateString() === today.toDateString()) return formatTime(iso);
    return d.toLocaleDateString([], { month: "short", day: "numeric" });
  }

  function bindEvents() {
    const form = document.getElementById("chatForm");
    const input = document.getElementById("messageInput");
    const webBtn = document.getElementById("webSearchToggle");
    const scrollContainer = document.getElementById("chatMessages");
    const scrollBottomBtn = document.getElementById("scrollBottomBtn");
    const searchInput = document.getElementById("conversationSearch");

    if (form) {
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        sendMessage(input.value, "text");
      });
    }

    if (input) {
      input.addEventListener("input", autoResizeInput);
      input.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
          e.preventDefault();
          sendMessage(input.value, "text");
        }
      });
    }

    if (webBtn) {
      webBtn.addEventListener("click", () => {
        forceWebSearch = !forceWebSearch;
        webBtn.classList.toggle("active", forceWebSearch);
        webBtn.setAttribute("aria-pressed", String(forceWebSearch));
        callbacks.onToast(
          forceWebSearch ? "Live Web Search enabled for next messages." : "Live Web Search set back to Auto.",
          "info"
        );
      });
    }

    if (scrollContainer && scrollBottomBtn) {
      scrollContainer.addEventListener("scroll", () => {
        const distFromBottom = scrollContainer.scrollHeight - scrollContainer.scrollTop - scrollContainer.clientHeight;
        scrollBottomBtn.hidden = distFromBottom < 140;
      });
      scrollBottomBtn.addEventListener("click", () => scrollToBottom(true));
    }

    if (searchInput) {
      let timer = null;
      searchInput.addEventListener("input", () => {
        clearTimeout(timer);
        timer = setTimeout(() => fetchConversations(searchInput.value), 200);
      });
    }

    // Delegated quick-prompt cards
    document.getElementById("chatMessages")?.addEventListener("click", (e) => {
      const card = e.target.closest(".prompt-card");
      if (card) {
        const prompt = card.dataset.prompt || "";
        const web = card.dataset.web === "true";
        sendMessage(prompt, "text", web ? true : null);
        return;
      }
      const copyCodeBtn = e.target.closest(".copy-code-btn");
      if (copyCodeBtn) {
        const code = copyCodeBtn.closest(".code-block")?.querySelector("code")?.textContent || "";
        copyText(code, "Code copied!");
      }
    });
  }

  function autoResizeInput() {
    const input = document.getElementById("messageInput");
    if (!input) return;
    input.style.height = "auto";
    input.style.height = `${Math.min(input.scrollHeight, 160)}px`;
  }

  function scrollToBottom(smooth = false) {
    const el = document.getElementById("chatMessages");
    if (!el) return;
    el.scrollTo({ top: el.scrollHeight, behavior: smooth ? "smooth" : "auto" });
  }

  async function copyText(text, okMsg = "Copied!") {
    try {
      await navigator.clipboard.writeText(text);
      callbacks.onToast(okMsg, "success");
    } catch {
      callbacks.onToast("Copy failed — select text manually.", "error");
    }
  }

  async function fetchConversations(query = "") {
    const q = query ? `?q=${encodeURIComponent(query)}` : "";
    const res = await fetch(`/api/conversations${q}`);
    if (!res.ok) return;
    const data = await res.json();
    setConversations(data.conversations || []);
  }

  function renderConversationList() {
    const listEl = document.getElementById("conversationList");
    if (!listEl) return;
    listEl.innerHTML = "";
    if (!conversations.length) {
      const empty = document.createElement("div");
      empty.className = "empty-list-hint";
      empty.textContent = "Your conversations will appear here.";
      listEl.appendChild(empty);
      return;
    }

    conversations.forEach((conv) => {
      const item = document.createElement("div");
      item.className = `conv-item${conv.id === activeConversationId ? " active" : ""}`;
      item.setAttribute("role", "listitem");

      const meta = document.createElement("div");
      meta.className = "conv-meta";
      meta.innerHTML = `
        <div class="conv-title">${MyAIMarkdown.escapeHtml(conv.title || "Conversation")}</div>
        <div class="conv-time">${MyAIMarkdown.escapeHtml(formatShortDate(conv.updated_at))}</div>
      `;

      const delBtn = document.createElement("button");
      delBtn.className = "conv-del-btn";
      delBtn.type = "button";
      delBtn.title = "Delete conversation";
      delBtn.innerHTML = `<svg viewBox="0 0 24 24"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6"/></svg>`;
      delBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        deleteConversation(conv.id);
      });

      item.appendChild(meta);
      item.appendChild(delBtn);
      item.addEventListener("click", () => loadConversation(conv.id));
      listEl.appendChild(item);
    });
  }

  async function loadConversation(id) {
    MyAIVoice.stopSpeaking();
    const res = await fetch(`/api/conversations/${encodeURIComponent(id)}`);
    if (!res.ok) {
      callbacks.onToast("Could not load conversation.", "error");
      return;
    }
    const data = await res.json();
    activeConversationId = id;
    updateActiveTitle(data.conversation?.title || "Conversation");
    renderMessages(data.messages || []);
    renderConversationList();
    // Close mobile sidebar if open
    document.getElementById("sidebar")?.classList.remove("open");
    const backdrop = document.getElementById("sidebarBackdrop");
    if (backdrop) backdrop.hidden = true;
  }

  function startNewConversation() {
    MyAIVoice.stopSpeaking();
    activeConversationId = null;
    updateActiveTitle("Personal AI Humanoid");
    const container = document.getElementById("chatMessages");
    if (container) {
      Array.from(container.querySelectorAll(".msg-row")).forEach((n) => n.remove());
      const welcome = document.getElementById("welcomeView");
      if (welcome) welcome.hidden = false;
    }
    const regenBtn = document.getElementById("regenerateBtn");
    if (regenBtn) regenBtn.hidden = true;
    renderConversationList();
  }

  function updateActiveTitle(title) {
    const el = document.getElementById("activeChatTitle");
    if (el) el.textContent = title;
  }

  function renderMessages(messages) {
    const container = document.getElementById("chatMessages");
    const welcome = document.getElementById("welcomeView");
    if (!container) return;
    Array.from(container.querySelectorAll(".msg-row")).forEach((n) => n.remove());
    if (!messages.length) {
      if (welcome) welcome.hidden = false;
      const regenBtn = document.getElementById("regenerateBtn");
      if (regenBtn) regenBtn.hidden = true;
      return;
    }
    if (welcome) welcome.hidden = true;
    messages.forEach((m) => appendMessageElement(m));
    const hasAssistant = messages.some((m) => m.role === "assistant");
    const regenBtn = document.getElementById("regenerateBtn");
    if (regenBtn) regenBtn.hidden = !hasAssistant;
    scrollToBottom(false);
  }

  function appendMessageElement(msg, opts = {}) {
    const container = document.getElementById("chatMessages");
    const welcome = document.getElementById("welcomeView");
    if (!container) return null;
    if (welcome) welcome.hidden = true;

    const row = document.createElement("div");
    row.className = `msg-row ${msg.role}${opts.isError ? " error" : ""}`;
    if (msg.id) row.dataset.msgId = msg.id;

    const head = document.createElement("div");
    head.className = "msg-head";
    const author = msg.role === "user" ? (msg.input_mode === "voice" ? "You (Voice)" : "You") : assistantName;
    let headHtml = `<span class="msg-author">${MyAIMarkdown.escapeHtml(author)}</span>`;
    if (msg.role === "assistant" && msg.provider) {
      headHtml += `<span class="msg-provider-tag">${MyAIMarkdown.escapeHtml(msg.provider)}</span>`;
    }
    if (msg.created_at) {
      headHtml += `<span>${MyAIMarkdown.escapeHtml(formatTime(msg.created_at))}</span>`;
    }
    head.innerHTML = headHtml;
    row.appendChild(head);

    const bubble = document.createElement("div");
    bubble.className = "msg-bubble";
    if (opts.isTyping) {
      bubble.innerHTML = `<div class="typing-indicator"><span></span><span></span><span></span></div>`;
    } else {
      bubble.innerHTML = MyAIMarkdown.render(msg.content);
    }
    row.appendChild(bubble);

    // Verified live web sources
    if (Array.isArray(msg.sources) && msg.sources.length) {
      const box = document.createElement("div");
      box.className = "sources-box";
      box.innerHTML = `<div class="sources-title">Verified Live Web Sources</div>`;
      const links = document.createElement("div");
      links.className = "source-links";
      msg.sources.forEach((s, idx) => {
        const a = document.createElement("a");
        a.className = "source-chip";
        a.href = s.url;
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        a.title = s.title;
        a.textContent = `[${idx + 1}] ${s.domain || s.title}`;
        links.appendChild(a);
      });
      box.appendChild(links);
      row.appendChild(box);
    }

    // Action buttons for completed assistant messages
    if (msg.role === "assistant" && !opts.isTyping && !opts.isError) {
      const actions = document.createElement("div");
      actions.className = "msg-actions";

      const speakBtn = document.createElement("button");
      speakBtn.type = "button";
      speakBtn.className = "msg-act-btn";
      speakBtn.innerHTML = `<svg viewBox="0 0 24 24"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/></svg><span>Speak</span>`;
      speakBtn.addEventListener("click", () => MyAIVoice.speak(msg.content, { force: true }));

      const copyBtn = document.createElement("button");
      copyBtn.type = "button";
      copyBtn.className = "msg-act-btn";
      copyBtn.innerHTML = `<svg viewBox="0 0 24 24"><rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg><span>Copy</span>`;
      copyBtn.addEventListener("click", () => copyText(msg.content, "Response copied!"));

      actions.appendChild(speakBtn);
      actions.appendChild(copyBtn);
      row.appendChild(actions);
    }

    // Retry button for error bubbles
    if (opts.isError && lastFailedPayload) {
      const actions = document.createElement("div");
      actions.className = "msg-actions";
      const retryBtn = document.createElement("button");
      retryBtn.type = "button";
      retryBtn.className = "msg-act-btn";
      retryBtn.textContent = "↻ Retry";
      retryBtn.addEventListener("click", () => {
        row.remove();
        const saved = lastFailedPayload;
        lastFailedPayload = null;
        sendMessage(saved.text, saved.inputMode, saved.useWeb);
      });
      actions.appendChild(retryBtn);
      row.appendChild(actions);
    }

    container.appendChild(row);
    scrollToBottom(true);
    return row;
  }

  async function sendMessage(rawText, inputMode = "text", explicitWeb = null) {
    const text = String(rawText || "").trim();
    if (!text || isBusy) return;

    const input = document.getElementById("messageInput");
    const sendBtn = document.getElementById("sendBtn");
    if (input) {
      input.value = "";
      autoResizeInput();
    }

    isBusy = true;
    if (sendBtn) sendBtn.disabled = true;
    MyAIVoice.stopSpeaking();
    callbacks.onStateChange("thinking");
    MyAIAvatar.setCaption("Thinking through your question...");

    const useWeb = explicitWeb !== null ? explicitWeb : forceWebSearch ? true : null;
    appendMessageElement({
      role: "user",
      content: text,
      input_mode: inputMode,
      created_at: new Date().toISOString(),
    });
    const typingEl = appendMessageElement({ role: "assistant", content: "" }, { isTyping: true });

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: text,
          conversation_id: activeConversationId,
          input_mode: inputMode,
          use_web_search: useWeb,
        }),
      });
      const data = await res.json();
      typingEl?.remove();

      if (!res.ok) {
        lastFailedPayload = { text, inputMode, useWeb };
        appendMessageElement(
          { role: "assistant", content: data.error || "Could not get a response. Please try again." },
          { isError: true }
        );
        callbacks.onStateChange("error");
        MyAIAvatar.setCaption("Oops — I ran into an issue. Check the message for details.");
        return;
      }

      activeConversationId = data.conversation?.id || activeConversationId;
      updateActiveTitle(data.conversation?.title || "Conversation");
      appendMessageElement(data.assistant_message);
      const regenBtn = document.getElementById("regenerateBtn");
      if (regenBtn) regenBtn.hidden = false;

      if (data.failover_note) {
        callbacks.onToast(data.failover_note, "info");
      }
      fetchConversations();
      callbacks.onAssistantReply(data.assistant_message);
    } catch (err) {
      typingEl?.remove();
      lastFailedPayload = { text, inputMode, useWeb };
      appendMessageElement(
        { role: "assistant", content: `Network error: ${err.message}. Check your connection and retry.` },
        { isError: true }
      );
      callbacks.onStateChange("error");
    } finally {
      isBusy = false;
      if (sendBtn) sendBtn.disabled = false;
    }
  }

  async function regenerateLast() {
    if (!activeConversationId || isBusy) return;
    isBusy = true;
    MyAIVoice.stopSpeaking();
    callbacks.onStateChange("thinking");

    const rows = document.querySelectorAll("#chatMessages .msg-row.assistant");
    if (rows.length) rows[rows.length - 1].remove();
    const typingEl = appendMessageElement({ role: "assistant", content: "" }, { isTyping: true });

    try {
      const res = await fetch("/api/chat/regenerate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          conversation_id: activeConversationId,
          use_web_search: forceWebSearch ? true : null,
        }),
      });
      const data = await res.json();
      typingEl?.remove();
      if (!res.ok) {
        appendMessageElement({ role: "assistant", content: data.error || "Regeneration failed." }, { isError: true });
        callbacks.onStateChange("error");
        return;
      }
      appendMessageElement(data.assistant_message);
      callbacks.onAssistantReply(data.assistant_message);
    } catch (err) {
      typingEl?.remove();
      appendMessageElement({ role: "assistant", content: `Network error: ${err.message}` }, { isError: true });
      callbacks.onStateChange("error");
    } finally {
      isBusy = false;
    }
  }

  async function deleteConversation(id) {
    const res = await fetch(`/api/conversations/${encodeURIComponent(id)}`, { method: "DELETE" });
    if (!res.ok) {
      callbacks.onToast("Could not delete conversation.", "error");
      return;
    }
    if (activeConversationId === id) startNewConversation();
    fetchConversations();
    callbacks.onToast("Conversation deleted.", "info");
  }

  async function clearCurrentConversation() {
    if (!activeConversationId) {
      startNewConversation();
      return;
    }
    const res = await fetch(`/api/conversations/${encodeURIComponent(activeConversationId)}/clear`, {
      method: "POST",
    });
    if (!res.ok) {
      callbacks.onToast("Could not clear chat.", "error");
      return;
    }
    renderMessages([]);
    fetchConversations();
    callbacks.onToast("Chat cleared.", "info");
  }

  async function clearAllConversations() {
    const res = await fetch("/api/conversations", { method: "DELETE" });
    if (!res.ok) {
      callbacks.onToast("Failed to clear history.", "error");
      return;
    }
    startNewConversation();
    fetchConversations();
    callbacks.onToast("All conversations deleted.", "info");
  }

  return {
    init,
    setAssistantName,
    setConversations,
    fetchConversations,
    startNewConversation,
    loadConversation,
    sendMessage,
    regenerateLast,
    clearCurrentConversation,
    clearAllConversations,
  };
})();
