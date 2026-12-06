import { api } from "./api.js";
import { drawBoard, gridCells } from "./board.js";
import { ago, esc, int, ms, statusChip } from "./format.js";
import {
  EXAMPLE,
  configName,
  emit,
  go,
  gridInfo,
  isCsp,
  on,
  sourceLabel,
  state,
} from "./state.js";

const root = document.getElementById("view-resolver");
const datasetCache = {};
let running = false;

const FAMILIES = [
  ["csp", "Busca CSP"],
  ["min-conflicts", "Min-Conflicts"],
  ["ortools", "OR-Tools · referência"],
];
const INFERENCES = [
  ["none", "Nenhuma"],
  ["forward-checking", "Forward checking"],
  ["ac3", "AC-3"],
];

root.innerHTML = `
<div class="grid-2">
  <div class="stack">
    <div class="card">
      <h2>Entrada</h2>
      <p>Cole a grade de 81 caracteres, linha por linha. Use 0 ou . para casa vazia.</p>
      <textarea class="input grid-input" id="r-grid" spellcheck="false" aria-label="Grade"></textarea>
      <div class="actions" style="margin: 16px 0 0">
        <div class="chips" id="r-grid-chips"></div>
        <span class="spacer"></span>
        <div class="rel">
          <button class="btn" id="r-pick">Exemplo ▾</button>
          <div class="popover hidden" id="r-popover">
            <label class="field">Conjunto<select class="input" id="r-dataset"></select></label>
            <label class="field">Puzzle<select class="input" id="r-puzzle"></select></label>
            <div class="actions" style="margin: 4px 0 0">
              <button class="btn small ghost" id="r-example">top95 · #001</button>
              <span class="spacer"></span>
              <button class="btn small dark" id="r-load">Carregar</button>
            </div>
          </div>
        </div>
        <button class="btn ghost" id="r-clear">Limpar</button>
      </div>
      <div class="message error hidden" id="r-grid-error"></div>
    </div>
    <div class="card">
      <h2>Tabuleiro</h2>
      <div class="board-wrap"><div id="r-board"></div></div>
      <div class="legend">
        <span><i style="background: var(--ink)"></i>pista</span>
        <span><i style="background: var(--blue)"></i>preenchida pelo solver</span>
      </div>
    </div>
  </div>
  <div>
    <div class="card">
      <h2>Algoritmo</h2>
      <p>Escolha a família e combine as técnicas. A interface monta o nome da configuração usado no benchmark.</p>
      <div class="label">Família</div>
      <div class="segmented" id="r-family"></div>
      <div style="display: flex; gap: 40px; flex-wrap: wrap">
        <div>
          <div class="label">Inferência</div>
          <div class="segmented" id="r-inference"></div>
        </div>
        <div>
          <div class="label">Heurísticas</div>
          <div style="display: flex; gap: 28px; padding-top: 8px">
            <label class="toggle" id="r-mrv-wrap"><input type="checkbox" id="r-mrv"><span class="track"></span>MRV</label>
            <label class="toggle" id="r-lcv-wrap"><input type="checkbox" id="r-lcv"><span class="track"></span>LCV</label>
          </div>
        </div>
      </div>
      <div class="config-row">
        Configuração <span class="chip warn" id="r-config"></span>
        <span class="hint" id="r-config-hint"></span>
      </div>
    </div>
    <div class="card">
      <h2>Limites da execução</h2>
      <p>Protegem a demonstração de puzzles que levariam minutos.</p>
      <div class="fields cols-4" style="margin-top: 16px">
        <label class="field">Timeout (s)<input class="input" type="number" min="0.1" step="0.5" id="r-timeout"></label>
        <label class="field">Máx. passos gravados<input class="input" type="number" min="0" step="100" id="r-events"></label>
        <label class="field">Seed<input class="input" type="number" step="1" id="r-seed"></label>
        <label class="field">Máx. iterações<input class="input" type="number" min="0" step="1000" id="r-iterations"></label>
      </div>
      <div class="actions" style="margin: 18px 0 0">
        <label class="toggle" id="r-record-wrap"><input type="checkbox" id="r-record"><span class="track"></span>Gravar passos para o replay</label>
        <span class="spacer"></span>
        <span class="small muted">Seed vale para Min-Conflicts e OR-Tools; iterações, só para Min-Conflicts</span>
      </div>
    </div>
    <div class="actions">
      <button class="btn primary" id="r-run">▶ Executar</button>
      <button class="btn" id="r-compare">Comparar todos os algoritmos</button>
      <span class="spacer"></span>
      <span class="kbd">Ctrl + Enter executa</span>
    </div>
    <div class="card hidden" id="r-result"></div>
  </div>
</div>`;

