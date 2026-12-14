const $ = (sel) => document.querySelector(sel);
const tbody = (id) => document.querySelector(`#${id} tbody`);

async function api(path, opts = {}) {
  const r = await fetch(path, opts);
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(body.detail || r.statusText), { status: r.status });
  return body;
}

function toast(msg, isError = false) {
  const t = $("#toast");
  t.textContent = msg;
  t.className = "toast" + (isError ? " error" : "");
  setTimeout(() => t.classList.add("hidden"), 4000);
}

function badge(status) {
  return `<span class="badge ${status}">${status}</span>`;
}

/* ---------- steps ---------- */
async function renderSteps() {
  const steps = await api("/api/steps");
  const tb = tbody("steps-table");
  tb.innerHTML = "";
  for (const s of steps) {
    const tr = document.createElement("tr");
    const last = s.last_run.finished_at
      ? `${s.last_run.status} · ${new Date(s.last_run.finished_at).toLocaleString()}`
      : "—";
    let actions = "";
    if (s.actions.length) {
      actions = s.actions.map(a =>
        `<button class="btn" data-run="${s.id}" data-action="${a}">${a}</button>`).join("");
    } else {
      actions = `<button class="btn btn-primary" data-run="${s.id}" data-confirm="${s.confirm}">Run</button>`;
    }
    actions += `<button class="btn" data-log="${s.id}">Log</button>`;
    tr.innerHTML = `<td>${s.id}</td>
      <td>${s.title}<div class="desc">${s.desc}</div></td>
      <td>${badge(s.status)}</td><td>${last}</td><td>${actions}</td>`;
    tb.appendChild(tr);
  }
}

async function runStep(id, action = null, confirm = false) {
  try {
    const q = new URLSearchParams();
    if (action) q.set("action", action);
    if (confirm) q.set("confirm", "true");
    await api(`/api/steps/${id}/run?${q}`, { method: "POST" });
    toast(`Step ${id} started`);
    refreshAll();
  } catch (e) {
    toast(e.message, true);
  }
}

/* ---------- run all ---------- */
$("#run-all").addEventListener("click", async () => {
  const confirm = $("#confirm-destructive").checked;
  if (confirm && !window.confirm(
      "Run ALL pending steps INCLUDING formatting the external drive?")) return;
  try {
    await api(`/api/steps/run-all?confirm=${confirm}`, { method: "POST" });
    toast("Running all pending steps…");
  } catch (e) { toast(e.message, true); }
});

/* ---------- log drawer ---------- */
let logStep = null;
async function showLog(id) {
  logStep = id;
  $("#log-title").textContent = `Step ${id} log`;
  $("#log-drawer").classList.remove("hidden");
  await refreshLog();
}
async function refreshLog() {
  if (!logStep) return;
  const d = await api(`/api/steps/${logStep}`);
  $("#log-content").textContent = d.log || "(no output yet)";
  $("#log-content").scrollTop = $("#log-content").scrollHeight;
  if (d.running) setTimeout(refreshLog, 1500);
}
$("#log-close").addEventListener("click", () => {
  logStep = null;
  $("#log-drawer").classList.add("hidden");
});

/* ---------- stacks & containers ---------- */
async function renderStacks() {
  const stacks = await api("/api/stacks");
  const tb = tbody("stacks-table");
  tb.innerHTML = "";
  for (const s of stacks) {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>${s.name}</td><td>${s.running ? "✅" : "⬜"}</td>
      <td>${["up", "down", "restart", "pull"].map(a =>
        `<button class="btn" data-stack="${s.name}" data-action="${a}">${a}</button>`).join("")}</td>`;
    tb.appendChild(tr);
  }
  if (!stacks.length) tb.innerHTML = `<tr><td colspan="3" class="desc">No stacks imported yet (step 09 imports them).</td></tr>`;
}

async function renderContainers() {
  const cs = await api("/api/containers");
  const tb = tbody("containers-table");
  tb.innerHTML = "";
  for (const c of cs) {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td>${c.name}</td><td>${c.image}</td><td>${badge(c.state === "running" ? "done" : "not-run")} ${c.status}</td>`;
    tb.appendChild(tr);
  }
  if (!cs.length) tb.innerHTML = `<tr><td colspan="3" class="desc">No containers (or docker not reachable).</td></tr>`;
}

async function renderSystem() {
  try {
    const s = await api("/api/system");
    $("#system-summary").textContent =
      `${s.hostname || "?"} · swarm: ${s.swarm} · ` +
      `temp: ${s.cpu_temp_c ?? "?"}°C · tank: ${s.tank_free_gb} / ${s.tank_total_gb} GB free`;
  } catch { $("#system-summary").textContent = "system info unavailable"; }
}

/* ---------- global click delegation ---------- */
document.addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.run) runStep(b.dataset.run, b.dataset.action || null, b.dataset.confirm === "true");
  else if (b.dataset.log) showLog(b.dataset.log);
  else if (b.dataset.stack) {
    api(`/api/stacks/${b.dataset.stack}/${b.dataset.action}`, { method: "POST" })
      .then(() => { toast(`${b.dataset.stack}: ${b.dataset.action}`); refreshAll(); })
      .catch(err => toast(err.message, true));
  }
});

async function refreshAll() {
  await Promise.all([renderSteps(), renderStacks(), renderContainers(), renderSystem()]);
  if (logStep) refreshLog();
}
refreshAll();
setInterval(refreshAll, 2500);
