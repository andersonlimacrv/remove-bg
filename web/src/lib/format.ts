import type { JobStatus, ItemStatus, Tool } from "@/types";

export const TOOL_LABELS: Record<Tool, string> = {
  remove_bg: "Remover fundo",
  compress: "Comprimir",
  avatar: "Formatar avatar",
  vectorize: "Vetorizar SVG",
};

export const TOOL_DESCRIPTIONS: Record<Tool, string> = {
  remove_bg: "Remove o fundo com IA (rembg) ou por cor sólida.",
  compress: "Comprime e converte para WebP, JPG ou PNG.",
  avatar: "Redimensiona para até 1024px e reduz até caber no limite.",
  vectorize: "Converte raster em SVG (outline vtracer ou centerline).",
};

export const TOOL_STEPS_FALLBACK: Record<Tool, string[]> = {
  remove_bg: ["Recebido", "Arquivando original", "Analisando fundo", "Removendo fundo", "Salvando"],
  compress: ["Recebido", "Arquivando original", "Analisando", "Comprimindo", "Salvando"],
  avatar: ["Recebido", "Arquivando original", "Redimensionando", "Convertendo", "Salvando"],
  vectorize: ["Recebido", "Arquivando original", "Preparando", "Vetorizando", "Salvando"],
};

export function isTerminalStatus(status: string): boolean {
  return ["completed", "partial", "failed", "cancelled"].includes(status);
}

export function toolLabel(tool: string): string {
  return TOOL_LABELS[tool as Tool] ?? tool;
}

export function statusLabel(status: JobStatus | ItemStatus | string): string {
  const map: Record<string, string> = {
    queued: "Na fila",
    running: "Em andamento",
    paused: "Pausado",
    cancelling: "Cancelando",
    completed: "Concluído",
    partial: "Parcial",
    failed: "Falhou",
    cancelled: "Cancelado",
    pending: "Aguardando",
    succeeded: "Entregue",
  };
  return map[status] ?? status;
}

export function statusVariant(
  status: string
): "default" | "secondary" | "destructive" | "outline" | "success" | "warning" | "muted" {
  switch (status) {
    case "completed":
    case "succeeded":
      return "success";
    case "partial":
    case "paused":
      return "warning";
    case "failed":
      return "destructive";
    case "running":
    case "cancelling":
      return "default";
    case "cancelled":
      return "muted";
    default:
      return "outline";
  }
}

export function formatKB(kb: number | null | undefined): string {
  if (kb == null || Number.isNaN(kb)) return "—";
  if (kb >= 1024) return `${(kb / 1024).toFixed(2)} MB`;
  if (kb >= 100) return `${kb.toFixed(0)} KB`;
  return `${kb.toFixed(1)} KB`;
}

export function formatSeconds(seconds: number | null | undefined): string {
  if (seconds == null || Number.isNaN(seconds)) return "—";
  const s = Math.max(0, Math.round(seconds));
  if (s < 60) return `${s}s`;
  const m = Math.floor(s / 60);
  const rest = s % 60;
  if (m < 60) return `${m}m ${String(rest).padStart(2, "0")}s`;
  const h = Math.floor(m / 60);
  return `${h}h ${String(m % 60).padStart(2, "0")}m`;
}

export function formatMs(ms: number | null | undefined): string {
  if (ms == null || Number.isNaN(ms)) return "—";
  if (ms < 1000) return `${Math.round(ms)} ms`;
  return `${(ms / 1000).toFixed(1)} s`;
}

export function formatEta(job: { eta_seconds: number | null; status: string }): string {
  if (job.status === "queued") return "Aguardando worker";
  if (job.status === "paused") return "Pausado";
  if (job.status === "completed") return "Finalizado";
  if (job.status === "cancelled") return "Cancelado";
  if (job.status === "failed") return "Falhou";
  if (job.status === "partial") return "Finalizado com pendências";
  if (job.eta_seconds == null) return "Calculando…";
  if (job.eta_seconds < 1) return "Quase lá…";
  return `~${formatSeconds(job.eta_seconds)} restantes`;
}

export function formatTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleTimeString("pt-BR", { hour12: false });
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleString("pt-BR", {
    day: "2-digit",
    month: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function summarizeParams(tool: string, params: Record<string, unknown>): string {
  const p = params ?? {};
  if (tool === "remove_bg") {
    const type = String(p.type ?? "auto");
    if (type === "color") {
      const color = String(p.color ?? "auto");
      return `cor ${color === "auto" ? "automática" : color} · tol. ${p.tolerance ?? 15}`;
    }
    return type === "ai" ? "forçado IA (rembg)" : "automático (auto)";
  }
  if (tool === "compress") {
    const bits: string[] = [];
    bits.push(`qualidade ${p.quality ?? 80}`);
    if (p.keep_format) bits.push("manter formato");
    else if (p.format) bits.push(`formato ${p.format}`);
    else bits.push("formato automático");
    if (p.lossless) bits.push("lossless");
    return bits.join(" · ");
  }
  if (tool === "avatar") {
    return `limite ${p.max_size ?? 1000} KB · ${p.keep_format ? "manter formato" : "WebP"}`;
  }
  if (tool === "vectorize") {
    if (p.mode === "centerline") {
      const thr = p.threshold == null || p.threshold === "" ? "Otsu" : `threshold ${p.threshold}`;
      return `centerline · ${thr} · stroke ${p.stroke_width ?? 3}${p.invert ? " · invertido" : ""}`;
    }
    const bits = [`outline · ${p.colormode ?? "color"}`, `preset ${p.preset ?? "excellent"}`];
    if (p.upscale && Number(p.upscale) > 1) bits.push(`upscale ${p.upscale}x`);
    return bits.join(" · ");
  }
  return "";
}

export function metricBadges(metrics: Record<string, unknown> | null | undefined): string[] {
  if (!metrics) return [];
  const out: string[] = [];
  const m = metrics;
  if (m.skipped) {
    out.push("Pequeno (<50KB): original copiado");
    return out;
  }
  if (m.strategy === "ai") out.push("IA (rembg)");
  if (m.strategy === "color") {
    const color = Array.isArray(m.background_color)
      ? `rgb(${(m.background_color as number[]).join(", ")})`
      : "cor";
    out.push(`Cor ${color}`);
    if (m.removed_pixels != null) out.push(`${m.removed_pixels} px removidos`);
  }
  if (typeof m.reduction_pct === "number") {
    out.push(`${m.reduction_pct >= 0 ? "-" : "+"}${Math.abs(m.reduction_pct).toFixed(0)}%`);
  }
  if (typeof m.output_size === "number") out.push(`saída ${formatKB(m.output_size / 1024)}`);
  if (typeof m.target_format === "string") out.push(String(m.target_format).toUpperCase());
  if (m.lossless === true) out.push("lossless");
  if (typeof m.quality === "number") out.push(`quality ${m.quality}`);
  if (m.resized === true) out.push("redimensionado");
  if (typeof m.backend === "string") out.push(`backend ${m.backend}`);
  if (typeof m.num_paths === "number") out.push(`${m.num_paths} paths`);
  if (typeof m.num_strokes === "number") out.push(`${m.num_strokes} traços`);
  if (typeof m.svg_size === "number") out.push(`SVG ${formatKB(m.svg_size / 1024)}`);
  return out;
}
