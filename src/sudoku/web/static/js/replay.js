import { api } from "./api.js";
import { drawBoard } from "./board.js";
import { cellLong, cellName, esc, int, ms } from "./format.js";
import { go, on, sourceLabel, state } from "./state.js";

const root = document.getElementById("view-passo");
const SPEEDS = { 1: 1000, 4: 250, 20: 50 };
const PEERS = buildPeers();

let step = 0;
let playing = null;
let speed = 4;
let filter = "all";
let analysis = null;

function buildPeers() {
  const peers = [];
  for (let cell = 0; cell < 81; cell += 1) {
    const row = Math.floor(cell / 9);
    const col = cell % 9;
    const box = [Math.floor(row / 3) * 3, Math.floor(col / 3) * 3];
    const set = new Set();
    for (let i = 0; i < 9; i += 1) {
      set.add(row * 9 + i);
      set.add(i * 9 + col);
      set.add((box[0] + Math.floor(i / 3)) * 9 + box[1] + (i % 3));
    }
    set.delete(cell);
    peers.push([...set]);
  }
  return peers;
}

function givensOf(grid) {
  return [...grid].map((ch) => (ch === "0" || ch === "." ? 0 : Number(ch)));
}

function gridCandidates(values, cell) {
  if (values[cell]) return new Set([values[cell]]);
  const used = new Set(PEERS[cell].map((peer) => values[peer]));
  const result = new Set();
  for (let value = 1; value <= 9; value += 1) if (!used.has(value)) result.add(value);
  return result;
}

function analyze(trace) {
  const givens = givensOf(trace.grid);
  const gridMode = trace.mode === "grid";
  const domains = trace.initial.map((domain) => new Set(domain));
  const values = [...givens];
  const stack = [];
  const info = [];
  let assigns = 0;
  let backtracks = 0;
  for (const event of trace.events) {
    const item = { assigns, backtracks, cuts: 0, restored: 0, domainBefore: 0, minOthers: null, ties: 0 };
    const before = gridMode ? gridCandidates(values, event.cell) : domains[event.cell];
    item.domainBefore = before.size;
    item.domainValues = [...before].sort((a, b) => a - b);
    if (event.type === "assign") {
      let minimum = Infinity;
      let ties = 0;
      for (let cell = 0; cell < 81; cell += 1) {
        if (cell === event.cell || values[cell]) continue;
        const size = gridMode ? gridCandidates(values, cell).size : domains[cell].size;
        if (size < minimum) {
          minimum = size;
          ties = 0;
        }
        if (size === item.domainBefore) ties += 1;
      }
      item.minOthers = minimum === Infinity ? null : minimum;
      item.ties = ties;
      const removed = event.removed || [];
      item.cuts = removed.filter(([cell]) => cell !== event.cell).length;
      item.cutCells = new Set(removed.filter(([cell]) => cell !== event.cell).map(([cell]) => cell)).size;
      for (const [cell, value] of removed) domains[cell].delete(value);
      stack.push(removed);
      values[event.cell] = event.value;
      assigns += 1;
    } else if (event.type === "backtrack") {
      const removed = stack.pop() || [];
      item.restored = removed.filter(([cell]) => cell !== event.cell).length;
      for (const [cell, value] of removed) domains[cell].add(value);
      values[event.cell] = 0;
      backtracks += 1;
    }
    item.assignsAfter = assigns;
    item.backtracksAfter = backtracks;
    info.push(item);
  }
  return { info, givens };
}

function boardAt(trace, position) {
  const givens = analysis.givens;
  const gridMode = trace.mode === "grid";
  const domains = trace.initial.map((domain) => new Set(domain));
  const values = [...givens];
  const assigned = new Set();
  const stack = [];
  for (let i = 0; i < position; i += 1) {
    const event = trace.events[i];
    if (event.type === "assign") {
      const removed = event.removed || [];
      for (const [cell, value] of removed) domains[cell].delete(value);
      stack.push(removed);
      values[event.cell] = event.value;
      assigned.add(event.cell);
    } else if (event.type === "backtrack") {
      for (const [cell, value] of stack.pop() || []) domains[cell].add(value);
      values[event.cell] = 0;
      assigned.delete(event.cell);
    }
  }
  const event = position > 0 ? trace.events[position - 1] : null;
  const cut = new Map();
  if (event && event.type === "assign") {
    for (const [cell, value] of event.removed || []) {
      if (cell === event.cell) continue;
      if (!cut.has(cell)) cut.set(cell, new Set());
      cut.get(cell).add(value);
    }
  }
  return values.map((value, cell) => {
    const base = { current: event && event.cell === cell && event.type !== "fail" };
    if (event && event.type === "fail") {
      base.current = event.cell === cell && event.emptied !== cell;
      base.emptied = event.emptied === cell;
    }
    if (givens[cell]) return { ...base, value, kind: "given" };
    if (assigned.has(cell)) return { ...base, value, kind: "assigned" };
    const candidates = gridMode ? gridCandidates(values, cell) : domains[cell];
    return { ...base, value: 0, candidates, cut: cut.get(cell), pruned: cut.has(cell) };
  });
}

