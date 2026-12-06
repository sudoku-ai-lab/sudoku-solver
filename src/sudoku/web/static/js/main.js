import { api } from "./api.js";
import { attachBenchmark, renderBenchmark } from "./benchmark.js";
import { attachCompare, renderCompare } from "./compare.js";
import { leaveReplay, renderReplay } from "./replay.js";
import { initResolver } from "./resolver.js";
import { emit, on, state } from "./state.js";

const VIEWS = ["resolver", "passo", "comparar", "benchmark"];
const pill = document.getElementById("api-pill");

function route() {
  const view = VIEWS.includes(location.hash.slice(1)) ? location.hash.slice(1) : "resolver";
  for (const name of VIEWS) {
    document.getElementById(`view-${name}`).classList.toggle("active", name === view);
  }
  document.querySelectorAll("#tabs .tab").forEach((tab) => {
    tab.classList.toggle("active", tab.dataset.view === view);
  });
  if (view !== "passo") leaveReplay();
  if (view === "passo") renderReplay();
  if (view === "comparar") renderCompare();
  if (view === "benchmark") renderBenchmark();
}

async function health() {
  try {
    const data = await api("/api/health");
    pill.className = data.busy ? "api-pill busy" : "api-pill";
    const active = data.active ? ` · ${data.active.kind === "benchmark" ? "benchmark" : "comparação"} rodando` : "";
    pill.textContent = `API local · ${location.host}${active}`;
  } catch {
    pill.className = "api-pill offline";
    pill.textContent = "API local fora do ar";
  }
}

async function boot() {
  initResolver();
  route();
  await health();
  try {
    state.catalog = await api("/api/catalog");
    state.limits.timeout = state.catalog.defaults.timeout;
    state.limits.maxEvents = state.catalog.defaults.max_events;
    state.limits.maxIterations = state.catalog.defaults.max_iterations;
    initResolver();
    emit("catalog");
  } catch (error) {
    pill.className = "api-pill offline";
    pill.textContent = "API local fora do ar";
  }
  try {
    const { job } = await api("/api/jobs/active");
    if (job && job.kind === "compare") attachCompare(job);
    if (job && job.kind === "benchmark") attachBenchmark(job);
  } catch {
    return;
  }
  route();
}

on("busy", health);
window.addEventListener("hashchange", route);
setInterval(health, 5000);
boot();
