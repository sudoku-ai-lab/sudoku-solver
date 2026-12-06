import { api } from "./api.js";
import { clock, esc, int, ms, pct, seconds } from "./format.js";
import { emit, on, state } from "./state.js";

const root = document.getElementById("view-benchmark");
const LEVELS = { easy: "fácil", medium: "médio", hard: "difícil", "very-hard": "muito difícil" };
const FIGURES = {
  "01_tempo_execucao.png": "Tempo de execução",
  "02_taxa_sucesso.png": "Taxa de sucesso",
  "03_metricas_busca_csp.png": "Nós e retrocessos (CSP)",
  "04_desempenho_por_dificuldade.png": "Desempenho por dificuldade",
  "05_limitacoes_e_tradeoffs.png": "Limitações e trade-offs",
};

let mode = "results";
let job = null;
let poller = null;
let runs = [];
let runId = null;
let summaryData = null;
let filters = { dataset: "", difficulty: "" };
let search = { q: "", offset: 0, rows: [], total: 0 };
let selectedAlgo = null;
const setup = { datasets: new Set(), algorithms: new Set(), limit: 30, repeat: 1, timeout: 2, seed: 0, name: "" };
let setupReady = false;
let searchTimer = null;

function defaultName() {
  const now = new Date();
  const pad = (value) => String(value).padStart(2, "0");
  return `benchmark-${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}-${pad(now.getHours())}${pad(now.getMinutes())}${pad(
    now.getSeconds(),
  )}`;
}

function levelText(levels) {
  const keys = Object.keys(levels || {});
  if (keys.length === 1) return LEVELS[keys[0]] || keys[0];
  return `${keys.length} níveis`;
}

function initSetup() {
  if (setupReady || !state.catalog) return;
  for (const dataset of state.catalog.datasets) if (dataset.available) setup.datasets.add(dataset.name);
  for (const item of state.catalog.algorithms) if (item.available) setup.algorithms.add(item.name);
  setupReady = true;
}

function running() {
  return job && job.status === "running";
}

function setupCard() {
  const locked = running();
  const datasets = (state.catalog?.datasets || [])
    .map((dataset) => {
      const count = Math.min(setup.limit || dataset.puzzles, dataset.puzzles);
      return `<label class="check-row"><input type="checkbox" data-dataset="${esc(dataset.name)}" ${setup.datasets.has(dataset.name) ? "checked" : ""} ${
        locked || !dataset.available ? "disabled" : ""
      }>${esc(dataset.name)}<span class="meta">${dataset.available ? `${count} de ${dataset.puzzles} · ${levelText(dataset.levels)}` : "arquivo ausente"}</span></label>`;
    })
    .join("");
  const algorithms = (state.catalog?.algorithms || [])
    .map(
      (item) =>
        `<button class="algo-chip ${setup.algorithms.has(item.name) ? "on" : ""} ${item.reference ? "ref" : ""}" data-algo="${esc(item.name)}" ${
          locked || !item.available ? "disabled" : ""
        }>${esc(item.name)}</button>`,
    )
    .join("");
  const disabled = locked ? "disabled" : "";
  return `
    <div class="card">
      <h2>Configuração da rodada</h2>
      <p class="sub">${locked ? "Bloqueada enquanto a rodada roda." : "Os mesmos parâmetros do comando python -m sudoku.benchmark."}</p>
      <div class="label">Conjuntos</div>
      <div id="b-datasets">${datasets}</div>
      <div class="label">Algoritmos</div>
      <div class="algo-chips" id="b-algos" style="margin-top: 0">${algorithms}</div>
      <div class="fields cols-2" style="margin-top: 18px">
        <label class="field">Primeiros N por conjunto<input class="input" type="number" min="1" id="b-limit" value="${setup.limit ?? ""}" ${disabled}></label>
        <label class="field">Repetições<input class="input" type="number" min="1" max="20" id="b-repeat" value="${setup.repeat}" ${disabled}></label>
        <label class="field">Timeout (s)<input class="input" type="number" min="0.1" step="0.5" id="b-timeout" value="${setup.timeout}" ${disabled}></label>
        <label class="field">Seed base<input class="input" type="number" step="1" id="b-seed" value="${setup.seed}" ${disabled}></label>
      </div>
      <label class="field" style="margin-top: 16px">Nome da rodada<input class="input" id="b-name" value="${esc(setup.name)}" ${disabled}></label>
    </div>
    <div class="actions">
      ${
        locked
          ? `<button class="btn" id="b-cancel" ${job.cancel_requested ? "disabled" : ""}>■ Cancelar rodada</button><span class="small muted">Resultados parciais são salvos</span>`
          : '<button class="btn primary" id="b-start">▶ Iniciar rodada</button><button class="btn ghost" id="b-back">Ver resultados salvos</button>'
      }
    </div>
    <div class="message error hidden" id="b-error"></div>`;
}