function inferenceName(trace) {
  return trace.config.inference === "ac3" ? "AC-3" : "Forward checking";
}

function setText(values) {
  return `{${values.join(", ")}}`;
}

function explain(trace, position) {
  if (position === 0) {
    const gridMode = trace.mode === "grid";
    return {
      tag: "INÍCIO",
      tagClass: "assign",
      title: "Estado inicial",
      reasons: gridMode
        ? [
            "Sem inferência: as casas vazias mostram os valores que não repetem nenhum vizinho.",
            "A busca vai preencher as casas na ordem de leitura, tentando de 1 a 9.",
          ]
        : [
            `${inferenceName(trace)} já cortou dos domínios os valores das pistas.`,
            "Os números pequenos em cada casa vazia são os valores que ainda restam.",
          ],
    };
  }
  const event = trace.events[position - 1];
  const item = analysis.info[position - 1];
  const config = trace.config;
  const gridMode = trace.mode === "grid";
  const where = cellName(event.cell);
  if (event.type === "assign") {
    const options = event.options || item.domainValues;
    const order = options.indexOf(event.value);
    const reasons = [];
    if (order > 0) {
      reasons.push(`Depois do retrocesso, a busca tenta o próximo valor de ${where}.`);
    } else if (config.mrv) {
      const tie =
        item.ties > 0 ? ` Outras ${item.ties} casas empatavam; vence a de menor índice.` : " Nenhuma outra casa vazia tinha menos.";
      reasons.push(
        `MRV escolheu esta casa porque ela tinha só ${item.domainBefore} ${item.domainBefore === 1 ? "valor possível" : "valores possíveis"}: ${setText(item.domainValues)}.${tie}`,
      );
    } else {
      reasons.push("Sem MRV, a busca pega a primeira casa vazia na ordem de leitura.");
    }
    if (config.lcv) {
      reasons.push(
        `LCV ordenou os valores pelo impacto nos vizinhos: ${options.join(", ")}. O ${event.value} é o ${order + 1}º da fila.`,
      );
    } else if (gridMode) {
      reasons.push(`Valores de 1 a 9: o ${event.value} é o primeiro que não repete nenhum vizinho.`);
    } else {
      reasons.push(
        `Sem LCV, os valores são tentados em ordem crescente: ${options.join(", ")}. O ${event.value} é o ${order + 1}º.`,
      );
    }
    const next = trace.events[position];
    const failed = next && next.type === "fail" && next.cell === event.cell;
    if (gridMode) {
      reasons.push("Sem inferência, nenhum domínio é cortado: um erro só aparece quando uma casa fica sem valor possível.");
    } else if (config.inference === "ac3") {
      reasons.push(
        `AC-3 propagou a atribuição e cortou ${item.cuts} ${item.cuts === 1 ? "valor" : "valores"} em ${item.cutCells} ${item.cutCells === 1 ? "casa" : "casas"} (laranja claro).${
          failed ? ` O domínio de ${cellName(next.emptied)} ficou vazio.` : " Nenhum domínio ficou vazio, então a busca segue."
        }`,
      );
    } else {
      reasons.push(
        `Forward checking removeu o ${event.value} do domínio de ${item.cutCells} ${item.cutCells === 1 ? "vizinho" : "vizinhos"} (casas em laranja claro).${
          failed ? ` O domínio de ${cellName(next.emptied)} ficou vazio.` : " Nenhum domínio ficou vazio, então a busca segue."
        }`,
      );
    }
    return { tag: "ATRIBUI", tagClass: "assign", title: `${cellLong(event.cell)} ← ${event.value}`, reasons };
  }
  if (event.type === "fail") {
    const reasons = gridMode
      ? [
          `Nenhum valor de 1 a 9 cabe em ${where} sem repetir um vizinho.`,
          "A busca volta e troca o valor da casa anterior.",
        ]
      : [
          `Depois de colocar ${event.value} em ${where}, o domínio de ${cellName(event.emptied)} ficou vazio (em vermelho).`,
          "Nenhum valor serviria para essa casa, então a atribuição é desfeita no próximo passo.",
        ];
    return {
      tag: "FALHA",
      tagClass: "fail",
      title: gridMode ? `${cellLong(event.cell)} sem valor possível` : `${cellLong(event.cell)} ← ${event.value} falhou`,
      reasons,
    };
  }
  const reasons = [
    `O valor ${event.value} em ${where} levou a um beco sem saída.`,
    gridMode
      ? "A busca apaga o valor da casa."
      : `A busca desfaz a atribuição e devolve ${item.restored} ${item.restored === 1 ? "valor cortado" : "valores cortados"} aos vizinhos.`,
    "Em seguida tenta o próximo valor desta casa ou, se acabaram, volta mais um nível.",
  ];
  return { tag: "RETROCEDE", tagClass: "backtrack", title: `${cellLong(event.cell)} ≠ ${event.value}`, reasons };
}

