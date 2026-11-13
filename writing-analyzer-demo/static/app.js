"use strict";

const MAX_CHARS = 8000;
const MAX_NOTE_CHARS = 2000;
const roundsEl = document.getElementById("rounds");
const statusEl = document.getElementById("status");
const tipEl = document.getElementById("tip");
const reduceMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

// rounds[i] = { n, text, state: "draft" | "reviewed", marks, missing, notes, responses, selected, locked, el }
const rounds = [];

// One random id per visit; it ties saved rounds together and identifies no one.
const sessionId = crypto.randomUUID();

function h(tag, props = {}, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (v === false || v == null) continue;
    if (k === "class") el.className = v;
    else if (k === "text") el.textContent = v;
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) if (kid != null) el.append(kid);
  return el;
}

function autoGrow(ta) {
  ta.style.height = "auto";
  ta.style.height = Math.max(288, ta.scrollHeight) + "px";
}

/* ---------- status pill ---------- */
function renderStatus() {
  const reviewed = rounds.filter((r) => r.state === "reviewed").length;
  const drafting = rounds.find((r) => r.state === "draft");
  statusEl.replaceChildren();
  if (reviewed) statusEl.append(h("b", { text: `Round ${reviewed} reviewed` }), " · ");
  if (drafting) statusEl.append(`Round ${drafting.n} drafting`);
}

/* ---------- tooltip (hover and focus; click opens the note too) ---------- */
function showTip(mark, text) {
  tipEl.textContent = text;
  tipEl.hidden = false;
  const r = mark.getBoundingClientRect();
  const w = tipEl.offsetWidth;
  tipEl.style.left = Math.max(8, Math.min(r.left, innerWidth - w - 8)) + "px";
  tipEl.style.top = r.bottom + 6 + "px";
  mark.setAttribute("aria-describedby", "tip");
}
function hideTip() {
  tipEl.hidden = true;
  document.querySelectorAll("[aria-describedby='tip']").forEach((e) => e.removeAttribute("aria-describedby"));
}
document.addEventListener("keydown", (e) => { if (e.key === "Escape") hideTip(); });
addEventListener("scroll", hideTip, { passive: true });

/* ---------- reviewed round ---------- */
function paperWithMarks(round) {
  const text = round.text;
  const box = h("div", { class: "paper-text", role: "group", "aria-label": `Round ${round.n} draft, read only` });
  let pos = 0;
  for (const m of round.marks) {
    if (m.start > pos) box.append(text.slice(pos, m.start));
    const label = m.kind === "question" ? "Question" : "Suggested cut";
    const btn = h(
      "button",
      {
        type: "button",
        class: "mark " + (m.kind === "question" ? "q" : "cut"),
        "aria-pressed": String(round.selected === m.id),
        "aria-label": `${label} ${m.id}: ${text.slice(m.start, m.end)}`,
        onclick: () => selectMark(round, m.id, true),
        onmouseenter: (e) => showTip(e.currentTarget, m.message),
        onmouseleave: hideTip,
        onfocus: (e) => showTip(e.currentTarget, m.message),
        onblur: hideTip,
      },
      text.slice(m.start, m.end),
      h("span", { class: "badge " + (m.kind === "question" ? "q" : "cut"), "aria-hidden": "true", text: m.id })
    );
    box.append(btn);
    pos = m.end;
  }
  if (pos < text.length) box.append(text.slice(pos));
  return h("div", { class: "paper" }, box);
}

function markNote(round, m) {
  const q = m.kind === "question";
  const open = round.selected === m.id;
  const cls = q ? "q" : "cut";
  const quote = round.text.slice(m.start, m.end);
  const readonly = round.locked;
  const head = h(
    "button",
    { type: "button", class: "note-head", "aria-expanded": String(open), "aria-controls": `note-${round.n}-${m.id}`, onclick: () => selectMark(round, open ? null : m.id, false, m.id) },
    h("span", { class: "badge " + cls, "aria-hidden": "true", text: m.id, style: "margin:0" }),
    h("span", { class: "note-kind", text: q ? "Question" : "Suggested cut" }),
    !open ? h("span", { class: "note-quote " + cls, text: quote }) : null,
    h("span", { class: "note-toggle", text: open ? "Open ▾" : "Open ▸" })
  );
  const el = h("section", { class: `note ${cls}${open ? " open" : ""}`, "data-mark": m.id }, head);
  if (open) {
    const ta = h("textarea", {
      class: "field", id: `field-${round.n}-${m.id}`, "aria-label": `Your note on mark ${m.id}`,
      placeholder: readonly ? "" : "Write a note…", readonly: readonly, maxlength: MAX_NOTE_CHARS,
    });
    ta.value = round.notes[m.id] || "";
    ta.addEventListener("input", () => { round.notes[m.id] = ta.value; notesChanged(round); });
    el.append(
      h("div", { class: "note-body", id: `note-${round.n}-${m.id}` },
        h("span", { class: "note-quote " + cls, text: quote, style: "align-self:flex-start" }),
        h("p", { text: m.message }),
        h("span", { class: "label", text: "YOUR NOTE" }),
        ta,
        h("span", { class: "help", text: readonly ? "Read only. This round's notes closed when you analyzed the next draft." : "Stays editable until you analyze the next draft." })
      )
    );
  }
  return el;
}

