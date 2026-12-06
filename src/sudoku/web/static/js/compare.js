import { api } from "./api.js";
import { drawBoard, gridCells } from "./board.js";
import { esc, int, ms, seconds, statusChip } from "./format.js";
import { openReplay } from "./replay.js";
import { currentPuzzle } from "./resolver.js";
import { emit, isCsp, on, sourceLabel, state } from "./state.js";

const root = document.getElementById("view-comparar");
const selected = new Set();
let job = null;
let poller = null;
let sortBy = "config";
let chosen = null;
let starting = false;

root.innerHTML = `
<div class="grid-side">
  <div class="stack">
    <div class="card">
      <h2>Puzzle</h2>
      <p class="sub">O mesmo puzzle da aba Resolver.</p>
      <div style="margin-top: 16px"><div id="c-board"></div></div>
      <div class="chips" id="c-puzzle-chips" style="margin-top: 14px"></div>
    </div>
    <div class="card">
      <h2>Algoritmos</h2>
      <p class="sub" id="c-algo-count"></p>
      <div class="segmented" id="c-preset" style="margin-top: 14px">
        <button data-preset="all">Todos</button><button data-preset="csp">Só CSP</button><button data-preset="none">Nenhum</button>
      </div>
      <div class="algo-chips" id="c-algos"></div>
    </div>
    <div class="card">
      <h2>Condições</h2>
      <div class="fields cols-2" style="margin-top: 16px">
        <label class="field">Timeout por algoritmo (s)<input class="input" type="number" min="0.1" step="0.5" id="c-timeout" value="2"></label>
        <label class="field">Repetições<input class="input" type="number" min="1" max="20" step="1" id="c-repeat" value="1"></label>
        <label class="field">Seed<input class="input" type="number" step="1" id="c-seed" value="0"></label>
      </div>
      <p class="note">Cada algoritmo roda em processo separado, com o mesmo timeout, pelo mesmo mecanismo do benchmark. A tabela mostra a mediana das repetições.</p>
    </div>
    <div class="actions" style="margin: 0">
      <button class="btn primary" id="c-run">▶ Rodar comparação</button>
      <button class="btn ghost" id="c-cancel" disabled>Cancelar</button>
    </div>
  </div>
  <div>
    <div class="banner" id="c-banner">Escolha os algoritmos e clique em Rodar comparação.</div>
    <div class="highlights hidden" id="c-highlights"></div>
    <div class="card hidden" id="c-table-card">
      <div class="card-head">
        <div>
          <h2>Resultado da comparação</h2>
          <p class="sub" id="c-table-sub"></p>
        </div>
        <div class="actions" style="margin: 0">
          <span class="small muted">Ordenar por</span>
          <select class="input" id="c-sort" style="width: auto">
            <option value="config">Configuração</option>
            <option value="elapsed">Tempo</option>
            <option value="nodes">Nós</option>
          </select>
          <button class="btn ghost" id="c-export">Exportar CSV</button>
        </div>
      </div>
      <table class="data" style="margin-top: 14px">
        <thead><tr><th>Algoritmo</th><th>Status</th><th class="num">Tempo (ms)</th><th class="num">Nós</th><th class="num">Retroc.</th><th>Nós expandidos · escala log</th></tr></thead>
        <tbody id="c-rows"></tbody>
      </table>
    </div>
  </div>
</div>`;

const $ = (id) => document.getElementById(id);

function algorithms() {
  return state.catalog ? state.catalog.algorithms : [];
}

function renderPuzzle() {
  const puzzle = currentPuzzle();
  const grid = puzzle.info.grid.padEnd(81, "0").slice(0, 81);
  drawBoard($("c-board"), gridCells(grid), { mini: true });
  const chips = [`<span class="chip info">${esc(sourceLabel(puzzle.source))}</span>`, `<span class="chip">${puzzle.info.clues} pistas</span>`];
  if (puzzle.source) chips.push(`<span class="chip">${esc(puzzle.source.difficulty)}</span>`);
  if (!puzzle.grid) chips.push('<span class="chip bad">grade incompleta</span>');
  $("c-puzzle-chips").innerHTML = chips.join("");
  updateButtons();
}

function renderAlgorithms() {
  const items = algorithms();
  $("c-algos").innerHTML = items
    .map(
      (item) =>
        `<button class="algo-chip ${selected.has(item.name) ? "on" : ""} ${item.reference ? "ref" : ""}" data-name="${esc(item.name)}" ${
          item.available ? "" : 'disabled title="instale o extra experiments"'
        }>${esc(item.name)}</button>`,
    )
    .join("");
  $("c-algo-count").textContent = `${selected.size} selecionados. OR-Tools entra só como régua de comparação.`;
  updateButtons();
}

function preset(kind) {
  selected.clear();
  for (const item of algorithms()) {
    if (!item.available) continue;
    if (kind === "all" || (kind === "csp" && item.family === "csp")) selected.add(item.name);
  }
  renderAlgorithms();
}

function running() {
  return job && job.status === "running";
}