function estimate() {
  const datasets = (state.catalog?.datasets || []).filter((d) => setup.datasets.has(d.name));
  const puzzles = datasets.reduce((sum, d) => sum + Math.min(setup.limit || d.puzzles, d.puzzles), 0);
  return puzzles * setup.algorithms.size * (setup.repeat || 1);
}

function progressCards() {
  if (!job) {
    const total = estimate();
    return `
      <div class="card">
        <h2>Nova rodada</h2>
        <p class="sub">Grava CSV e JSON em experiments/results/, no mesmo formato do terminal, e gera os gráficos ao final se o matplotlib estiver instalado.</p>
        <div class="big-count"><span class="n">${int(total)}</span><span class="muted">execuções previstas</span></div>
        <p class="note">No pior caso, cada execução usa o timeout inteiro: até ${seconds(total * (setup.timeout || 0))}. Enquanto a rodada roda, a interface não aceita outras execuções, para não distorcer os tempos.</p>
      </div>`;
  }
  const percent = job.total ? (job.done / job.total) * 100 : 0;
  const last = job.log.length ? job.log[job.log.length - 1] : null;
  const statusChip = {
    running: '<span class="chip warn">● rodando</span>',
    done: '<span class="chip ok">✓ concluída</span>',
    cancelled: '<span class="chip">cancelada</span>',
    failed: '<span class="chip bad">falhou</span>',
  }[job.status];
  const perTotal = job.per_algorithm_total;
  const perAlgorithm = job.per_algorithm
    .map((item) => {
      const done = item.done || 0;
      const solved = item.solved || 0;
      const timeouts = item.timeout || 0;
      const others = done - solved - timeouts;
      const rate = done ? (solved / done) * 100 : 0;
      const tone = !done ? "" : rate >= 97 ? "ok" : rate < 70 ? "bad" : "warn";
      return `<span class="name">${esc(item.algorithm)}</span>
        <div class="split-bar"><span class="s" style="width: ${(solved / perTotal) * 100}%"></span><span class="t" style="width: ${(timeouts / perTotal) * 100}%"></span><span class="o" style="width: ${(others / perTotal) * 100}%"></span></div>
        <span class="muted">${done}/${perTotal}</span>
        <span class="pct ${tone}">${done ? `${Math.round(rate)}% ok` : "—"}</span>`;
    })
    .join("");
  const log = job.log
    .slice(-14)
    .map((row) => {
      const status = row.status === "solved" ? "solved" : row.status;
      const detail =
        row.status === "solved"
          ? `${ms(row.elapsed).padStart(9)} ms ${row.nodes !== "" && row.algorithm !== "ortools" ? `${String(row.nodes).padStart(6)} nós` : ""}`
          : row.status === "timeout"
            ? `> ${row.timeout_limit} s`
            : "";
      const css = row.status === "timeout" ? "timeout" : row.status === "error" ? "error" : "";
      return `<span class="${css}">[${row.time}] ${esc(row.dataset)} ${esc(row.difficulty)} ${esc(row.puzzle_id)}  ${esc(row.algorithm).padEnd(26)} ${status.padEnd(8)} ${detail}</span>`;
    })
    .join("\n");
  const finished = job.status !== "running";
  return `
    ${
      finished
        ? `<div class="banner ${job.status === "done" ? "ok" : job.status === "failed" ? "error" : ""}">${
            job.status === "done"
              ? `✓ Rodada concluída: ${int(job.done)} execuções em ${seconds(job.elapsed)}.`
              : job.status === "cancelled"
                ? `Rodada cancelada depois de ${int(job.done)} de ${int(job.total)} execuções. O CSV parcial foi salvo.`
                : `A rodada falhou: ${esc(job.error)}`
          }${job.figures_error ? ` Gráficos não gerados: ${esc(job.figures_error)}` : ""}<span class="spacer"></span>${
            job.done ? '<button class="linkish" id="b-see">Ver resultados →</button>' : ""
          }</div>`
        : ""
    }
    <div class="card">
      <h2>Rodada ${finished ? "" : "em andamento"}</h2>
      <div class="actions" style="margin: 12px 0 0">
        <div class="chips">${statusChip}<span class="chip">${esc(job.name)}</span></div>
        <span class="spacer"></span>
        <span class="small muted mono">iniciada às ${clock(new Date(job.started_at))} · ${seconds(job.elapsed)} decorridos</span>
      </div>
      <div class="big-count"><span class="n">${int(job.done)}</span><span class="muted">de ${int(job.total)} execuções · ${Math.round(percent)}%</span></div>
      <div class="progress"><span style="width: ${percent}%"></span></div>
      <div class="counter-row">
        <div class="counter"><div class="k">Resolvidos</div><div class="v ok">${int(job.counts.solved)}</div></div>
        <div class="counter"><div class="k">Timeout</div><div class="v bad">${int(job.counts.timeout)}</div></div>
        <div class="counter"><div class="k">Sem solução</div><div class="v">${int(job.counts.unsolved)}</div></div>
        <div class="counter"><div class="k">Erro</div><div class="v">${int(job.counts.error)}</div></div>
        <div class="counter grow"><div class="k">Última</div><div class="small mono">${
          last ? `${esc(last.dataset)} · ${esc(last.puzzle_id)} · ${esc(last.algorithm)}` : "aguardando a primeira execução…"
        }</div></div>
        <div class="counter"><div class="k">Restante (estim.)</div><div class="v">${job.remaining !== null ? `~ ${seconds(Math.round(job.remaining))}` : "—"}</div></div>
      </div>
    </div>
    <div class="card">
      <h2>Por algoritmo</h2>
      <p class="sub">Verde = resolvido, vermelho = timeout. Atualiza a cada execução concluída.</p>
      <div class="algo-progress">${perAlgorithm}</div>
    </div>
    <div class="card">
      <h2>Log ao vivo</h2>
      <div class="log">${log || "aguardando…"}</div>
    </div>`;
}