function missingNote(round, i, item) {
  const ta = h("textarea", {
    class: "field", "aria-label": "Your response about the missing detail",
    placeholder: round.locked ? "" : "Write a response…", readonly: round.locked, maxlength: MAX_NOTE_CHARS,
  });
  ta.value = round.responses[i] || "";
  ta.addEventListener("input", () => { round.responses[i] = ta.value; notesChanged(round); });
  return h("section", { class: "missing" },
    h("h3", { text: "Missing detail" }),
    h("p", { text: item.message }),
    ta
  );
}

function legend() {
  return h("div", { class: "legend", "aria-label": "Key" },
    h("span", {}, h("span", { class: "lg-q", text: "words" }), "Question"),
    h("span", {}, h("span", { class: "lg-cut", text: "words" }), "Suggested cut or replacement"),
    h("span", {}, h("span", { class: "lg-note", text: "note" }), "Missing detail (no highlight)")
  );
}

function reviewedEl(round) {
  const pill = round.locked ? "Read only" : "Read only for the draft · notes editable";
  const margin = h("div", { class: "margin", "aria-label": `Notes for round ${round.n}` });
  round.marks.forEach((m) => margin.append(markNote(round, m)));
  round.missing.forEach((item, i) => margin.append(missingNote(round, i, item)));
  if (!round.marks.length && !round.missing.length) {
    margin.append(h("div", { class: "empty-note" },
      h("b", { text: "No marks this round" }),
      "Nothing stood out that could change the result. You can still revise and analyze again."));
  }
  return h("section", { class: "round", "aria-label": `Round ${round.n}, reviewed` },
    h("div", { class: "round-head" },
      h("div", { class: "round-label" },
        h("span", { class: "round-num", text: `ROUND ${round.n}` }),
        h("h2", { class: "round-title", text: "Reviewed draft" }),
        h("span", { class: "pill", text: pill })),
      legend()),
    round.roundId ? null : h("p", { class: "help", role: "status", text: "This round could not be saved. Your text and feedback are kept here." }),
    h("div", { class: "round-body" }, paperWithMarks(round), margin)
  );
}

/* ---------- drafting a revision from notes ---------- */
// Feedback items of a reviewed round with the writer's notes, in the shape /api/draft expects.
function feedbackItems(round) {
  const items = round.marks.map((m) => ({
    kind: m.kind, quote: round.text.slice(m.start, m.end), message: m.message, note: (round.notes[m.id] || "").trim(),
  }));
  round.missing.forEach((item, i) => items.push({ kind: "missing", quote: "", message: item.message, note: (round.responses[i] || "").trim() }));
  return items;
}
const hasNote = (round) => feedbackItems(round).some((it) => it.note);

// The newest draft round re-checks its option whenever a note changes.
function notesChanged(round) {
  queueNotesSave(round);
  const current = rounds[rounds.length - 1];
  if (current && current.state === "draft" && current.sync) current.sync();
}

/* ---------- saving notes (best effort; never blocks the writer) ---------- */
function notesPayload(round) {
  const notes = {};
  round.marks.forEach((m) => { if ((round.notes[m.id] || "").trim()) notes[`mark_${m.id}`] = round.notes[m.id]; });
  round.missing.forEach((_, i) => { if ((round.responses[i] || "").trim()) notes[`missing_${i + 1}`] = round.responses[i]; });
  return notes;
}

function flushNotes(round, keepalive = false) {
  clearTimeout(round.saveTimer);
  if (!round.roundId) return;
  const notes = notesPayload(round);
  const body = JSON.stringify({ session_id: sessionId, round_id: round.roundId, notes });
  if (body === round.savedNotes) return;
  round.savedNotes = body;
  fetch("/api/notes", { method: "POST", headers: { "Content-Type": "application/json" }, body, keepalive })
    .then((res) => res.json())
    .then((d) => { if (!d.saved) round.savedNotes = null; })
    .catch(() => { round.savedNotes = null; });
}

function queueNotesSave(round) {
  clearTimeout(round.saveTimer);
  round.saveTimer = setTimeout(() => flushNotes(round), 1000);
}

addEventListener("pagehide", () => rounds.forEach((r) => { if (r.state === "reviewed" && !r.locked) flushNotes(r, true); }));