const $ = (id) => document.getElementById(id);
const gridInput = $("r-grid");

function segmented(element, options, current, disabled = () => false) {
  element.innerHTML = options
    .map(
      ([value, label]) =>
        `<button data-value="${value}" class="${value === current ? "active" : ""}" ${
          disabled(value) ? "disabled" : ""
        }>${label}</button>`,
    )
    .join("");
}

function ortoolsAvailable() {
  const item = state.catalog?.algorithms.find((a) => a.name === "ortools");
  return item ? item.available : true;
}

function renderAlgorithm() {
  const algorithm = state.algorithm;
  segmented($("r-family"), FAMILIES, algorithm.family, (value) => value === "ortools" && !ortoolsAvailable());
  const ortoolsButton = $("r-family").querySelector('[data-value="ortools"]');
  if (!ortoolsAvailable()) ortoolsButton.title = 'Instale o extra experiments: pip install -e ".[experiments]"';
  const csp = algorithm.family === "csp";
  segmented($("r-inference"), INFERENCES, algorithm.inference, () => !csp);
  const heuristicsOn = csp && algorithm.inference !== "none";
  $("r-mrv").checked = heuristicsOn && algorithm.mrv;
  $("r-lcv").checked = heuristicsOn && algorithm.lcv;
  $("r-mrv").disabled = !heuristicsOn;
  $("r-lcv").disabled = !heuristicsOn;
  $("r-mrv-wrap").classList.toggle("disabled", !heuristicsOn);
  $("r-lcv-wrap").classList.toggle("disabled", !heuristicsOn);
  $("r-config").textContent = configName(algorithm);
  $("r-config-hint").textContent = !csp
    ? algorithm.family === "ortools"
      ? "Solver externo: só uma régua de comparação"
      : "Busca local: sem inferência nem heurísticas"
    : "MRV e LCV ficam bloqueados com “Nenhuma”";
  const minConflicts = algorithm.family === "min-conflicts";
  $("r-iterations").disabled = !minConflicts;
  $("r-seed").disabled = csp;
  $("r-events").disabled = !csp || !state.limits.record;
  $("r-record").disabled = !csp;
  $("r-record-wrap").classList.toggle("disabled", !csp);
}

function renderLimits() {
  $("r-timeout").value = state.limits.timeout;
  $("r-events").value = state.limits.maxEvents;
  $("r-seed").value = state.limits.seed;
  $("r-iterations").value = state.limits.maxIterations;
  $("r-record").checked = state.limits.record;
}

function currentGrid() {
  return gridInfo(gridInput.value).grid.replaceAll(".", "0");
}

function renderGrid() {
  const info = gridInfo(gridInput.value);
  const chips = [];
  const lengthOk = info.complete;
  chips.push(`<span class="chip ${lengthOk ? "ok" : "bad"}">${info.length}/81${lengthOk ? " ✓" : ""}</span>`);
  chips.push(`<span class="chip">${info.clues} pistas</span>`);
  chips.push(`<span class="chip info">${esc(sourceLabel(state.source))}</span>`);
  $("r-grid-chips").innerHTML = chips.join("");
  const errorBox = $("r-grid-error");
  if (!info.valid) {
    errorBox.textContent = "Use só dígitos de 0 a 9 e ponto.";
    errorBox.classList.remove("hidden");
  } else {
    errorBox.classList.add("hidden");
  }
  const result = state.result;
  const grid = info.grid.padEnd(81, "0").slice(0, 81);
  const solution = result && result.grid === currentGrid() ? result.solution : null;
  drawBoard($("r-board"), gridCells(grid, solution));
}

function checkLine(ok, text) {
  if (ok === null || ok === undefined) return "";
  return `<span class="${ok ? "ok" : "bad"}">${ok ? "✓" : "✗"} ${text}</span>`;
}

