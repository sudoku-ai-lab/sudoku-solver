function borderClass(index) {
  const row = Math.floor(index / 9);
  const col = index % 9;
  const classes = [];
  if (col === 2 || col === 5) classes.push("br");
  if (row === 2 || row === 5) classes.push("bb");
  if (col === 8) classes.push("lc");
  if (row === 8) classes.push("lr");
  return classes;
}

function candidatesHtml(cell) {
  const spans = [];
  for (let value = 1; value <= 9; value += 1) {
    if (cell.cut && cell.cut.has(value)) {
      spans.push(`<span class="cut">${value}</span>`);
    } else if (cell.candidates.has(value)) {
      spans.push(`<span>${value}</span>`);
    } else {
      spans.push("<span>·</span>");
    }
  }
  return `<div class="cands">${spans.join("")}</div>`;
}

export function drawBoard(element, cells, { mini = false, onClick = null } = {}) {
  const html = cells.map((cell, index) => {
    const classes = ["c", ...borderClass(index)];
    if (cell.kind) classes.push(cell.kind);
    if (cell.current) classes.push("current");
    else if (cell.emptied) classes.push("emptied");
    else if (cell.pruned) classes.push("pruned");
    const content = cell.value ? cell.value : cell.candidates ? candidatesHtml(cell) : "";
    return `<div class="${classes.join(" ")}" data-cell="${index}">${content}</div>`;
  });
  element.className = mini ? "board mini" : "board";
  element.innerHTML = html.join("");
  if (onClick) {
    element.onclick = (event) => {
      const target = event.target.closest("[data-cell]");
      if (target) onClick(Number(target.dataset.cell));
    };
  }
}

export function gridCells(grid, solution = null) {
  const cells = [];
  for (let index = 0; index < 81; index += 1) {
    const ch = grid[index] ?? "0";
    const given = ch !== "0" && ch !== ".";
    if (given) {
      cells.push({ value: Number(ch), kind: "given" });
    } else if (solution) {
      cells.push({ value: Number(solution[index]), kind: "solved" });
    } else {
      cells.push({ value: 0, kind: "" });
    }
  }
  return cells;
}