const unfilledBlanks = (round) => round.blanks.filter((label) => round.ta.value.includes(`[${label}]`));

function paintBlanks(round) {
  const mirror = round.mirror;
  mirror.replaceChildren();
  const text = round.ta.value;
  const labels = unfilledBlanks(round).map((l) => `[${l}]`);
  let pos = 0;
  while (labels.length) {
    let best = null;
    for (const token of labels) {
      const at = text.indexOf(token, pos);
      if (at !== -1 && (best === null || at < best.at)) best = { at, token };
    }
    if (!best) break;
    if (best.at > pos) mirror.append(text.slice(pos, best.at));
    mirror.append(h("mark", { class: "blank", text: best.token }));
    pos = best.at + best.token.length;
  }
  mirror.append(text.slice(pos) + "\n");
}

/* ---------- draft round ---------- */
function draftEl(round) {
  const first = round.n === 1;
  const prev = first ? null : rounds[round.n - 2];
  const ta = h("textarea", {
    id: `draft-${round.n}`, rows: 8, maxlength: MAX_CHARS, spellcheck: "true",
    "aria-label": first ? "Your request" : `Round ${round.n} draft`,
    placeholder: first ? "Write your request for an AI agent here." : "Write your revision here, from the top. Nothing is drafted for you.",
  });
  const mirror = h("div", { class: "mirror", "aria-hidden": "true" });
  round.ta = ta;
  round.mirror = mirror;
  round.blanks = [];
  round.drafted = false;

  const btn = h("button", { type: "button", class: "btn", disabled: true, text: "Analyze this draft" });
  const hint = h("p", { class: "hint", "aria-live": "polite", text: "Write something to turn this on." });
  const err = h("div", { class: "error", role: "alert", hidden: true });
  const pill = h("span", { class: "pill editable", text: "Editable" });
  const main = h("p", { class: "main", text: "Revise by writing. The analyzer never rewrites your request or applies a suggestion for you." });

  // Optional: draft from the notes on the previous round (round 2 onward).
  let draftBtn = null, draftHelp = null, option = null;
  if (prev) {
    draftBtn = h("button", { type: "button", class: "btn ghost", disabled: true, text: "Draft a revision from my notes" });
    draftHelp = h("p", { class: "help", id: `draft-help-${round.n}` });
    draftBtn.setAttribute("aria-describedby", draftHelp.id);
    option = h("div", { class: "option" }, draftBtn, draftHelp);
  }

  const sync = () => {
    round.text = ta.value;
    autoGrow(ta);
    paintBlanks(round);
    const empty = !ta.value.trim();
    const open = unfilledBlanks(round).length;
    btn.disabled = empty || round.busy || open > 0;
    hint.textContent = round.busy ? (round.drafting ? "" : "Analyzing…") : empty ? "Write something to turn this on."
      : open ? (open === 1 ? "Fill the blank to turn this on." : `Fill the ${open} blanks to turn this on.`) : "";
    if (round.drafted) {
      pill.textContent = "Drafted from your notes · editable" + (open ? ` · ${open} ${open === 1 ? "blank" : "blanks"} to fill` : "");
      main.textContent = "The analyzer drafted this from your reviewed draft and your notes. It added no detail you didn’t give. Edit anything.";
    }
    if (option) {
      const canDraft = !round.drafted && !round.busy && hasNote(prev);
      draftBtn.disabled = !canDraft;
      draftBtn.textContent = "Draft a revision from my notes";
      draftHelp.textContent = round.drafting ? "Drafting from your notes…"
        : round.drafted ? (open ? `Already drafted. Fill the ${open === 1 ? "blank" : "blanks"}, then analyze.` : "Already drafted. Edit it, then analyze.")
        : hasNote(prev) ? "Optional. Drafts only from your notes; each unanswered question becomes a labelled blank."
        : "Optional. Write a note on the feedback above to turn this on.";
    }
  };
  round.sync = sync;
  ta.addEventListener("input", sync);

  btn.addEventListener("click", async () => {
    if (round.busy || !ta.value.trim() || unfilledBlanks(round).length) return;
    round.busy = true;
    ta.readOnly = true;
    err.hidden = true;
    btn.textContent = "Analyzing…";
    sync();
    try {
      const res = await fetch("/api/analyze", {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text: ta.value, session_id: sessionId, round: round.n, drafted: round.drafted }),
      });
      let data = null;
      try { data = await res.json(); } catch { /* handled below */ }
      if (!res.ok) throw new Error((data && data.error) || "The analysis failed. Try again.");
      if (!data || !Array.isArray(data.marks) || !Array.isArray(data.missing)) throw new Error("The feedback came back in a shape the page cannot use. Try again.");
      finishRound(round, ta.value, data);
    } catch (e) {
      const offline = e instanceof TypeError;
      err.textContent = offline ? "Could not reach the server. Your draft is kept; try again." : `${e.message} Your draft is kept; try again.`;
      err.hidden = false;
      round.busy = false;
      ta.readOnly = false;
      btn.textContent = "Analyze this draft";
      sync();
    }
  });

  if (draftBtn) draftBtn.addEventListener("click", async () => {
    if (round.busy || round.drafted || !hasNote(prev)) return;
    if (ta.value.trim() && !confirm("Replace what you have written in this draft with a draft made from your notes?")) return;
    round.busy = round.drafting = true;
    ta.readOnly = true;
    err.hidden = true;
    draftBtn.textContent = "Drafting…";
    sync();
    try {
      const res = await fetch("/api/draft", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: prev.text, items: feedbackItems(prev) }),
      });
      let data = null;
      try { data = await res.json(); } catch { /* handled below */ }
      if (!res.ok) throw new Error((data && data.error) || "The draft failed. Try again.");
      if (!data || typeof data.text !== "string" || !data.text.trim() || !Array.isArray(data.blanks)) throw new Error("The draft came back in a shape the page cannot use. Try again.");
      round.busy = round.drafting = false;
      round.drafted = true;
      round.blanks = data.blanks.filter((b) => typeof b === "string" && b);
      ta.value = data.text;
      ta.readOnly = false;
      sync();
      ta.focus({ preventScroll: true });
      const first = round.blanks.map((l) => `[${l}]`).map((t) => ({ t, at: ta.value.indexOf(t) })).filter((x) => x.at >= 0).sort((a, b) => a.at - b.at)[0];
      if (first) ta.setSelectionRange(first.at, first.at + first.t.length);
      else ta.setSelectionRange(0, 0);
    } catch (e) {
      const offline = e instanceof TypeError;
      err.textContent = offline ? "Could not reach the server. Your text and notes are kept; try again." : `${e.message} Your text and notes are kept; try again.`;
      err.hidden = false;
      round.busy = round.drafting = false;
      ta.readOnly = false;
      draftBtn.textContent = "Draft a revision from my notes";
      sync();
    }
  });

  const body = h("div", { class: "round-body" },
    h("div", { class: "paper" }, h("div", { class: "field-wrap" }, mirror, ta)),
    h("div", { class: "guide" },
      main,
      first ? null : h("p", { class: "sub", text: `You can still edit your notes on Round ${round.n - 1} until you analyze this draft. After that they become read-only.` }),
      option, btn, hint, err)
  );
  const el = h("section", { class: "round", "aria-label": `Round ${round.n}, draft` },
    h("div", { class: "round-head" },
      h("div", { class: "round-label" },
        h("span", { class: "round-num", text: `ROUND ${round.n}` }),
        h("h2", { class: "round-title", text: first ? "Your draft" : "Your next draft" }),
        pill)),
    body
  );
  queueMicrotask(() => sync());
  return el;
}