function updateButtons() {
  const puzzle = currentPuzzle();
  $("c-run").disabled = running() || starting || !puzzle.grid || selected.size === 0;
  $("c-cancel").disabled = !running() || job.cancel_requested;
}

function sortedRows(rows) {
  const copy = [...rows];
  const key = (row) => (sortBy === "elapsed" ? row.elapsed : row.nodes);
  if (sortBy !== "config") {
    copy.sort((a, b) => {
      const va = key(a);
      const vb = key(b);
      if (va === null || va === undefined) return 1;
      if (vb === null || vb === undefined) return -1;
      return va - vb;
    });
  }
  return copy;
}

function renderTable() {
  if (!job) return;
  const rows = job.comparison || [];
  const finished = rows.filter((row) => row.status === "solved");
  const nodeValues = finished.filter((row) => row.algorithm !== "ortools" && row.nodes).map((row) => row.nodes);
  const maxLog = Math.log10(Math.max(10, ...nodeValues) + 1);
  const timeoutLabel = `> ${job.parameters.timeout} s`;
  $("c-rows").innerHTML = sortedRows(rows)
    .map((row) => {
      const isRef = row.algorithm === "ortools";
      let bar = "";
      if (row.status === "pending") {
        bar = '<span class="small muted">aguardando…</span>';
      } else if (row.status === "timeout") {
        bar = `<div class="bar-cell"><div class="bar empty wide"></div><span class="t" style="color: var(--red)">${timeoutLabel}</span></div>`;
      } else if (isRef) {
        bar = '<span class="small muted">solver externo: não conta nós</span>';
      } else if (row.nodes !== null && row.nodes !== undefined) {
        const width = (Math.log10(row.nodes + 1) / maxLog) * 100;
        const tone = chosen === row.algorithm ? "warn" : "";
        bar = `<div class="bar-cell"><div class="bar wide ${tone}"><span style="width: ${width}%"></span></div><span class="t">${int(row.nodes)}</span></div>`;
      } else if (row.error) {
        bar = `<span class="small" style="color: var(--red)">${esc(row.error)}</span>`;
      }
      const solved = row.status === "solved";
      return `<tr class="${chosen === row.algorithm ? "selected" : ""} ${isCsp(row.algorithm) && solved ? "clickable" : ""}" data-name="${esc(row.algorithm)}">
        <td class="name">${esc(row.algorithm)}</td>
        <td>${row.status === "pending" ? '<span class="chip">aguardando</span>' : statusChip(row.status)}</td>
        <td class="num">${solved ? ms(row.elapsed) : "—"}</td>
        <td class="num">${solved && !isRef ? int(row.nodes) : "—"}</td>
        <td class="num">${solved && !isRef && row.algorithm !== "min-conflicts" ? int(row.backtracks) : "—"}</td>
        <td style="width: 34%">${bar}</td>
      </tr>`;
    })
    .join("");
  const repeat = job.parameters.repeat;
  $("c-table-sub").textContent = `${job.parameters.label || "puzzle"} · ${
    repeat > 1 ? `mediana de ${repeat} repetições` : "1 repetição"
  } · timeout de ${job.parameters.timeout} s por algoritmo`;
  renderHighlights(rows);
}

function renderHighlights(rows) {
  const box = $("c-highlights");
  const done = rows.filter((row) => row.status !== "pending");
  if (!done.length) {
    box.classList.add("hidden");
    return;
  }
  box.classList.remove("hidden");
  const solved = done.filter((row) => row.status === "solved");
  const fastest = [...solved].sort((a, b) => a.elapsed - b.elapsed)[0];
  const fewest = solved
    .filter((row) => row.algorithm !== "ortools" && row.nodes !== null)
    .sort((a, b) => a.nodes - b.nodes)[0];
  const failed = done.filter((row) => row.status !== "solved");
  box.innerHTML = `
    <div class="highlight"><div class="label">Mais rápido</div><div class="v">${fastest ? `${ms(fastest.elapsed)} ms` : "—"}</div><div class="d">${
      fastest ? esc(fastest.algorithm) : "nenhum resolveu"
    }</div></div>
    <div class="highlight"><div class="label">Menos nós</div><div class="v">${fewest ? int(fewest.nodes) : "—"}</div><div class="d">${
      fewest ? `${esc(fewest.algorithm)}${fewest.backtracks !== null && fewest.algorithm !== "min-conflicts" ? ` · ${int(fewest.backtracks)} retrocessos` : ""}` : ""
    }</div></div>
    <div class="highlight"><div class="label">Não terminaram</div><div class="v">${failed.length} de ${done.length}</div><div class="d">${
      failed.length ? `${failed.map((row) => esc(row.algorithm)).join(", ")}` : "todos resolveram"
    }</div></div>`;
}

