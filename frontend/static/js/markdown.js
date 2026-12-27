/* Safe zero-dependency Markdown renderer (strict HTML escaping to prevent XSS) */
window.MyAIMarkdown = (() => {
  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatInline(raw) {
    let s = escapeHtml(raw);
    // Inline code
    s = s.replace(/`([^`\n]+)`/g, '<code class="inline-code">$1</code>');
    // Safe http/https links
    s = s.replace(
      /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
      '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>'
    );
    // Bold & italic
    s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    s = s.replace(/\*([^*\n]+)\*/g, "<em>$1</em>");
    return s;
  }

  function render(markdown) {
    const text = String(markdown || "").replace(/\r\n/g, "\n");
    const blocks = [];
    const fenceRegex = /```([a-zA-Z0-9_+#.-]*)\n?([\s\S]*?)```/g;
    let lastIndex = 0;
    let match;

    while ((match = fenceRegex.exec(text)) !== null) {
      if (match.index > lastIndex) {
        blocks.push({ type: "text", content: text.slice(lastIndex, match.index) });
      }
      blocks.push({
        type: "code",
        lang: (match[1] || "code").toLowerCase(),
        content: match[2].replace(/\n$/, ""),
      });
      lastIndex = fenceRegex.lastIndex;
    }
    if (lastIndex < text.length) {
      blocks.push({ type: "text", content: text.slice(lastIndex) });
    }

    return blocks
      .map((block) => {
        if (block.type === "code") {
          const safeLang = escapeHtml(block.lang);
          const safeCode = escapeHtml(block.content);
          return `
            <div class="code-block">
              <div class="code-block-header">
                <span>${safeLang}</span>
                <button type="button" class="copy-code-btn">Copy</button>
              </div>
              <pre><code>${safeCode}</code></pre>
            </div>`;
        }
        return renderTextBlock(block.content);
      })
      .join("");
  }

  function renderTextBlock(raw) {
    const lines = raw.split("\n");
    const out = [];
    let listType = null;

    const closeList = () => {
      if (listType) {
        out.push(`</${listType}>`);
        listType = null;
      }
    };

    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed) {
        closeList();
        continue;
      }

      const heading = trimmed.match(/^(#{1,3})\s+(.*)$/);
      if (heading) {
        closeList();
        const level = heading[1].length;
        out.push(`<h${level}>${formatInline(heading[2])}</h${level}>`);
        continue;
      }

      const quote = trimmed.match(/^>\s?(.*)$/);
      if (quote) {
        closeList();
        out.push(`<blockquote>${formatInline(quote[1])}</blockquote>`);
        continue;
      }

      const ul = trimmed.match(/^[-*•]\s+(.*)$/);
      if (ul) {
        if (listType !== "ul") {
          closeList();
          out.push("<ul>");
          listType = "ul";
        }
        out.push(`<li>${formatInline(ul[1])}</li>`);
        continue;
      }

      const ol = trimmed.match(/^\d+\.\s+(.*)$/);
      if (ol) {
        if (listType !== "ol") {
          closeList();
          out.push("<ol>");
          listType = "ol";
        }
        out.push(`<li>${formatInline(ol[1])}</li>`);
        continue;
      }

      closeList();
      out.push(`<p>${formatInline(trimmed)}</p>`);
    }

    closeList();
    return out.join("");
  }

  return { render, escapeHtml };
})();