function renderSetup() {
  initSetup();
  if (!setup.name) setup.name = defaultName();
  root.innerHTML = `<div class="grid-side"><div>${setupCard()}</div><div class="stack">${progressCards()}</div></div>`;
  const log = root.querySelector(".log");
  if (log) log.scrollTop = log.scrollHeight;
  bindSetup();
}

function readSetup() {
  const number = (id, fallback) => {
    const element = document.getElementById(id);
    if (!element || element.value === "") return fallback;
    const value = Number(element.value);
    return Number.isFinite(value) ? value : fallback;
  };
  setup.limit = number("b-limit", null);
  setup.repeat = Math.max(1, Math.round(number("b-repeat", 1)));
  setup.timeout = number("b-timeout", 2);
  setup.seed = Math.round(number("b-seed", 0));
  const name = document.getElementById("b-name");
  if (name) setup.name = name.value.trim();
}

function bindSetup() {
  const show = (message) => {
    const box = document.getElementById("b-error");
    box.textContent = message;
    box.classList.remove("hidden");
  };
  root.querySelectorAll("[data-dataset]").forEach((input) => {
    input.onchange = () => {
      readSetup();
      if (input.checked) setup.datasets.add(input.dataset.dataset);
      else setup.datasets.delete(input.dataset.dataset);
      renderSetup();
    };
  });
  const algos = document.getElementById("b-algos");
  if (algos) {
    algos.onclick = (event) => {
      const button = event.target.closest("[data-algo]");
      if (!button || button.disabled) return;
      readSetup();
      const name = button.dataset.algo;
      if (setup.algorithms.has(name)) setup.algorithms.delete(name);
      else setup.algorithms.add(name);
      renderSetup();
    };
  }
  for (const id of ["b-limit", "b-repeat", "b-timeout"]) {
    const input = document.getElementById(id);
    if (input) {
      input.onchange = () => {
        readSetup();
        renderSetup();
      };
    }
  }
  const start = document.getElementById("b-start");
  if (start) {
    start.onclick = async () => {
      readSetup();
      const order = (state.catalog?.algorithms || []).map((item) => item.name);
      start.disabled = true;
      try {
        const snapshot = await api("/api/jobs/benchmark", {
          method: "POST",
          body: {
            datasets: [...setup.datasets],
            algorithms: order.filter((name) => setup.algorithms.has(name)),
            timeout: setup.timeout,
            repeat: setup.repeat,
            seed: setup.seed,
            limit: setup.limit,
            name: setup.name || null,
          },
        });
        attachBenchmark(snapshot);
      } catch (error) {
        start.disabled = false;
        show(error.message);
      }
    };
  }
  const back = document.getElementById("b-back");
  if (back) back.onclick = () => showResults(runId);
  const cancel = document.getElementById("b-cancel");
  if (cancel) {
    cancel.onclick = async () => {
      cancel.disabled = true;
      try {
        job = await api(`/api/jobs/${job.id}/cancel`, { method: "POST" });
        renderSetup();
      } catch (error) {
        show(error.message);
      }
    };
  }
  const see = document.getElementById("b-see");
  if (see) see.onclick = () => showResults(job.name);
}

