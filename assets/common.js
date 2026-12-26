/* Shared helpers for the FEAS careers board pages. */
(function () {
  "use strict";
  const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const t = new Date();
  const today = new Date(t.getFullYear(), t.getMonth(), t.getDate());
  const parseD = s => { if (!s || !/^\d{4}-\d{2}-\d{2}$/.test(s)) return null; const [y, m, d] = s.split("-").map(Number); return new Date(y, m - 1, d); };
  const days = s => { const d = parseD(s); return d ? Math.round((d - today) / 864e5) : null; };
  const fmt = s => { const d = parseD(s); return d ? d.getDate() + " " + MON[d.getMonth()] + " " + d.getFullYear() : ""; };
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const safeUrl = u => (/^https:\/\/[^\s"'<>]+$/.test(u || "") ? u : "");
  const store = {
    get(k) { try { return JSON.parse(localStorage.getItem(k) || "null"); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { /* private mode: filters just aren't remembered */ } }
  };
  // Shows when the list was last refreshed, and warns if the daily update seems to have stopped.
  function updated(el, iso, what) {
    if (!el || !iso) return;
    const ago = -days(iso);
    el.innerHTML = "";
    const p = document.createElement("span");
    p.className = "updated";
    p.textContent = "List updated " + fmt(iso) + (ago === 0 ? " (today)" : ago === 1 ? " (yesterday)" : "") + ".";
    el.appendChild(p);
    if (ago > 3) {
      const w = document.createElement("div");
      w.className = "stale"; w.setAttribute("role", "status");
      w.textContent = "This " + what + " list has not been refreshed for " + ago + " days. Some adverts may have closed: check each one on the original site.";
      el.appendChild(w);
    }
  }
  function load(url) {
    return fetch(url, { cache: "no-cache" }).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });
  }
  document.querySelectorAll("a.reveal[data-v]").forEach(a => {
    a.addEventListener("click", e => {
      if (a.classList.contains("revealed")) return;
      e.preventDefault();
      let v = ""; try { v = atob(a.dataset.v).split("").reverse().join(""); } catch (err) { return; }
      a.href = a.dataset.k + ":" + v;
      const label = a.querySelector("span");
      if (label) label.textContent = a.dataset.k === "tel" ? v.replace(/^\+256(\d{3})(\d{6})$/, "0$1 $2") : v;
      a.classList.add("revealed");
    });
  });
  window.FEAS = { MON, today, parseD, days, fmt, esc, safeUrl, store, updated, load };
})();
