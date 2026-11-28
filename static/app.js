(() => {
  "use strict";

  const form = document.getElementById("translate-form");
  const input = document.getElementById("text-input");
  const submitBtn = document.getElementById("submit-btn");
  const swapBtn = document.getElementById("swap-btn");
  const errorBox = document.getElementById("error-box");
  const resultPlaceholder = document.getElementById("result-placeholder");
  const resultText = document.getElementById("result-text");
  const resultPinyin = document.getElementById("result-pinyin");
  const sourceLang = document.getElementById("source-lang");
  const targetLang = document.getElementById("target-lang");
  const usageLine = document.getElementById("usage-line");
  const charCount = document.getElementById("char-count");
  const copyBtn = document.getElementById("copy-btn");
  const toast = document.getElementById("toast");

  const MAX_CHARS = 750;
  let lastResult = "";
  let copyTimer = null;
  let toastTimer = null;

  function showToast(message) {
    toast.textContent = message;
    toast.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      toast.classList.remove("show");
    }, 2000);
  }

  function showError(message) {
    errorBox.textContent = message;
    errorBox.classList.remove("is-hidden");
  }

  function clearError() {
    errorBox.classList.add("is-hidden");
    errorBox.textContent = "";
  }

  function updateCharCount() {
    const length = input.value.length;
    charCount.textContent = `${length} / ${MAX_CHARS}`;
    charCount.classList.toggle("full", length >= MAX_CHARS);
  }

  function updateSubmitState() {
    submitBtn.disabled = input.value.trim().length === 0;
  }

  // Tukar bahasa tidak bisa dipakai saat sumber = "Deteksi otomatis":
  // dropdown target tidak punya pilihan otomatis, jadi swap lama
  // (source="" -> target="EN", lalu target="" -> fallback "EN")
  // berakhir dengan sumber dan target sama-sama EN lalu error.
  // Tombol dimatikan selama sumber masih otomatis.
  function updateSwapState() {
    const auto = sourceLang.value === "";
    swapBtn.disabled = auto;
    swapBtn.title = auto
      ? "Pilih bahasa sumber dulu untuk menukar bahasa"
      : "Tukar bahasa";
  }

  async function refreshUsage() {
    const fill = document.getElementById("usage-fill");
    const label = document.getElementById("usage-label");
    try {
      const res = await fetch("/usage");
      if (!res.ok) throw new Error();
      const data = await res.json();
      const c = data.character;
      if (!c || typeof c.used !== "number" || typeof c.limit !== "number" || c.limit <= 0) {
        throw new Error();
      }
      const pct = Math.min(100, (c.used / c.limit) * 100);
      fill.style.width = `${pct}%`;
      fill.classList.toggle("is-warn", pct >= 75 && pct < 90);
      fill.classList.toggle("is-crit", pct >= 90);
      label.textContent = "Kuota";
      usageLine.title = `${c.used.toLocaleString("id-ID")} / ${c.limit.toLocaleString("id-ID")} karakter`;
    } catch {
      fill.style.width = "0%";
      fill.classList.remove("is-warn", "is-crit");
      label.textContent = "Kuota: n/a";
      usageLine.title = "";
    }
  }

  function isHanzi(text) {
    return /[\u4e00-\u9fff]/.test(text);
  }

  function renderPinyin() {
    const text = resultText.textContent;
    const show = targetLang.value === "ZH" && isHanzi(text) && window.pinyinPro;
    if (!show) {
      resultPinyin.hidden = true;
      resultPinyin.textContent = "";
      return;
    }
    const lines = text.split("\n").map((line) => window.pinyinPro.pinyin(line));
    const cleaned = lines.join("\n").replace(/\s+([，。？！、；：])/g, "$1");
    resultPinyin.textContent = cleaned;
    resultPinyin.hidden = false;
  }

  function setResult(text) {
    lastResult = text;
    resultText.textContent = text;
    resultText.hidden = false;
    resultPlaceholder.hidden = true;
    renderPinyin();
  }

  function clearResult() {
    lastResult = "";
    resultText.hidden = true;
    resultPlaceholder.hidden = false;
    resultPinyin.hidden = true;
    resultPinyin.textContent = "";
    resetCopyIcon();
  }

  function resetCopyIcon() {
    if (copyTimer) clearTimeout(copyTimer);
    copyTimer = null;
    copyBtn.classList.remove("copied");
  }

  async function copyResultText() {
    const text = resultText.textContent;
    if (!text) return;

    let copied = false;
    if (navigator.clipboard && window.isSecureContext) {
      try {
        await navigator.clipboard.writeText(text);
        copied = true;
      } catch {
        copied = false;
      }
    }
    if (!copied) {
      const helper = document.createElement("textarea");
      helper.value = text;
      helper.setAttribute("readonly", "");
      helper.style.position = "absolute";
      helper.style.left = "-9999px";
      document.body.appendChild(helper);
      helper.select();
      try {
        copied = document.execCommand("copy");
      } catch {
        copied = false;
      }
      helper.remove();
    }

    if (copied) {
      copyBtn.classList.add("copied");
      clearTimeout(copyTimer);
      copyTimer = setTimeout(resetCopyIcon, 1500);
      showToast("Teks sudah tersalin");
    }
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearError();

    const text = input.value.trim();
    if (!text) return;

    const src = sourceLang.value;
    const tgt = targetLang.value;
    if (src && src === tgt) {
      showError("Pilih bahasa sumber dan target yang berbeda.");
      return;
    }

    const payload = {
      text,
      source_lang: src || null,
      target_lang: tgt,
    };

    submitBtn.disabled = true;
    const originalLabel = submitBtn.textContent;
    submitBtn.textContent = "Menerjemahkan…";

    try {
      const res = await fetch("/translate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });

      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        // Pydantic 422 mengembalikan detail sebagai array [{msg, ...}],
        // sementara error app mengembalikan string. Samakan jadi string.
        const detail = data.detail;
        const message = Array.isArray(detail)
          ? detail.map((d) => d.msg || d).join("; ")
          : detail;
        throw new Error(message || "Terjadi kesalahan tak dikenal.");
      }

      setResult(data.translation);
      resetCopyIcon();
      await refreshUsage();
    } catch (err) {
      clearResult();
      showError(err.message);
    } finally {
      submitBtn.textContent = originalLabel;
      updateSubmitState();
    }
  });

  swapBtn.addEventListener("click", () => {
    // Guard ganda selain tombol disabled: jangan swap dari auto.
    if (!sourceLang.value) return;
    const tmp = sourceLang.value;
    sourceLang.value = targetLang.value;
    targetLang.value = tmp;
    updateSwapState();

    if (lastResult && input.value.trim()) {
      input.value = lastResult;
      clearResult();
      updateCharCount();
      form.requestSubmit();
    }
  });

  sourceLang.addEventListener("change", updateSwapState);

  copyBtn.addEventListener("click", copyResultText);

  input.addEventListener("input", () => {
    updateCharCount();
    updateSubmitState();
  });

  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
      event.preventDefault();
      form.requestSubmit();
    }
  });

  updateCharCount();
  updateSubmitState();
  updateSwapState();
  refreshUsage();
})();