async function poll() {
  try {
    job = await api(`/api/jobs/${job.id}`);
  } catch {
    return;
  }
  if (job.status !== "running") {
    clearInterval(poller);
    poller = null;
    setup.name = "";
    emit("busy");
  }
  if (mode === "setup" && root.classList.contains("active")) renderSetup();
}

export function attachBenchmark(snapshot) {
  job = snapshot;
  mode = "setup";
  if (poller) clearInterval(poller);
  poller = job.status === "running" ? setInterval(poll, 700) : null;
  emit("busy");
  renderSetup();
}

function rateTone(rate) {
  if (rate >= 97) return "ok";
  if (rate < 70) return "bad";
  return "";
}

function resultsShell() {
  const run = summaryData ? summaryData.run : null;
  const options = runs
    .map((item) => `<option value="${esc(item.id)}" ${item.id === runId ? "selected" : ""}>${esc(item.name)}${item.official ? " (oficial)" : ""}</option>`)
    .join("");
  if (!runs.length) {
    return `<div class="card empty-state"><h2>Nenhuma rodada salva</h2><p>Rode um benchmark pela interface ou com python -m sudoku.benchmark.</p><button class="btn dark" id="b-new">Nova rodada</button></div>`;
  }
  if (!summaryData) return '<div class="card"><p class="muted">Carregando…</p></div>';
  const base = `/api/results/${encodeURIComponent(runId)}`;
  const datasetOptions = ['<option value="">Conjunto: todos</option>']
    .concat(summaryData.datasets.map((d) => `<option value="${esc(d)}" ${filters.dataset === d ? "selected" : ""}>Conjunto: ${esc(d)}</option>`))
    .join("");
  const difficultyOptions = ['<option value="">Dificuldade: todas</option>']
    .concat(
      summaryData.difficulties.map(
        (d) => `<option value="${esc(d)}" ${filters.difficulty === d ? "selected" : ""}>Dificuldade: ${esc(LEVELS[d] || d)}</option>`,
      ),
    )
    .join("");
  const rows = summaryData.table
    .map((row) => {
      const tone = rateTone(row.success_rate);
      return `<tr class="clickable ${selectedAlgo === row.algorithm ? "selected" : ""}" data-algo="${esc(row.algorithm)}">
        <td class="name">${esc(row.algorithm)}</td>
        <td><div class="bar-cell"><div class="bar ${tone}" style="max-width: 130px"><span style="width: ${row.success_rate}%"></span></div><span class="t">${pct(row.success_rate)}</span></div></td>
        <td class="num" style="color: ${row.timeouts ? "var(--red)" : "inherit"}">${int(row.timeouts)}</td>
        <td class="num">${ms(row.elapsed_median)}</td>
        <td class="num">${row.algorithm === "ortools" ? "—" : int(row.nodes_median)}</td>
        <td class="num">${row.algorithm === "ortools" ? "—" : int(row.backtracks_median)}</td>
      </tr>`;
    })
    .join("");
  const figures = summaryData.figures
    .map(
      (name) => `<a class="thumb" href="${base}/figures/${encodeURIComponent(name)}" target="_blank" rel="noopener">
        <img src="${base}/figures/${encodeURIComponent(name)}" alt="${esc(FIGURES[name] || name)}">
        <div class="t">${esc(FIGURES[name] || name)}</div><div class="f">${esc(name)}</div></a>`,
    )
    .join("");
  return `
    <div class="run-head">
      <div>
        <div class="label" style="margin: 0 0 4px">Rodada</div>
        <div class="title">${esc(run.name)}${run.official ? " (oficial)" : ""}</div>
      </div>
      <select class="input" id="b-run" aria-label="Trocar rodada">${options}</select>
      <span class="spacer"></span>
      <span class="chip">${int(summaryData.puzzles)} puzzles · ${summaryData.algorithms} algoritmos · ${int(summaryData.executions)} execuções</span>
      ${summaryData.timeout ? `<span class="chip">timeout ${summaryData.timeout} s</span>` : ""}
      <a class="btn small" href="${base}/files/csv">⬇ CSV</a>
      ${run.has_json ? `<a class="btn small" href="${base}/files/json">⬇ JSON</a>` : ""}
      <button class="btn small dark" id="b-new">Nova rodada</button>
    </div>
    <div class="grid-results">
      <div class="stack">
        <div class="card">
          <h2>Resumo por algoritmo</h2>
          <p class="sub">Mediana entre as execuções resolvidas. Clique numa linha para filtrar os dados brutos pelo algoritmo.</p>
          <div class="filters">
            <select class="input" id="b-filter-dataset">${datasetOptions}</select>
            <select class="input" id="b-filter-difficulty">${difficultyOptions}</select>
          </div>
          <table class="data" style="margin-top: 12px">
            <thead><tr><th>Algoritmo</th><th>Taxa de sucesso</th><th class="num">Timeout</th><th class="num">Med. tempo (ms)</th><th class="num">Med. nós</th><th class="num">Med. retroc.</th></tr></thead>
            <tbody id="b-summary">${rows || '<tr><td colspan="6" class="dim">Nenhuma execução neste filtro.</td></tr>'}</tbody>
          </table>
        </div>
        <div class="card">
          <h2>Dados brutos</h2>
          <p class="sub">CSV da rodada, com busca por qualquer coluna (separe termos com espaço).</p>
          <div class="search-row">
            <input class="input" id="b-search" placeholder="⌕ top95-001" value="${esc(search.q)}">
            <span class="chip" id="b-count"></span>
            <span class="spacer"></span>
            <a class="btn ghost small" href="${base}/files/csv" target="_blank" rel="noopener">Abrir CSV completo →</a>
          </div>
          <div class="raw-table" id="b-raw"></div>
          <div class="actions" style="margin: 12px 0 0"><button class="btn small hidden" id="b-more">Carregar mais</button></div>
        </div>
      </div>
      <div class="card">
        <h2>Gráficos gerados</h2>
        <p class="sub">PNGs da pasta de resultados. Clique para abrir em tamanho real.</p>
        <div class="thumbs">${figures || '<p class="small muted">Nenhum gráfico para esta rodada. Os gráficos são gerados ao fim da rodada quando o extra experiments (matplotlib) está instalado.</p>'}</div>
      </div>
    </div>`;
}