function eventDetail(trace, index) {
  const event = trace.events[index];
  const item = analysis.info[index];
  if (event.type === "assign") {
    return trace.mode === "grid" ? `candidatos ${item.domainBefore}` : `domínio ${item.domainBefore} · cortou ${item.cuts}`;
  }
  if (event.type === "fail") {
    return trace.mode === "grid" ? "nenhum valor cabe" : `esvaziou o domínio de ${cellName(event.emptied)}`;
  }
  return "desfaz e tenta o próximo valor";
}

const TAGS = { assign: "ATRIBUI", fail: "FALHA", backtrack: "RETROCEDE" };

function eventWhat(event) {
  if (event.type === "backtrack") return `${cellName(event.cell)} ≠ ${event.value}`;
  if (event.type === "fail" && !event.value) return `${cellName(event.cell)} ∅`;
  return `${cellName(event.cell)} ← ${event.value}`;
}

function renderEmpty() {
  stop();
  root.innerHTML = `
    <div class="card empty-state">
      <h2>Nenhuma execução gravada</h2>
      <p>Na aba Resolver, escolha uma configuração de busca CSP, deixe “Gravar passos para o replay” ligado e clique em Executar.</p>
      <p class="small">Min-Conflicts e OR-Tools não têm passo a passo.</p>
      <button class="btn dark" id="p-go">Ir para Resolver</button>
    </div>`;
  document.getElementById("p-go").onclick = () => go("resolver");
}

