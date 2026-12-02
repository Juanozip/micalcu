"use strict";

(() => {
  const $ = (sel) => document.querySelector(sel);
  const exprEl = $("#expr");
  const resultEl = $("#result");
  const statusEl = $("#status");
  const angleBadge = $("#angleBadge");
  const angleKey = $("#angleKey");
  const secondBadge = $("#secondBadge");
  const secondKey = $("#secondKey");
  const historyEl = $("#history");
  const historyEmpty = $("#historyEmpty");

  const state = {
    angleMode: load("angleMode", "deg"),
    second: false,
    ans: 0,
    justEvaluated: false,
  };

  // ---------------- Utilidades ----------------
  function load(key, fallback) {
    try { return localStorage.getItem(key) ?? fallback; } catch { return fallback; }
  }
  function save(key, value) {
    try { localStorage.setItem(key, value); } catch { /* sin almacenamiento */ }
  }

  async function api(path, options = {}) {
    const res = await fetch(path, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    if (res.status === 204) return null;
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const detail = Array.isArray(data.detail) ? data.detail[0]?.msg : data.detail;
      throw new Error(detail || `Error ${res.status}`);
    }
    return data;
  }

  // ---------------- Entrada ----------------
  function insert(text) {
    const isOperator = /^[+\-−×÷^%!,]/.test(text) || text.startsWith("^");
    // Tras "=", un operador continúa con el resultado; otra cosa empieza de cero.
    if (state.justEvaluated) {
      exprEl.value = isOperator ? "ans" : "";
      state.justEvaluated = false;
    }
    const start = exprEl.selectionStart ?? exprEl.value.length;
    const end = exprEl.selectionEnd ?? exprEl.value.length;
    exprEl.value = exprEl.value.slice(0, start) + text + exprEl.value.slice(end);
    const pos = start + text.length;
    exprEl.setSelectionRange(pos, pos);
    onInputChanged();
  }

  function backspace() {
    state.justEvaluated = false;
    const start = exprEl.selectionStart ?? exprEl.value.length;
    const end = exprEl.selectionEnd ?? exprEl.value.length;
    if (start !== end) {
      exprEl.value = exprEl.value.slice(0, start) + exprEl.value.slice(end);
      exprEl.setSelectionRange(start, start);
    } else if (start > 0) {
      // Borra funciones completas, p. ej. "sin(" de una vez
      const before = exprEl.value.slice(0, start);
      const m = before.match(/(asin|acos|atan|sinh|cosh|tanh|sin|cos|tan|ln|log|exp|abs|root|ncr|npr|sqrt|cbrt|fact|ans|phi|pi)\(?$/);
      const cut = m ? m[0].length : 1;
      exprEl.value = before.slice(0, -cut) + exprEl.value.slice(start);
      exprEl.setSelectionRange(start - cut, start - cut);
    }
    onInputChanged();
  }

  function clearAll() {
    exprEl.value = "";
    state.justEvaluated = false;
    showResult("0");
    setStatus("");
  }

  function setStatus(msg) { statusEl.textContent = msg; }

  function showResult(text, kind = "") {
    resultEl.textContent = text;
    resultEl.className = "result" + (kind ? " " + kind : "");
  }

  // ---------------- Vista previa en vivo ----------------
  let previewTimer = null;
  let previewSeq = 0;

  function onInputChanged() {
    setStatus("");
    clearTimeout(previewTimer);
    const expr = exprEl.value.trim();
    if (!expr) { showResult("0"); return; }
    previewTimer = setTimeout(() => preview(expr), 220);
  }

  async function preview(expr) {
    const seq = ++previewSeq;
    try {
      const data = await calc(expr, false);
      if (seq === previewSeq && exprEl.value.trim() === expr) {
        showResult(data.formatted, "preview");
      }
    } catch {
      if (seq === previewSeq) showResult("", "preview");
    }
  }

  function calc(expression, record) {
    return api(record ? "/api/evaluate" : "/api/evaluate?preview=true", {
      method: "POST",
      body: JSON.stringify({ expression, angle_mode: state.angleMode, ans: state.ans }),
    });
  }

  async function equals() {
    const expr = exprEl.value.trim();
    if (!expr) return;
    clearTimeout(previewTimer);
    previewSeq++;
    try {
      const data = await calc(expr, true);
      state.ans = data.result;
      state.justEvaluated = true;
      showResult(data.formatted, "pop");
      setStatus("");
      refreshHistory();
    } catch (err) {
      showResult(err.message, "error");
    }
  }

  // ---------------- Modos ----------------
  function renderAngle() {
    const label = state.angleMode.toUpperCase();
    angleBadge.textContent = label;
    angleKey.textContent = label;
  }

  function toggleAngle() {
    state.angleMode = state.angleMode === "deg" ? "rad" : "deg";
    save("angleMode", state.angleMode);
    renderAngle();
    onInputChanged();
  }

  function toggleSecond(force) {
    state.second = typeof force === "boolean" ? force : !state.second;
    secondKey.classList.toggle("active", state.second);
    secondBadge.hidden = !state.second;
    document.querySelectorAll(".key[data-insert2]").forEach((btn) => {
      if (!btn.dataset.label1) btn.dataset.label1 = btn.dataset.label || btn.textContent;
      btn.textContent = state.second ? btn.dataset.label2 : btn.dataset.label1;
    });
  }

  // ---------------- Historial ----------------
  async function refreshHistory() {
    try {
      const items = await api("/api/history?limit=30");
      historyEl.innerHTML = "";
      historyEmpty.hidden = items.length > 0;
      for (const item of items) {
        const li = document.createElement("li");
        li.tabIndex = 0;
        li.title = "Usar este resultado";
        li.innerHTML = `<span class="h-mode"></span><span class="h-expr"></span><span class="h-res"></span>`;
        li.querySelector(".h-mode").textContent = item.angle_mode.toUpperCase();
        li.querySelector(".h-expr").textContent = item.expression + " =";
        li.querySelector(".h-res").textContent = item.formatted;
        const use = () => {
          state.justEvaluated = false;
          insert(item.formatted);
          exprEl.focus();
        };
        li.addEventListener("click", use);
        li.addEventListener("keydown", (e) => { if (e.key === "Enter") use(); });
        historyEl.appendChild(li);
      }
    } catch {
      historyEmpty.hidden = false;
      historyEmpty.textContent = "No se pudo cargar el historial.";
    }
  }

  async function loadFunctions() {
    try {
      const fns = await api("/api/functions");
      const list = $("#fnList");
      for (const f of fns) {
        const div = document.createElement("div");
        div.innerHTML = "<code></code> — <span></span>";
        div.querySelector("code").textContent = f.name;
        div.querySelector("span").textContent = f.description;
        list.appendChild(div);
      }
    } catch { /* opcional */ }
  }

  // ---------------- Tema ----------------
  function applyTheme(theme) {
    if (theme) document.documentElement.dataset.theme = theme;
    else delete document.documentElement.dataset.theme;
  }
  $("#themeToggle").addEventListener("click", () => {
    const current = document.documentElement.dataset.theme
      || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
    const next = current === "dark" ? "light" : "dark";
    applyTheme(next);
    save("theme", next);
  });
  applyTheme(load("theme", ""));

  // ---------------- Eventos ----------------
  $("#keys").addEventListener("click", (e) => {
    const btn = e.target.closest(".key");
    if (!btn) return;
    const action = btn.dataset.action;
    if (action === "equals") equals();
    else if (action === "clear") clearAll();
    else if (action === "backspace") backspace();
    else if (action === "angle") toggleAngle();
    else if (action === "second") toggleSecond();
    else if (btn.dataset.insert !== undefined) {
      const text = state.second && btn.dataset.insert2 ? btn.dataset.insert2 : btn.dataset.insert;
      insert(text);
      if (state.second) toggleSecond(false);
    }
    // Mantener el foco en la expresión en escritorio sin abrir teclado en móvil
    if (matchMedia("(pointer: fine)").matches) exprEl.focus();
  });

  exprEl.addEventListener("input", () => { state.justEvaluated = false; onInputChanged(); });
  exprEl.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || (e.key === "=" && !e.shiftKey)) { e.preventDefault(); equals(); }
    else if (e.key === "Escape") { e.preventDefault(); clearAll(); }
    else if (state.justEvaluated && e.key.length === 1 && !e.ctrlKey && !e.metaKey) {
      e.preventDefault();
      insert(e.key === "*" ? "×" : e.key === "/" ? "÷" : e.key);
    }
  });

  $("#clearHistory").addEventListener("click", async () => {
    await api("/api/history", { method: "DELETE" }).catch(() => {});
    refreshHistory();
  });

  renderAngle();
  refreshHistory();
  loadFunctions();
  exprEl.focus();
})();