const RAW_COLUMNS = ["dataset", "puzzle_id", "difficulty", "algorithm", "status", "elapsed", "nodes", "backtracks", "iterations"];

function renderRaw() {
  const table = document.getElementById("b-raw");
  if (!table) return;
  const scope = selectedAlgo ? ` · ${selectedAlgo}` : "";
  document.getElementById("b-count").textContent = `${int(Math.min(search.rows.length, search.total))} de ${int(search.total)} linhas${scope}`;
  table.innerHTML = `<table><thead><tr>${RAW_COLUMNS.map((c) => `<th>${c}</th>`).join("")}</tr></thead><tbody>${search.rows
    .map(
      (row) =>
        `<tr>${RAW_COLUMNS.map((c) => {
          const value = row[c] === "" ? "—" : row[c];
          return `<td class="${c === "status" ? esc(row.status) : ""}">${esc(c === "elapsed" && row[c] !== "" ? Number(row[c]).toFixed(5) : value)}</td>`;
        }).join("")}</tr>`,
    )
    .join("")}</tbody></table>`;
  document.getElementById("b-more").classList.toggle("hidden", search.rows.length >= search.total);
}

async function loadRows(append = false) {
  if (!runId) return;
  const offset = append ? search.rows.length : 0;
  const params = new URLSearchParams({ q: search.q, offset: String(offset), limit: "100" });
  if (selectedAlgo) params.set("algorithm", selectedAlgo);
  try {
    const data = await api(`/api/results/${encodeURIComponent(runId)}/rows?${params}`);
    search.total = data.total;
    search.rows = append ? search.rows.concat(data.rows) : data.rows;
  } catch (error) {
    search.rows = [];
    search.total = 0;
  }
  renderRaw();
}