function renderResult() {
  const box = $("r-result");
  if (running) {
    box.classList.remove("hidden");
    box.innerHTML = `<h2>Resultado</h2><p class="muted" style="margin-top: 12px">Executando ${esc(configName(state.algorithm))}…</p>`;
    return;
  }
  const result = state.result;
  if (!result) {
    box.classList.add("hidden");
    return;
  }
  box.classList.remove("hidden");
  if (result.failure) {
    box.innerHTML = `<h2>Resultado</h2><div class="message error">${esc(result.failure)}</div>`;
    return;
  }
  const metrics = result.metrics || {};
  const trace = state.trace;
  const isOrtools = result.algorithm === "ortools";
  const isMc = result.algorithm === "min-conflicts";
  let fourth = `<div class="metric"><div class="k">Eventos gravados</div><div class="v">—</div><div class="note">${
    isCsp(result.algorithm) ? "gravação desligada" : "replay só para a busca CSP"
  }</div></div>`;
  if (isMc) {
    fourth = `<div class="metric"><div class="k">Iterações</div><div class="v">${int(metrics.iterations)}</div><div class="note">conflitos: ${int(
      metrics.initial_conflicts,
    )} → ${int(metrics.final_conflicts)}</div></div>`;
  } else if (state.traceError) {
    fourth = `<div class="metric"><div class="k">Eventos gravados</div><div class="v">—</div><div class="note">${esc(state.traceError)}</div></div>`;
  } else if (trace) {
    const note = trace.truncated
      ? `limite atingido: o replay mostra os primeiros ${int(trace.events.length)}`
      : trace.status === "timeout"
        ? "a gravação também passou do timeout"
        : "execução inteira gravada";
    fourth = `<div class="metric"><div class="k">Eventos gravados</div><div class="v">${int(trace.events.length)}<small>de ${int(
      trace.total_events,
    )}</small></div><div class="note">${note}</div></div>`;
  }
  const message = {
    timeout: `Passou de ${result.timeout} s: a execução foi encerrada e conta como timeout.`,
    unsolved: "O algoritmo terminou sem encontrar solução: o puzzle não tem solução.",
    error: `Erro: ${esc(result.error)}`,
  }[result.status];
  const validation = result.validation || {};
  const clues = result.clues;
  box.innerHTML = `
    <h2>Resultado</h2>
    <div class="chips" style="margin-top: 14px">
      ${statusChip(result.status)}
      <span class="chip">${esc(result.algorithm)}</span>
      <span class="chip" id="r-ago">${ago(state.resultAt)}</span>
    </div>
    ${message ? `<div class="message ${result.status === "timeout" ? "info" : "error"}">${message}</div>` : ""}
    <div class="metrics">
      <div class="metric"><div class="k">Tempo</div><div class="v">${ms(metrics.elapsed)}<small>ms</small></div></div>
      <div class="metric"><div class="k">Nós expandidos</div><div class="v">${isOrtools ? "—" : int(metrics.nodes)}</div>${
        isOrtools ? '<div class="note">solver externo: não conta nós</div>' : ""
      }</div>
      <div class="metric"><div class="k">Retrocessos</div><div class="v">${isOrtools || isMc ? "—" : int(metrics.backtracks)}</div></div>
      ${fourth}
    </div>
    <div class="checks">
      ${checkLine(validation.constraints, `27 restrições Alldiff respeitadas${validation.constraints === false ? ` (${validation.units_ok} de 27)` : ""}`)}
      ${checkLine(validation.clues_preserved, `${clues} pistas preservadas`)}
      <span class="spacer"></span>
      <button class="btn dark" id="r-to-replay" ${trace && trace.events.length ? "" : "disabled"}>Ver passo a passo →</button>
    </div>`;
  $("r-to-replay").onclick = () => go("passo");
}

function readLimits() {
  const number = (id, fallback) => {
    const value = Number($(id).value);
    return Number.isFinite(value) ? value : fallback;
  };
  state.limits.timeout = number("r-timeout", 10);
  state.limits.maxEvents = Math.max(0, Math.round(number("r-events", 500)));
  state.limits.seed = Math.round(number("r-seed", 0));
  state.limits.maxIterations = Math.max(0, Math.round(number("r-iterations", 50000)));
  state.limits.record = $("r-record").checked;
}

async function run() {
  if (running) return;
  readLimits();
  const info = gridInfo(gridInput.value);
  if (!info.complete) {
    state.result = { failure: `A grade precisa ter 81 caracteres válidos (tem ${info.length}).` };
    renderResult();
    return;
  }
  const algorithm = configName(state.algorithm);
  const grid = currentGrid();
  running = true;
  $("r-run").disabled = true;
  state.trace = null;
  state.traceError = null;
  renderResult();
  try {
    const result = await api("/api/solve", {
      method: "POST",
      body: {
        grid,
        algorithm,
        timeout: state.limits.timeout,
        seed: state.limits.seed,
        max_iterations: algorithm === "min-conflicts" ? state.limits.maxIterations : null,
      },
    });
    state.result = result;
    state.resultAt = new Date();
    if (state.limits.record && isCsp(algorithm) && state.limits.maxEvents > 0) {
      try {
        state.trace = await api("/api/replay", {
          method: "POST",
          body: { grid, algorithm, timeout: state.limits.timeout, max_events: state.limits.maxEvents },
        });
        state.trace.source = state.source;
        state.trace.measured = result;
      } catch (error) {
        state.traceError = error.message;
      }
    }
  } catch (error) {
    state.result = { failure: error.message };
  } finally {
    running = false;
    $("r-run").disabled = false;
  }
  renderResult();
  renderGrid();
  emit("result");
}

