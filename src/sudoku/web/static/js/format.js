const decimal = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const integer = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 0 });
const percent = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });

export function ms(seconds) {
  if (seconds === null || seconds === undefined || seconds === "") return "—";
  return decimal.format(Number(seconds) * 1000);
}

export function int(value) {
  if (value === null || value === undefined || value === "") return "—";
  return integer.format(Number(value));
}

export function pct(value) {
  return `${percent.format(value)}%`;
}

export function seconds(value) {
  if (value === null || value === undefined) return "—";
  if (value < 60) return `${decimal.format(value).replace(/,00$/, "")} s`;
  const minutes = Math.floor(value / 60);
  const rest = Math.round(value % 60);
  return `${minutes} min ${rest} s`;
}

export function cellName(index) {
  return `L${Math.floor(index / 9) + 1}C${(index % 9) + 1}`;
}

export function cellLong(index) {
  return `Linha ${Math.floor(index / 9) + 1}, coluna ${(index % 9) + 1}`;
}

export function esc(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

export function ago(date) {
  if (!date) return "";
  const diff = Math.max(0, Math.round((Date.now() - date.getTime()) / 1000));
  if (diff < 60) return `há ${diff} s`;
  return `há ${Math.floor(diff / 60)} min`;
}

export function clock(date) {
  return date.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export const STATUS_LABEL = {
  solved: "resolvido",
  unsolved: "sem solução",
  timeout: "timeout",
  error: "erro",
  pending: "aguardando",
  running: "rodando",
  done: "concluída",
  cancelled: "cancelada",
  failed: "falhou",
};

export const STATUS_CLASS = {
  solved: "ok",
  unsolved: "warn",
  timeout: "bad",
  error: "bad",
  pending: "",
};

export function statusChip(status) {
  const icon = status === "solved" ? "✓ " : "";
  return `<span class="chip ${STATUS_CLASS[status] ?? ""}">${icon}${STATUS_LABEL[status] ?? esc(status)}</span>`;
}