function renderShell(trace) {
  const measured = trace.measured;
  const statusChipHtml = measured
    ? measured.status === "solved"
      ? `<span class="chip ok">✓ resolvido em ${ms(measured.metrics.elapsed)} ms</span>`
      : `<span class="chip bad">${esc(measured.status)}</span>`
    : "";
  const total = trace.events.length;
  const notes = [];
  if (trace.truncated) {
    notes.push(
      `Esta execução gerou ${int(trace.total_events)} eventos. A gravação parou no limite configurado (${int(total)}) e a execução continuou até o fim só com as métricas, sem atrasar o solver.`,
    );
  }
  if (trace.status === "timeout") {
    notes.push(`A execução gravada passou do timeout de ${trace.timeout} s: o replay mostra só o começo da busca.`);
  }
  notes.push("Nós e retrocessos do replay são os mesmos da execução medida; o tempo do replay inclui a gravação e não vale como medida.");
  root.innerHTML = `
    <div class="actions" style="margin: 0 0 24px">
      <div class="chips">
        <span class="chip">${esc(sourceLabel(trace.source))}</span>
        <span class="chip warn">${esc(trace.algorithm)}</span>
        ${statusChipHtml}
      </div>
      <span class="spacer"></span>
      <button class="btn ghost" id="p-back">← Voltar ao resultado</button>
    </div>
    <div class="grid-2">
      <div class="card">
        <h2 id="p-board-title">Tabuleiro</h2>
        <div class="board-wrap"><div id="p-board"></div></div>
        <div class="legend">
          <span><i style="background: var(--ink)"></i>pista</span>
          <span><i style="background: var(--orange)"></i>atribuída pela busca</span>
          <span><i style="background: #eda06e"></i>casa do passo atual</span>
          ${trace.mode === "grid" ? "" : '<span><i style="background: var(--soft)"></i>domínio cortado neste passo</span>'}
          <span><i style="background: var(--red-soft); border: 1px solid var(--red)"></i>domínio vazio</span>
        </div>
        <div class="player">
          <div class="player-row">
            <button class="btn small" id="p-prev">◀ 1</button>
            <button class="btn small dark" id="p-play">▶ Tocar</button>
            <button class="btn small" id="p-next">1 ▶</button>
            <span class="spacer"></span>
            <div class="segmented" id="p-speed">
              <button data-speed="1">1×</button><button data-speed="4">4×</button><button data-speed="20">20×</button>
            </div>
          </div>
          <div class="timeline">
            <div class="marks" id="p-marks"></div>
            <input type="range" min="0" max="${total}" value="0" id="p-range" aria-label="Passo">
          </div>
          <div class="player-foot">
            <span id="p-position"></span>
            <span><span class="dot" style="background: var(--red)"></span>falha<span class="dot" style="background: var(--orange)"></span>retrocesso</span>
          </div>
        </div>
      </div>
      <div>
        <div class="card">
          <h2>O que aconteceu neste passo</h2>
          <div id="p-explain"></div>
        </div>
        <div class="card">
          <h2>Registro de eventos</h2>
          <p class="sub">Cada linha é um evento da busca. Clicar numa linha leva o tabuleiro àquele passo.</p>
          <div class="segmented" id="p-filter" style="margin-top: 14px">
            <button data-filter="all">Todos</button><button data-filter="problems">Só falhas e retrocessos</button>
          </div>
          <div class="event-list" id="p-events"></div>
        </div>
        ${notes.map((note) => `<div class="message info">${note}</div>`).join("")}
      </div>
    </div>`;
  const marks = [];
  trace.events.forEach((event, index) => {
    if (event.type === "assign") return;
    const left = total ? ((index + 1) / total) * 100 : 0;
    marks.push(`<i class="${event.type}" style="left: ${left}%"></i>`);
  });
  document.getElementById("p-marks").innerHTML = marks.join("");
  document.getElementById("p-back").onclick = () => go("resolver");
  document.getElementById("p-prev").onclick = () => setStep(step - 1);
  document.getElementById("p-next").onclick = () => setStep(step + 1);
  document.getElementById("p-play").onclick = togglePlay;
  document.getElementById("p-range").oninput = (event) => setStep(Number(event.target.value));
  document.getElementById("p-speed").onclick = (event) => {
    const button = event.target.closest("[data-speed]");
    if (!button) return;
    speed = Number(button.dataset.speed);
    if (playing) {
      stop();
      togglePlay();
    }
    renderControls();
  };
  document.getElementById("p-filter").onclick = (event) => {
    const button = event.target.closest("[data-filter]");
    if (!button) return;
    filter = button.dataset.filter;
    renderEvents(trace);
    renderControls();
  };
  document.getElementById("p-events").onclick = (event) => {
    const row = event.target.closest("[data-step]");
    if (row) setStep(Number(row.dataset.step));
  };
  renderEvents(trace);
}

function renderEvents(trace) {
  const rows = [];
  trace.events.forEach((event, index) => {
    if (filter === "problems" && event.type === "assign") return;
    rows.push(`
      <div class="event ${event.type}" data-step="${index + 1}">
        <span class="n">#${String(index + 1).padStart(3, "0")}</span>
        <span class="event-tag ${event.type}">${TAGS[event.type]}</span>
        <span class="what">${eventWhat(event)}</span>
        <span class="detail">${eventDetail(trace, index)}</span>
      </div>`);
  });
  document.getElementById("p-events").innerHTML = rows.join("") || '<p class="muted small">Nenhum evento neste filtro.</p>';
}

function renderControls() {
  document.querySelectorAll("#p-speed [data-speed]").forEach((button) => {
    button.classList.toggle("active", Number(button.dataset.speed) === speed);
  });
  document.querySelectorAll("#p-filter [data-filter]").forEach((button) => {
    button.classList.toggle("active", button.dataset.filter === filter);
  });
  const play = document.getElementById("p-play");
  if (play) play.textContent = playing ? "❚❚ Pausar" : "▶ Tocar";
}