async function loadDataset(name) {
  if (!datasetCache[name]) {
    datasetCache[name] = (await api(`/api/datasets/${encodeURIComponent(name)}`)).puzzles;
  }
  return datasetCache[name];
}

async function fillPuzzles() {
  const name = $("r-dataset").value;
  const select = $("r-puzzle");
  select.innerHTML = "<option>carregando…</option>";
  try {
    const puzzles = await loadDataset(name);
    select.innerHTML = puzzles
      .map((p) => `<option value="${esc(p.id)}">${esc(p.id)} · ${esc(p.difficulty)} · ${p.clues} pistas</option>`)
      .join("");
  } catch (error) {
    select.innerHTML = `<option>${esc(error.message)}</option>`;
  }
}

function setGrid(grid, source) {
  gridInput.value = grid;
  state.grid = grid;
  state.source = source;
  renderGrid();
  emit("grid");
}

$("r-pick").onclick = async () => {
  const popover = $("r-popover");
  popover.classList.toggle("hidden");
  if (!popover.classList.contains("hidden") && !$("r-dataset").options.length) {
    const datasets = (state.catalog?.datasets || []).filter((d) => d.available);
    $("r-dataset").innerHTML = datasets
      .map((d) => `<option value="${esc(d.name)}">${esc(d.name)} · ${d.puzzles} puzzles</option>`)
      .join("");
    await fillPuzzles();
  }
};
$("r-dataset").onchange = fillPuzzles;
$("r-load").onclick = async () => {
  const name = $("r-dataset").value;
  const puzzles = await loadDataset(name);
  const puzzle = puzzles.find((p) => p.id === $("r-puzzle").value);
  if (puzzle) setGrid(puzzle.grid, { dataset: name, id: puzzle.id, difficulty: puzzle.difficulty });
  $("r-popover").classList.add("hidden");
};
$("r-example").onclick = () => {
  setGrid(EXAMPLE.grid, EXAMPLE.source);
  $("r-popover").classList.add("hidden");
};
$("r-clear").onclick = () => {
  setGrid("", null);
  gridInput.focus();
};
gridInput.addEventListener("input", () => {
  state.grid = gridInput.value;
  state.source = null;
  renderGrid();
  emit("grid");
});

$("r-family").onclick = (event) => {
  const button = event.target.closest("button[data-value]");
  if (!button || button.disabled) return;
  state.algorithm.family = button.dataset.value;
  renderAlgorithm();
};
$("r-inference").onclick = (event) => {
  const button = event.target.closest("button[data-value]");
  if (!button || button.disabled) return;
  state.algorithm.inference = button.dataset.value;
  if (button.dataset.value === "none") {
    state.algorithm.mrv = false;
    state.algorithm.lcv = false;
  }
  renderAlgorithm();
};
$("r-mrv").onchange = () => {
  state.algorithm.mrv = $("r-mrv").checked;
  renderAlgorithm();
};
$("r-lcv").onchange = () => {
  state.algorithm.lcv = $("r-lcv").checked;
  renderAlgorithm();
};
$("r-record").onchange = () => {
  state.limits.record = $("r-record").checked;
  renderAlgorithm();
};
$("r-run").onclick = run;
$("r-compare").onclick = () => {
  readLimits();
  go("comparar");
  emit("compare-all");
};
root.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
    event.preventDefault();
    run();
  }
});
document.addEventListener("click", (event) => {
  const popover = $("r-popover");
  if (!popover.classList.contains("hidden") && !event.target.closest(".rel")) {
    popover.classList.add("hidden");
  }
});
setInterval(() => {
  const label = document.getElementById("r-ago");
  if (label) label.textContent = ago(state.resultAt);
}, 5000);

on("catalog", renderAlgorithm);
on("apply-config", () => {
  renderAlgorithm();
  renderGrid();
});

export function initResolver() {
  gridInput.value = state.grid;
  renderLimits();
  renderAlgorithm();
  renderGrid();
}

export function currentPuzzle() {
  const info = gridInfo(gridInput.value);
  return { grid: info.complete ? info.grid.replaceAll(".", "0") : null, info, source: state.source };
}

export function setGridFromOutside(grid, source) {
  setGrid(grid, source);
}

export { run as runResolver };
