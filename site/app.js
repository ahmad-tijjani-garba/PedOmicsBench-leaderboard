"use strict";
const DATA = {rna: "RNA", methyl: "methylation", cnv: "copy number", snv: "mutations", fusion: "fusions"};
const GROUP = {T1: "Tumour type", T2: "Molecular subtype", T3: "Survival"};
const $ = id => document.getElementById(id), f3 = x => x.toFixed(3).replace("-", "\u2212"), signed = x => (x >= 0 ? "+" : "") + f3(x);
const title = t => ({T1a_brain_pbta: "Brain tumours", T1b_extracranial: "Extracranial tumours", T1c_pan_paediatric: "All tumours", T2m_methylation_class: "Medulloblastoma methylation class", T3_pooled_rare: "Rare tumours, pooled"})[t]
  || (s => s[0].toUpperCase() + s.slice(1))(t.split("_").slice(1).join(" "));
const types = q => q.data_types.map(d => DATA[d]).join(", ") + (q.complete_case && q.data_types.length > 1 ? " (patients with all)" : "");
function el(tag, text, cls) { const e = document.createElement(tag); if (text !== undefined) e.textContent = text; if (cls) e.className = cls; return e; }
function plot(q, lo, hi) {
  const NS = "http://www.w3.org/2000/svg", s = document.createElementNS(NS, "svg"), x = v => 6 + 158 * (v - lo) / (hi - lo), c = q.margin_ci[0] > 0 ? "yes" : "no";
  s.setAttribute("viewBox", "0 0 170 22"); s.setAttribute("aria-hidden", "true");
  const add = (n, a) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); s.append(e); };
  add("line", {x1: x(0), x2: x(0), y1: 0, y2: 22, class: "zero", "stroke-dasharray": "2 2"});
  add("line", {x1: x(q.margin_ci[0]), x2: x(q.margin_ci[1]), y1: 11, y2: 11, class: c, "stroke-width": 2});
  add("circle", {cx: x(q.margin), cy: 11, r: 4, class: c}); return s;
}
fetch("data.json").then(r => r.json()).then(D => {
  const scored = Object.keys(D.tasks).filter(t => D.tasks[t].admissible.length);
  for (const g in GROUP) { const o = document.createElement("optgroup"); o.label = GROUP[g]; scored.filter(t => t.startsWith(g)).forEach(t => o.append(new Option(title(t), t))); $("task").append(o); }
  function show() {
    const t = $("task").value, T = D.tasks[t], all = D.rows.filter(q => q.task === t), pick = $("data").value;
    const rows = all.filter(q => !pick || types(q) === pick).sort((a, b) => b.score - a.score), sv = T.kind === "survival";
    $("metric").textContent = sv ? "C-index" : "Balanced accuracy";
    $("about").textContent = `${T.n.toLocaleString("en")} patients, ` + (sv ? `${T.deaths.toLocaleString("en")} deaths. ` : `${T.classes.length} classes. `) + `Data types allowed: ${T.admissible.map(d => DATA[d]).join(", ")}.`;
    const lo = Math.min(0, ...all.map(q => q.margin_ci[0])), hi = Math.max(0, ...all.map(q => q.margin_ci[1]));
    $("rows").replaceChildren(...rows.map(q => {
      const r = el("tr"), m = el("td"), src = {baseline: "Baseline", submitted: "Submitted", verified: "Verified"}[q.source];
      if (q.code_url.startsWith("https://")) { const a = el("a", q.method); a.href = q.code_url; a.rel = "nofollow noopener"; m.append(a); } else m.append(q.method);
      m.append(el("small", q.source === "baseline" ? src : `${src} \u00b7 ${q.authors}`));
      if (q.source !== "baseline") m.append(el("small", q.description));
      if (q.external_data.trim().toLowerCase() !== "none") m.append(el("small", "External data: " + q.external_data));
      const ref = el("td", f3(q.reference_score), "n"); ref.append(el("small", q.reference));
      const mg = el("td", signed(q.margin), "n"); mg.append(el("small", `${f3(q.margin_ci[0])} to ${f3(q.margin_ci[1])}`));
      const p = el("td", undefined, "plot"); p.append(plot(q, lo, hi));
      r.append(m, el("td", types(q)), el("td", q.n.toLocaleString("en"), "n"), el("td", f3(q.score), "n"), ref, mg, p); return r;
    }));
  }
  function change() {
    const t = $("task").value, all = [...new Set(D.rows.filter(q => q.task === t).map(types))].sort();
    $("data").replaceChildren(new Option("Any", ""), ...all.map(x => new Option(x, x))); history.replaceState(null, "", "#" + t); show();
  }
  const fromHash = () => { const h = location.hash.slice(1); if (scored.includes(h)) $("task").value = h; };
  $("task").value = "T2_medulloblastoma"; fromHash(); $("task").onchange = change; $("data").onchange = show; onhashchange = () => { fromHash(); change(); }; change();
}).catch(() => { $("about").textContent = "The scores could not be loaded. Please reload the page."; });
