const $ = id => document.getElementById(id);
fetch("/api/settings/theme").then(r => r.ok ? r.json() : null).then(j => j && (document.documentElement.dataset.theme = j.theme));
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
if ($("out")) $("out").onclick = async () => { await fetch("/api/logout",{method:"POST"}); location.href = "/login"; };
if ($("rows")) {
  let t; const load = async () => {
    const r = await fetch(`/api/history?q=${encodeURIComponent($("q").value)}&status=${$("st").value}`);
    if (r.status === 401) return location.href = "/login";
    const d = await r.json();
    $("rows").innerHTML = d.map(i => `<tr><td>${i.issue_id}</td><td>${esc(i.title)} <span class="muted">(${esc(i.serial_no)})</span></td><td>${esc(i.borrower)}</td><td>${esc(i.issue_date)}</td><td>${esc(i.due_date)}</td><td>${esc(i.return_date || "-")}</td><td class="${i.days_overdue > 0 ? "late" : "ok"}">${esc(i.status_text)}</td></tr>`).join("");
    $("empty").textContent = d.length ? "" : "No loans found.";
  };
  $("q").oninput = () => { clearTimeout(t); t = setTimeout(load, 250); }; $("st").onchange = load; load();
}