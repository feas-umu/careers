/* Funding page: reads funding.json, filters and shows grants, prizes, accelerators and training for innovators. */
(function () {
  "use strict";
  const { days, fmt, esc, safeUrl, store, updated, load } = window.FEAS;
  const WHO = ["Students", "Graduates and individuals", "Registered startups", "University teams and organisations"];
  const STAGES = ["Idea", "Prototype", "Early revenue"];
  const TYPES = ["Grant", "Prize or competition", "Accelerator", "Training and mentoring"];
  const $ = id => document.getElementById(id);
  const KEY = "feas-funding-filters-v1";

  let ITEMS = [], DATA = {};
  const st = { who: new Set(), stage: new Set(), type: new Set() };

  // open: taking applications · soon: opens later · watch: closed, but it comes round again · closed: gone
  function status(f) {
    const o = days(f.opens), d = days(f.deadline);
    if (o !== null && o > 0) return "soon";
    if (d === null) return f.cycle ? "watch" : "open";
    if (d >= 0) return "open";
    return f.cycle ? "watch" : "closed";
  }
  function save() {
    store.set(KEY, { who: [...st.who], stage: [...st.stage], type: [...st.type], q: $("q").value, focus: $("focus").value, watch: $("showWatch").checked });
  }
  function restore() {
    const s = store.get(KEY); if (!s) return;
    st.who = new Set(s.who || []); st.stage = new Set(s.stage || []); st.type = new Set(s.type || []);
    $("q").value = s.q || ""; $("showWatch").checked = s.watch !== false;
    $("focus").dataset.want = s.focus || "";
  }
  function matches(f, skip) {
    const q = $("q").value.trim().toLowerCase();
    if (q) {
      const hay = [f.title, f.funder, f.type, f.amount, f.region, f.summary, ...(f.who || []), ...(f.stage || []), ...(f.focus || []), ...(f.eligibility || []), ...(f.benefits || [])].join(" ").toLowerCase();
      if (!q.split(/\s+/).every(w => hay.includes(w))) return false;
    }
    if (skip !== "who" && st.who.size && !(f.who || []).some(x => st.who.has(x))) return false;
    if (skip !== "stage" && st.stage.size && !(f.stage || []).some(x => st.stage.has(x))) return false;
    if (skip !== "type" && st.type.size && !st.type.has(f.type)) return false;
    if ($("focus").value && !(f.focus || []).includes($("focus").value)) return false;
    return true;
  }
  const live = f => { const s = status(f); return s === "open" || s === "soon" || (s === "watch" && $("showWatch").checked); };
  function chips(el, items, key) {
    const pool = ITEMS.filter(f => live(f) && matches(f, key));
    el.innerHTML = items.map(v => {
      const n = pool.filter(f => key === "type" ? f.type === v : (f[key] || []).includes(v)).length;
      return `<button type="button" class="chip" data-k="${key}" data-v="${esc(v)}" aria-pressed="${st[key].has(v)}">${esc(v)} <small>${n}</small></button>`;
    }).join("");
  }
  function card(f) {
    const s = status(f), d = days(f.deadline), soon = s === "open" && d !== null && d <= 14;
    const exp = f.deadline_confirmed === false ? " (expected)" : "";
    let due;
    if (s === "soon") due = `<div class="due upcoming"><b>Opens</b>${esc(fmt(f.opens))}</div>`;
    else if (s === "watch") due = `<div class="due none">Closed for now<br>next round below</div>`;
    else if (d === null) due = `<div class="due none">Open<br>all year</div>`;
    else due = `<div class="due${soon ? " soon" : ""}"><b>${d === 0 ? "Today" : d + (d === 1 ? " day" : " days")}</b>closes ${esc(fmt(f.deadline))}${esc(exp)}</div>`;
    const url = safeUrl(f.url);
    const li = a => (a || []).map(x => `<li>${esc(x)}</li>`).join("");
    return `<article class="job${soon ? " soon" : ""}">
    <div class="top"><div><h3>${esc(f.title)}</h3><div class="emp">${esc(f.funder || "")}</div></div>${due}</div>
    <div class="tags">${soon ? `<span class="tag urgent">${d === 0 ? "Closes today" : "Closes within 2 weeks"}</span>` : ""}${f.auto ? `<span class="tag auto">Found automatically: check details</span>` : ""}<span class="tag lvl">${esc(f.type || "Opportunity")}</span>${(f.focus || []).map(x => `<span class="tag">${esc(x)}</span>`).join("")}</div>
    ${f.summary ? `<p class="summary">${esc(f.summary)}</p>` : ""}
    <dl class="facts">
      ${f.amount ? `<dt>Award</dt><dd class="pay">${esc(f.amount)}</dd>` : ""}
      ${(f.who || []).length ? `<dt>Who</dt><dd>${esc(f.who.join(", "))}</dd>` : ""}
      ${(f.stage || []).length ? `<dt>Stage</dt><dd>${esc(f.stage.join(", "))}</dd>` : ""}
      ${f.region ? `<dt>Where</dt><dd>${esc(f.region)}</dd>` : ""}
      ${s === "soon" && f.deadline ? `<dt>Closes</dt><dd>${esc(fmt(f.deadline) + exp)}</dd>` : ""}
      ${s === "watch" && f.cycle ? `<dt>Next round</dt><dd>${esc(f.cycle)}</dd>` : ""}
      ${f.deadline_note && s !== "watch" ? `<dt>Note</dt><dd>${esc(f.deadline_note)}</dd>` : ""}
    </dl>
    ${(f.eligibility || []).length ? `<p class="req-h">Who can apply</p><ul class="req">${li(f.eligibility)}</ul>` : ""}
    ${(f.benefits || []).length ? `<p class="req-h">What you get</p><ul class="req">${li(f.benefits)}</ul>` : ""}
    <div class="foot">${url ? `<a class="apply" href="${esc(url)}" target="_blank" rel="noopener noreferrer">${s === "watch" ? "Official page" : "Details and how to apply"}</a>` : ""}<span class="src">via ${esc(f.source || "")}</span></div>
  </article>`;
  }
  const byDate = (a, b) => {
    const ka = status(a) === "soon" ? days(a.opens) : days(a.deadline), kb = status(b) === "soon" ? days(b.opens) : days(b.deadline);
    return (ka === null ? 1e6 : ka) - (kb === null ? 1e6 : kb) || a.title.localeCompare(b.title);
  };
  const empty = msg => `<div class="empty">${msg}</div>`;
  function render() {
    chips($("f-who"), WHO, "who"); chips($("f-stage"), STAGES, "stage"); chips($("f-type"), TYPES, "type");
    const shown = ITEMS.filter(f => matches(f));
    const now = shown.filter(f => !f.auto && ["open", "soon"].includes(status(f))).sort(byDate);
    const watch = shown.filter(f => !f.auto && status(f) === "watch").sort((a, b) => a.title.localeCompare(b.title));
    const auto = shown.filter(f => f.auto && ["open", "soon"].includes(status(f))).sort(byDate);
    $("list").innerHTML = now.length ? now.map(card).join("") : empty("Nothing open matches these filters right now. Try clearing a filter, or look at the watch list below.");
    $("watchSec").hidden = !$("showWatch").checked;
    $("watchList").innerHTML = watch.length ? watch.map(card).join("") : empty("No recurring opportunities match these filters.");
    $("autoSec").hidden = !auto.length;
    $("autoList").innerHTML = auto.map(card).join("");
    const total = ITEMS.filter(f => !f.auto && ["open", "soon"].includes(status(f))).length;
    $("count").textContent = now.length + " shown of " + total + " open or opening soon";
    const active = st.who.size + st.stage.size + st.type.size + ($("focus").value ? 1 : 0);
    $("fcount").textContent = active ? active + " on" : "";
    save();
  }
  function stats() {
    const cur = ITEMS.filter(f => !f.auto);
    const open = cur.filter(f => status(f) === "open"), soon = cur.filter(f => status(f) === "soon");
    const in30 = open.filter(f => { const d = days(f.deadline); return d !== null && d <= 30; }).length;
    const students = cur.filter(f => ["open", "soon"].includes(status(f)) && (f.who || []).includes("Students")).length;
    $("stats").innerHTML = [["", open.length, "open now"], ["hot", in30, "closing within 30 days"], ["", soon.length, "opening soon"], ["", students, "open to students"]]
      .map(([c, n, l]) => `<div class="stat ${c}"><b>${n}</b><span>${l}</span></div>`).join("");
    const foci = [...new Set(ITEMS.flatMap(f => f.focus || []))].sort();
    const want = $("focus").dataset.want || "";
    $("focus").innerHTML = `<option value="">All areas</option>` + foci.map(x => `<option${x === want ? " selected" : ""}>${esc(x)}</option>`).join("");
    $("note").textContent = DATA.note || "";
    updated($("upd"), DATA.updated, "funding");
  }

  document.addEventListener("click", e => {
    const b = e.target.closest(".chip"); if (!b) return;
    const k = b.dataset.k, v = b.dataset.v;
    st[k].has(v) ? st[k].delete(v) : st[k].add(v);
    render();
  });
  $("q").addEventListener("input", render);
  ["focus", "showWatch"].forEach(id => $(id).addEventListener("change", render));
  $("reset").addEventListener("click", () => {
    st.who.clear(); st.stage.clear(); st.type.clear(); $("q").value = ""; $("focus").value = ""; $("showWatch").checked = true; render();
  });
  if (window.matchMedia("(max-width:959px)").matches) $("fbox").open = false;
  restore();
  load("funding.json").then(d => {
    DATA = d; ITEMS = (d.items || []).filter(f => f && f.title);
    stats(); render();
  }).catch(() => { $("count").textContent = ""; $("list").innerHTML = empty("The funding list couldn't be loaded. Check your connection and refresh the page."); });
})();