async function loadSummary() {
  const params = new URLSearchParams();
  if (filters.dataset) params.set("dataset", filters.dataset);
  if (filters.difficulty) params.set("difficulty", filters.difficulty);
  summaryData = await api(`/api/results/${encodeURIComponent(runId)}?${params}`);
}

function bindResults() {
  const select = document.getElementById("b-run");
  if (select) select.onchange = () => showResults(select.value);
  const newRun = document.getElementById("b-new");
  if (newRun) {
    newRun.onclick = () => {
      mode = "setup";
      if (!running()) job = null;
      setup.name = defaultName();
      renderSetup();
    };
  }
  const datasetFilter = document.getElementById("b-filter-dataset");
  const difficultyFilter = document.getElementById("b-filter-difficulty");
  const refilter = async () => {
    filters = { dataset: datasetFilter.value, difficulty: difficultyFilter.value };
    await loadSummary();
    renderResultsView();
  };
  if (datasetFilter) datasetFilter.onchange = refilter;
  if (difficultyFilter) difficultyFilter.onchange = refilter;
  const summary = document.getElementById("b-summary");
  if (summary) {
    summary.onclick = (event) => {
      const row = event.target.closest("[data-algo]");
      if (!row) return;
      selectedAlgo = selectedAlgo === row.dataset.algo ? null : row.dataset.algo;
      renderResultsView();
      loadRows();
    };
  }
  const input = document.getElementById("b-search");
  if (input) {
    input.oninput = () => {
      search.q = input.value;
      clearTimeout(searchTimer);
      searchTimer = setTimeout(() => loadRows(), 250);
    };
  }
  const more = document.getElementById("b-more");
  if (more) more.onclick = () => loadRows(true);
}

function renderResultsView() {
  root.innerHTML = resultsShell();
  bindResults();
  renderRaw();
}

export async function showResults(id = null) {
  mode = "results";
  try {
    runs = (await api("/api/results")).runs;
  } catch (error) {
    root.innerHTML = `<div class="card"><div class="message error">${esc(error.message)}</div></div>`;
    return;
  }
  runId = id && runs.some((run) => run.id === id) ? id : runId && runs.some((run) => run.id === runId) ? runId : runs[0]?.id ?? null;
  summaryData = null;
  filters = { dataset: "", difficulty: "" };
  search = { q: "", offset: 0, rows: [], total: 0 };
  selectedAlgo = null;
  renderResultsView();
  if (!runId) return;
  try {
    await loadSummary();
  } catch (error) {
    root.innerHTML = `<div class="card"><div class="message error">${esc(error.message)}</div></div>`;
    return;
  }
  renderResultsView();
  loadRows();
}

export function renderBenchmark() {
  if (mode === "setup" || running()) {
    mode = "setup";
    renderSetup();
  } else if (!summaryData) {
    showResults();
  }
}

export function benchmarkRunning() {
  return running();
}

on("catalog", () => {
  initSetup();
});
