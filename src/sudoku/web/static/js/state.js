export const EXAMPLE = {
  grid: "4.....8.5.3..........7......2.....6.....8.4......1.......6.3.7.5..2.....1.4......",
  source: { dataset: "top95", id: "top95-001", difficulty: "hard" },
};

export const state = {
  catalog: null,
  grid: EXAMPLE.grid,
  source: EXAMPLE.source,
  algorithm: { family: "csp", inference: "forward-checking", mrv: true, lcv: false },
  limits: { timeout: 10, maxEvents: 500, seed: 0, maxIterations: 50000, record: true },
  result: null,
  resultAt: null,
  trace: null,
  traceError: null,
};

const listeners = {};

export function on(topic, handler) {
  (listeners[topic] ||= []).push(handler);
}

export function emit(topic, payload) {
  for (const handler of listeners[topic] || []) handler(payload);
}

export function configName(algorithm) {
  if (algorithm.family === "min-conflicts") return "min-conflicts";
  if (algorithm.family === "ortools") return "ortools";
  if (algorithm.inference === "none") return "backtracking";
  const parts = [algorithm.inference];
  if (algorithm.mrv) parts.push("mrv");
  if (algorithm.lcv) parts.push("lcv");
  return parts.join("-");
}

export function parseConfig(name) {
  if (name === "min-conflicts" || name === "ortools") {
    return { family: name, inference: "forward-checking", mrv: true, lcv: false };
  }
  if (name === "backtracking") return { family: "csp", inference: "none", mrv: false, lcv: false };
  const inference = name.startsWith("ac3") ? "ac3" : "forward-checking";
  return { family: "csp", inference, mrv: name.includes("-mrv"), lcv: name.includes("-lcv") };
}

export function isCsp(name) {
  return name !== "min-conflicts" && name !== "ortools";
}

export function normalizeGrid(text) {
  return text.replace(/\s+/g, "");
}

export function gridInfo(text) {
  const grid = normalizeGrid(text);
  const valid = /^[0-9.]*$/.test(grid);
  const clues = [...grid].filter((ch) => ch !== "0" && ch !== ".").length;
  return { grid, length: grid.length, clues, valid, complete: valid && grid.length === 81 };
}

export function sourceLabel(source) {
  if (!source) return "grade colada";
  const number = source.id.split("-").pop();
  return `${source.dataset} · #${number}`;
}

export function go(view) {
  if (location.hash !== `#${view}`) location.hash = view;
}
