/* Scholarships page: reads scholarships.json, filters and shows master's scholarships and PhD awards open to bachelor's graduates. */
(function () {
  "use strict";
  const { days, fmt, esc, safeUrl, store, updated, load } = window.FEAS;
  const LEVELS = ["Master's", "PhD (bachelor's accepted)"];
  const COVER = ["Full", "Partial"];
  const REGIONS = ["Europe", "Asia", "Middle East", "Africa", "Americas", "Oceania", "Anywhere"];
  const FIELDS = ["Engineering programmes", "Science and engineering", "Any field"];
  const $ = id => document.getElementById(id);
  const KEY = "feas-scholarship-filters-v1";

  let ITEMS = [], DATA = {};
  const st = { level: new Set(), coverage: new Set(), region: new Set(), field: new Set() };

  // open: taking applications · soon: opens later · watch: closed, but it comes round again · closed: gone
  function status(s) {
    const o = days(s.opens), d = days(s.deadline);
    if (o !== null && o > 0) return "soon";
    if (d === null) return s.cycle ? "watch" : "open";
    if (d >= 0) return "open";
    return s.cycle ? "watch" : "closed";
  }
  function save() {
    store.set(KEY, { level: [...st.level], coverage: [...st.coverage], region: [...st.region], field: [...st.field], q: $("q").value, watch: $("showWatch").checked });
  }
  function restore() {
    const s = store.get(KEY); if (!s) return;
    ["level", "coverage", "region", "field"].forEach(k => { st[k] = new Set(s[k] || []); });
    $("q").value = s.q || ""; $("showWatch").checked = s.watch !== false;
  }
  const val = (s, k) => k === "level" ? (s.level || []) : [s[k]];
  function matches(s, skip) {
    const q = $("q").value.trim().toLowerCase();
    if (q) {
      const hay = [s.title, s.provider, s.award, s.host, s.region, s.field, s.summary, ...(s.level || []), ...(s.eligibility || []), ...(s.benefits || [])].join(" ").toLowerCase();
      if (!q.split(/\s+/).every(w => hay.includes(w))) return false;
    }
    for (const k of ["level", "coverage", "region", "field"]) {
      if (skip !== k && st[k].size && !val(s, k).some(x => st[k].has(x))) return false;
    }
    return true;
  }
  const live = s => { const x = status(s); return x === "open" || x === "soon" || (x === "watch" && $("showWatch").checked); };
  function chips(el, items, key) {
    const pool = ITEMS.filter(s => live(s) && matches(s, key));
    el.innerHTML = items.map(v => {
      const n = pool.filter(s => val(s, key).includes(v)).length;
      if (!n && !st[key].has(v) && key === "region") return "";   // hide empty regions
      return `<button type="button" class="chip" data-k="${key}" data-v="${esc(v)}" aria-pressed="${st[key].has(v)}">${esc(v)} <small>${n}</small></button>`;
    }).join("");
  }
  function card(s) {
    const x = status(s), d = days(s.deadline), soon = x === "open" && d !== null && d <= 14;
    const exp = s.deadline_confirmed === false ? " (expected)" : "";
    let due;
    if (x === "soon") due = `<div class="due upcoming"><b>Opens</b>${esc(fmt(s.opens))}</div>`;
    else if (x === "watch") due = `<div class="due none"><b>Closed for now</b>next round below</div>`;
    else if (d === null) due = `<div class="due none"><b>Open</b>all year</div>`;
    else due = `<div class="due${soon ? " soon" : ""}"><b>${d === 0 ? "Today" : d + (d === 1 ? " day" : " days")}</b>closes ${esc(fmt(s.deadline))}${esc(exp)}</div>`;
    const url = safeUrl(s.url);
    const li = a => (a || []).map(v => `<li>${esc(v)}</li>`).join("");
    return `<article class="job">
    <div class="top"><div><h3>${esc(s.title)}</h3><div class="emp">${esc(s.provider || "")}</div></div>${due}</div>
    <div class="tags">${soon ? `<span class="tag urgent">${d === 0 ? "Closes today" : "Closes within 2 weeks"}</span>` : ""}${s.auto ? `<span class="tag auto">Found automatically: check details</span>` : ""}${(s.level || []).map(v => `<span class="tag lvl">${esc(v)}</span>`).join("")}${s.coverage ? `<span class="tag">${esc(s.coverage === "Full" ? "Fully funded" : s.coverage === "Partial" ? "Partly funded" : s.coverage)}</span>` : ""}</div>
    ${s.summary ? `<p class="summary">${esc(s.summary)}</p>` : ""}
    <dl class="facts">
      ${s.award ? `<dt>Covers</dt><dd class="pay">${esc(s.award)}</dd>` : ""}
      ${s.host ? `<dt>Study in</dt><dd>${esc(s.host)}</dd>` : s.region ? `<dt>Study in</dt><dd>${esc(s.region)}</dd>` : ""}
      ${s.field ? `<dt>Fields</dt><dd>${esc(s.field)}</dd>` : ""}
      ${x === "soon" && s.deadline ? `<dt>Closes</dt><dd>${esc(fmt(s.deadline) + exp)}</dd>` : ""}
      ${x === "watch" && s.cycle ? `<dt>Next round</dt><dd>${esc(s.cycle)}</dd>` : ""}
      ${s.deadline_note && x !== "watch" ? `<dt>Note</dt><dd>${esc(s.deadline_note)}</dd>` : ""}
    </dl>
    ${(s.eligibility || []).length ? `<p class="req-h">Who can apply</p><ul class="req">${li(s.eligibility)}</ul>` : ""}
    ${(s.benefits || []).length ? `<p class="req-h">What it covers</p><ul class="req">${li(s.benefits)}</ul>` : ""}
    <div class="foot">${url ? `<a class="apply" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${x === "watch" ? "Official page" : "Details and how to apply"}</a>` : ""}<span class="src">via ${esc(s.source || "")}</span></div>
  </article>`;
  }
  const byDate = (a, b) => {
    const ka = status(a) === "soon" ? days(a.opens) : days(a.deadline), kb = status(b) === "soon" ? days(b.opens) : days(b.deadline);
    return (ka === null ? 1e6 : ka) - (kb === null ? 1e6 : kb) || a.title.localeCompare(b.title);
  };
  const empty = msg => `<div class="empty">${msg}</div>`;
  function render() {
    chips($("f-level"), LEVELS, "level"); chips($("f-coverage"), COVER, "coverage");
    chips($("f-region"), REGIONS, "region"); chips($("f-field"), FIELDS, "field");
    const shown = ITEMS.filter(s => matches(s));
    const now = shown.filter(s => !s.auto && ["open", "soon"].includes(status(s))).sort(byDate);
    const watch = shown.filter(s => !s.auto && status(s) === "watch").sort((a, b) => a.title.localeCompare(b.title));
    const auto = shown.filter(s => s.auto && ["open", "soon"].includes(status(s))).sort(byDate);
    $("list").innerHTML = now.length ? now.map(card).join("") : empty("Nothing open matches these filters right now. Try clearing a filter, or look at the watch list below.");
    $("watchSec").hidden = !$("showWatch").checked;
    $("watchList").innerHTML = watch.length ? watch.map(card).join("") : empty("No recurring scholarships match these filters.");
    $("autoSec").hidden = !auto.length;
    $("autoList").innerHTML = auto.map(card).join("");
    const total = ITEMS.filter(s => !s.auto && ["open", "soon"].includes(status(s))).length;
    $("count").textContent = now.length + " shown of " + total + " open or opening soon";
    const active = st.level.size + st.coverage.size + st.region.size + st.field.size;
    $("fcount").textContent = active ? active + " on" : "";
    save();
  }
  function stats() {
    const cur = ITEMS.filter(s => !s.auto);
    const open = cur.filter(s => status(s) === "open"), soon = cur.filter(s => status(s) === "soon");
    const in30 = open.filter(s => { const d = days(s.deadline); return d !== null && d <= 30; }).length;
    const phd = cur.filter(s => ["open", "soon"].includes(status(s)) && (s.level || []).includes("PhD (bachelor's accepted)")).length;
    $("stats").innerHTML = [["", open.length, "open now"], ["hot", in30, "closing within 30 days"], ["", soon.length, "opening soon"], ["", phd, "PhD with a bachelor's"]]
      .map(([c, n, l]) => `<div class="stat ${c}"><b>${n}</b><span>${l}</span></div>`).join("");
    $("note").textContent = DATA.note || "";
    updated($("upd"), DATA.updated, "scholarship");
  }

  document.addEventListener("click", e => {
    const b = e.target.closest(".chip"); if (!b) return;
    const k = b.dataset.k, v = b.dataset.v;
    st[k].has(v) ? st[k].delete(v) : st[k].add(v);
    render();
  });
  $("q").addEventListener("input", render);
  $("showWatch").addEventListener("change", render);
  $("reset").addEventListener("click", () => {
    ["level", "coverage", "region", "field"].forEach(k => st[k].clear()); $("q").value = ""; $("showWatch").checked = true; render();
  });
  if (window.matchMedia("(max-width:959px)").matches) $("fbox").open = false;
  restore();
  load("scholarships.json").then(d => {
    DATA = d; ITEMS = (d.items || []).filter(s => s && s.title);
    stats(); render();
  }).catch(() => { $("count").textContent = ""; $("list").innerHTML = empty("The scholarship list couldn't be loaded. Check your connection and refresh the page."); });
})();