/* ---------- state changes ---------- */
function newRound() {
  const round = { n: rounds.length + 1, text: "", state: "draft", marks: [], missing: [], notes: {}, responses: {}, selected: null, locked: false, busy: false, drafting: false };
  round.el = draftEl(round);
  rounds.push(round);
  roundsEl.append(round.el);
  return round;
}

function rerender(round) {
  const el = reviewedEl(round);
  round.el.replaceWith(el);
  round.el = el;
}

function finishRound(round, text, data) {
  round.text = text;
  round.marks = data.marks.filter((m) => Number.isInteger(m.start) && Number.isInteger(m.end) && m.end > m.start && m.end <= text.length);
  round.missing = data.missing;
  round.selected = round.marks.length ? round.marks[0].id : null;
  round.state = "reviewed";
  round.roundId = data.saved ? data.round_id : null;
  const prev = rounds[round.n - 2];
  if (prev && !prev.locked) { flushNotes(prev); prev.locked = true; rerender(prev); }
  rerender(round);
  const next = newRound();
  renderStatus();
  next.el.scrollIntoView({ behavior: reduceMotion() ? "auto" : "smooth", block: "start" });
  next.ta.focus({ preventScroll: true });
}

function selectMark(round, id, focusNote, headId = id) {
  round.selected = id;
  rerender(round);
  hideTip();
  if (id != null && focusNote) {
    const ta = round.el.querySelector(`#field-${round.n}-${id}`);
    if (ta) {
      ta.scrollIntoView({ behavior: reduceMotion() ? "auto" : "smooth", block: "nearest" });
      ta.focus({ preventScroll: true });
    }
  } else {
    round.el.querySelector(`[data-mark="${headId}"] .note-head`)?.focus({ preventScroll: true });
  }
}

newRound();
renderStatus();
