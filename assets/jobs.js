/* Jobs page: reads jobs.json, filters and shows the job cards. */
(function () {
  "use strict";
  const { days, fmt, esc, safeUrl, store, updated, load } = window.FEAS;
  const COUNTRIES = ["Uganda", "Kenya", "Tanzania", "Rwanda", "DR Congo", "South Sudan"];
  const DISCS = ["Civil", "Electrical", "Mechanical", "Water"];
  const QUALS = [["Diploma", "Diploma"], ["Bachelor's", "BSc degree"], ["Master's", "Master's"]];
  const LEVELS = ["Internship", "Graduate Trainee", "Entry Level", "1–2 Years"];
  const QRANK = { "Diploma": 1, "Bachelor's": 2, "Master's": 3 };
  const $ = id => document.getElementById(id);
  const KEY = "feas-jobs-filters-v2";

  let JOBS = [], DATA = {};
  const st = { country: new Set(), disc: new Set(), qual: "", level: new Set() };

  function save() {
    store.set(KEY, { country: [...st.country], disc: [...st.disc], qual: st.qual, level: [...st.level], q: $("q").value, role: $("role").value,
      sort: $("sort").value, salaryOnly: $("salaryOnly").checked, showClosed: $("showClosed").checked });
  }
  function restore() {
    const s = store.get(KEY); if (!s) return;
    st.country = new Set(s.country || []); st.disc = new Set(s.disc || []); st.qual = s.qual || ""; st.level = new Set(s.level || []);
    $("q").value = s.q || ""; $("role").value = s.role || ""; $("sort").value = s.sort || "deadline";
    $("salaryOnly").checked = !!s.salaryOnly; $("showClosed").checked = !!s.showClosed;
  }

  const isOpen = j => { const n = days(j.deadline); return n === null || n >= 0; };
  function matches(j, skip) {
    const q = $("q").value.trim().toLowerCase();
    if (q) {
      const hay = [j.title, j.employer, j.location, j.country, ...j.disciplines, ...j.roles, j.level, ...(j.requirements || [])].join(" ").toLowerCase();
      if (!q.split(/\s+/).every(w => hay.includes(w))) return false;
    }
    if (!$("showClosed").checked && !isOpen(j)) return false;
    if (skip !== "country" && st.country.size && !st.country.has(j.country)) return false;
    if (skip !== "disc" && st.disc.size && !j.disciplines.some(d => st.disc.has(d))) return false;
    if (skip !== "qual" && st.qual && (QRANK[j.qualification] || 2) > QRANK[st.qual]) return false;
    if (skip !== "level" && st.level.size && !st.level.has(j.level)) return false;
    if ($("role").value && !j.roles.includes($("role").value)) return false;
    if ($("salaryOnly").checked && !/\d/.test(j.salary || "")) return false;
    return true;
  }
  function chips(el, items, key, multi) {
    const pool = JOBS.filter(j => matches(j, key));
    el.innerHTML = items.map(([v, label]) => {
      const n = pool.filter(j => key === "country" ? j.country === v : key === "disc" ? j.disciplines.includes(v) : key === "level" ? j.level === v : (QRANK[j.qualification] || 2) <= QRANK[v]).length;
      const on = multi ? st[key].has(v) : st[key] === v;
      return `<button type="button" class="chip" data-k="${key}" data-v="${esc(v)}" aria-pressed="${on}">${esc(label)} <small>${n}</small></button>`;
    }).join("");
  }
  function card(j) {
    const n = days(j.deadline), soon = n !== null && n >= 0 && n <= 7, closed = n !== null && n < 0;
    let due;
    if (n === null) due = `<div class="due none">No deadline<br>listed</div>`;
    else if (closed) due = `<div class="due none">Closed<br>${esc(fmt(j.deadline))}</div>`;
    else due = `<div class="due${soon ? " soon" : ""}"><b>${n === 0 ? "Today" : n + (n === 1 ? " day" : " days")}</b>closes ${esc(fmt(j.deadline))}</div>`;
    const url = safeUrl(j.url);
    const pay = j.salary ? `<dd class="${/\d/.test(j.salary) ? "pay" : ""}">${esc(j.salary)}</dd>` : `<dd class="muted">Not disclosed</dd>`;
    return `<article class="job${soon ? " soon" : ""}${closed ? " closed" : ""}">
    <div class="top"><div><h3>${esc(j.title)}</h3><div class="emp">${esc(j.employer)}</div></div>${due}</div>
    <div class="tags">${soon ? `<span class="tag urgent">${n === 0 ? "Closes today" : "Closes this week"}</span>` : ""}<span class="tag lvl">${esc(j.level)}</span>${j.disciplines.map(d => `<span class="tag">${esc(d)}</span>`).join("")}${j.roles.filter(r => r !== "Engineering").map(r => `<span class="tag">${esc(r)}</span>`).join("")}</div>
    <dl class="facts">
      <dt>Location</dt><dd>${esc(j.location)}, ${esc(j.country)}</dd>
      <dt>Salary</dt>${pay}
      <dt>Minimum</dt><dd>${esc(j.qualification)}</dd>
      <dt>Experience</dt><dd>${esc(j.experience)}</dd>
      ${j.posted && !j.deadline ? `<dt>Posted</dt><dd>${esc(j.posted)}</dd>` : ""}
    </dl>
    <ul class="req">${(j.requirements || []).map(r => `<li>${esc(r)}</li>`).join("")}</ul>
    <div class="foot">${url ? `<a class="apply" href="${esc(url)}" target="_blank" rel="noopener noreferrer">View advert and apply</a>` : ""}<span class="src">via ${esc(j.source)}</span></div>
  </article>`;
  }
  function render() {
    chips($("f-country"), COUNTRIES.map(c => [c, c]), "country", true);
    chips($("f-disc"), DISCS.map(c => [c, c]), "disc", true);
    chips($("f-qual"), QUALS, "qual", false);
    chips($("f-level"), LEVELS.map(c => [c, c]), "level", true);
    const s = $("sort").value;
    const list = JOBS.filter(j => matches(j)).sort((a, b) => {
      if (s === "title") return a.title.localeCompare(b.title);
      if (s === "employer") return a.employer.localeCompare(b.employer);
      const da = days(a.deadline), db = days(b.deadline);
      const ka = da === null ? 1e6 : da < 0 ? 2e6 - da : da, kb = db === null ? 1e6 : db < 0 ? 2e6 - db : db;
      return ka - kb || (a.country === "Uganda" ? -1 : 0) - (b.country === "Uganda" ? -1 : 0);
    });
    $("list").innerHTML = list.length ? list.map(card).join("") : `<div class="empty">No jobs match these filters. Try clearing a filter or a search word.</div>`;
    $("count").textContent = list.length + (list.length === 1 ? " job" : " jobs") + " shown of " + JOBS.filter(isOpen).length + " open";
    const active = st.country.size + st.disc.size + st.level.size + (st.qual ? 1 : 0) + ($("role").value ? 1 : 0) + ($("salaryOnly").checked ? 1 : 0);
    $("fcount").textContent = active ? active + " on" : "";
    save();
  }
  function stats() {
    const open = JOBS.filter(isOpen);
    const soon = open.filter(j => { const n = days(j.deadline); return n !== null && n <= 7; }).length;
    $("stats").innerHTML = [["", open.length, "open positions"], ["hot", soon, "closing within 7 days"], ["", open.filter(j => j.country === "Uganda").length, "in Uganda"],
      ["", open.filter(j => j.qualification === "Diploma").length, "open to diploma holders"]].map(([c, n, l]) => `<div class="stat ${c}"><b>${n}</b><span>${l}</span></div>`).join("");
    $("note").textContent = DATA.note || "";
    updated($("upd"), DATA.updated, "job");
  }

  document.addEventListener("click", e => {
    const b = e.target.closest(".chip"); if (!b) return;
    const k = b.dataset.k, v = b.dataset.v;
    if (k === "qual") st.qual = st.qual === v ? "" : v; else st[k].has(v) ? st[k].delete(v) : st[k].add(v);
    render();
  });
  ["q", "role", "sort", "salaryOnly", "showClosed"].forEach(id => $(id).addEventListener(id === "q" ? "input" : "change", render));
  $("reset").addEventListener("click", () => {
    st.country.clear(); st.disc.clear(); st.level.clear(); st.qual = "";
    $("q").value = ""; $("role").value = ""; $("sort").value = "deadline"; $("salaryOnly").checked = false; $("showClosed").checked = false;
    render();
  });
  if (window.matchMedia("(max-width:959px)").matches) $("fbox").open = false;
  restore();
  load("jobs.json").then(d => {
    DATA = d;
    JOBS = (d.jobs || []).map(j => Object.assign({}, j, { disciplines: j.disciplines || [], roles: j.roles || [] }));
    stats(); render();
  }).catch(() => { $("count").textContent = ""; $("list").innerHTML = `<div class="empty">The job list couldn't be loaded. Check your connection and refresh the page.</div>`; });
})();