function renderStep() {
  const trace = state.trace;
  const total = trace.events.length;
  drawBoard(document.getElementById("p-board"), boardAt(trace, step));
  document.getElementById("p-board-title").textContent = step === 0 ? "Tabuleiro no início" : `Tabuleiro no passo ${step}`;
  document.getElementById("p-range").value = step;
  document.getElementById("p-position").textContent = `Passo ${int(step)} de ${int(total)} gravados · ${int(trace.total_events)} eventos na execução`;
  const text = explain(trace, step);
  const item = step > 0 ? analysis.info[step - 1] : null;
  const event = step > 0 ? trace.events[step - 1] : null;
  const depth = event ? event.depth ?? item.assignsAfter - item.backtracksAfter : 0;
  const cuts = !event ? 0 : event.type === "assign" ? item.cuts : event.type === "backtrack" ? item.restored : 0;
  document.getElementById("p-explain").innerHTML = `
    <div class="step-title"><span class="event-tag ${text.tagClass}">${text.tag}</span><span class="t">${esc(text.title)}</span></div>
    <ol class="reasons">${text.reasons.map((reason) => `<li>${esc(reason)}</li>`).join("")}</ol>
    <div class="metrics compact">
      <div class="metric"><div class="k">Profundidade</div><div class="v">${int(depth)}</div></div>
      <div class="metric"><div class="k">Atribuições</div><div class="v">${int(item ? item.assignsAfter : 0)}</div></div>
      <div class="metric"><div class="k">Retrocessos</div><div class="v">${int(item ? item.backtracksAfter : 0)}</div></div>
      <div class="metric"><div class="k">${event && event.type === "backtrack" ? "Devolvidos no passo" : "Cortes no passo"}</div><div class="v">${int(cuts)}</div></div>
    </div>`;
  document.querySelectorAll("#p-events .event").forEach((row) => {
    row.classList.toggle("current", Number(row.dataset.step) === step);
  });
  const current = document.querySelector(`#p-events [data-step="${step}"]`);
  const list = document.getElementById("p-events");
  if (current && list) {
    const top = current.offsetTop - list.offsetTop;
    if (top < list.scrollTop) list.scrollTop = top;
    else if (top + current.offsetHeight > list.scrollTop + list.clientHeight) {
      list.scrollTop = top + current.offsetHeight - list.clientHeight;
    }
  }
  renderControls();
}

function setStep(value) {
  const trace = state.trace;
  if (!trace) return;
  step = Math.max(0, Math.min(trace.events.length, value));
  if (step === trace.events.length) stop();
  renderStep();
}

function stop() {
  if (playing) clearInterval(playing);
  playing = null;
  renderControls();
}

function togglePlay() {
  const trace = state.trace;
  if (!trace) return;
  if (playing) {
    stop();
    return;
  }
  if (step >= trace.events.length) step = 0;
  playing = setInterval(() => setStep(step + 1), SPEEDS[speed]);
  renderControls();
}

export function renderReplay() {
  const trace = state.trace;
  if (!trace || !trace.events) {
    analysis = null;
    renderEmpty();
    return;
  }
  if (root.dataset.trace !== trace.key) {
    stop();
    analysis = analyze(trace);
    step = 0;
    renderShell(trace);
    root.dataset.trace = trace.key;
  }
  renderStep();
}

export async function openReplay(grid, algorithm, measured, source) {
  const trace = await api("/api/replay", {
    method: "POST",
    body: { grid, algorithm, timeout: state.limits.timeout, max_events: state.limits.maxEvents || 500 },
  });
  trace.measured = measured;
  trace.source = source;
  state.trace = trace;
  markTrace();
  go("passo");
}

let counter = 0;
function markTrace() {
  counter += 1;
  state.trace.key = `t${counter}`;
}

on("result", () => {
  if (state.trace) markTrace();
});

document.addEventListener("keydown", (event) => {
  if (!root.classList.contains("active") || !state.trace) return;
  if (event.target.closest("input, textarea, select")) return;
  if (event.key === "ArrowRight") setStep(step + 1);
  else if (event.key === "ArrowLeft") setStep(step - 1);
  else if (event.key === " ") {
    event.preventDefault();
    togglePlay();
  } else return;
});

export function leaveReplay() {
  stop();
}