function renderBanner(message = null, tone = "") {
  const banner = $("c-banner");
  banner.className = `banner ${tone}`;
  if (message) {
    banner.innerHTML = esc(message);
    return;
  }
  if (!job) return;
  const replayTarget = chosen && isCsp(chosen) ? chosen : null;
  const link = replayTarget
    ? `<span class="spacer"></span><button class="linkish" id="c-open">Abrir ${esc(replayTarget)} no passo a passo →</button>`
    : "";
  if (job.status === "running") {
    banner.className = "banner";
    banner.innerHTML = `Rodando: ${job.done} de ${job.total} execuções · ${seconds(job.elapsed)}${
      job.cancel_requested ? " · cancelando depois da execução atual…" : ""
    }`;
  } else if (job.status === "done") {
    banner.className = "banner ok";
    banner.innerHTML = `✓ Comparação concluída: ${job.done} execuções em ${seconds(job.elapsed)}${link}`;
  } else if (job.status === "cancelled") {
    banner.innerHTML = `Comparação cancelada depois de ${job.done} de ${job.total} execuções.${link}`;
  } else {
    banner.className = "banner error";
    banner.innerHTML = `A comparação falhou: ${esc(job.error || "erro desconhecido")}`;
  }
  const open = document.getElementById("c-open");
  if (open) open.onclick = openChosen;
}

async function openChosen() {
  const row = (job.comparison || []).find((item) => item.algorithm === chosen);
  try {
    await openReplay(job.parameters.grid, chosen, row ? { status: row.status, metrics: { elapsed: row.elapsed } } : null, state.source);
  } catch (error) {
    renderBanner(error.message, "error");
  }
}

function pickDefault() {
  const rows = (job && job.comparison) || [];
  if (chosen && rows.some((row) => row.algorithm === chosen && row.status === "solved")) return;
  const csp = rows.filter((row) => row.status === "solved" && isCsp(row.algorithm)).sort((a, b) => a.elapsed - b.elapsed);
  chosen = csp.length ? csp[0].algorithm : null;
}

function render() {
  $("c-table-card").classList.toggle("hidden", !job);
  if (job && job.status !== "running") pickDefault();
  renderTable();
  renderBanner();
  updateButtons();
  emit("busy");
}

async function poll() {
  if (!job) return;
  try {
    job = await api(`/api/jobs/${job.id}`);
  } catch (error) {
    renderBanner(error.message, "error");
    stopPolling();
    return;
  }
  render();
  if (job.status !== "running") stopPolling();
}

function stopPolling() {
  if (poller) clearInterval(poller);
  poller = null;
}

export function attachCompare(snapshot) {
  job = snapshot;
  chosen = null;
  render();
  stopPolling();
  if (job.status === "running") poller = setInterval(poll, 500);
}

async function start() {
  const puzzle = currentPuzzle();
  if (!puzzle.grid || !selected.size || starting) return;
  starting = true;
  updateButtons();
  const ordered = algorithms().map((item) => item.name).filter((name) => selected.has(name));
  try {
    const snapshot = await api("/api/jobs/compare", {
      method: "POST",
      body: {
        grid: puzzle.grid,
        algorithms: ordered,
        timeout: Number($("c-timeout").value) || 2,
        repeat: Math.max(1, Math.round(Number($("c-repeat").value) || 1)),
        seed: Math.round(Number($("c-seed").value) || 0),
        label: sourceLabel(puzzle.source),
        max_iterations: state.limits.maxIterations,
      },
    });
    attachCompare(snapshot);
  } catch (error) {
    renderBanner(error.message, "error");
  } finally {
    starting = false;
    updateButtons();
  }
}

$("c-preset").onclick = (event) => {
  const button = event.target.closest("[data-preset]");
  if (button) preset(button.dataset.preset);
};
$("c-algos").onclick = (event) => {
  const button = event.target.closest("[data-name]");
  if (!button || button.disabled) return;
  const name = button.dataset.name;
  if (selected.has(name)) selected.delete(name);
  else selected.add(name);
  renderAlgorithms();
};
$("c-run").onclick = start;
$("c-cancel").onclick = async () => {
  if (!running()) return;
  try {
    job = await api(`/api/jobs/${job.id}/cancel`, { method: "POST" });
    render();
  } catch (error) {
    renderBanner(error.message, "error");
  }
};
$("c-sort").onchange = (event) => {
  sortBy = event.target.value;
  renderTable();
};
$("c-rows").onclick = (event) => {
  const row = event.target.closest("tr.clickable");
  if (!row) return;
  chosen = row.dataset.name;
  renderTable();
  renderBanner();
};
$("c-export").onclick = () => {
  if (!job) return;
  const header = ["algorithm", "status", "runs", "solved_runs", "elapsed", "nodes", "backtracks", "timeout_limit"];
  const lines = [header.join(",")];
  for (const row of job.comparison || []) {
    lines.push(header.map((key) => (row[key] === null || row[key] === undefined ? "" : row[key])).join(","));
  }
  const blob = new Blob([`${lines.join("\n")}\n`], { type: "text/csv" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "comparacao.csv";
  link.click();
  URL.revokeObjectURL(link.href);
};

on("catalog", () => preset("all"));
on("grid", renderPuzzle);
on("compare-all", () => {
  $("c-timeout").value = Math.min(state.limits.timeout, 2) || 2;
  preset("all");
  renderPuzzle();
  start();
});

export function renderCompare() {
  renderPuzzle();
  renderAlgorithms();
}

export function compareRunning() {
  return running();
}
