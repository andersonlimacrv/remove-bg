import { useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  ArrowDown,
  ArrowRight,
  Ban,
  Check,
  CheckCircle2,
  ChevronDown,
  Clock,
  Download,
  ExternalLink,
  FileImage,
  ImageOff,
  Images,
  Loader2,
  Pause,
  Play,
  RotateCcw,
  Square,
  Terminal,
  X,
  XCircle,
  Zap,
} from "lucide-react";
import { toast } from "sonner";

import { CollapsibleContent } from "@/components/CollapsibleContent";
import { toolMeta } from "@/components/ToolBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Progress } from "@/components/ui/progress";
import {
  TOOL_STEPS_FALLBACK,
  formatDateTime,
  formatEta,
  formatKB,
  formatMs,
  formatSeconds,
  formatTime,
  isTerminalStatus,
  metricBadges,
  statusLabel,
  statusVariant,
  summarizeParams,
  toolLabel,
} from "@/lib/format";
import { cn } from "@/lib/utils";
import type { JobDetail, JobItem, JobLog, Tool } from "@/types";

export type ControlAction = "pause" | "resume" | "retry" | "cancel" | "cancel-force";

interface Props {
  job: JobDetail;
  onControl: (action: ControlAction) => Promise<void>;
  onGoStudio: () => void;
  onOpenResult?: (item: JobItem) => void;
  focusItemId?: number | null;
  focusToken?: number;
}

const ACTIVE_STATUSES = new Set(["queued", "running", "paused", "cancelling"]);

function downloadUrlForItem(item: JobItem): string | null {
  if (!item.output_file) return item.output_url;
  const { category, date, name } = item.output_file;
  return `/api/files/${category}/${date}/${encodeURIComponent(name)}?download=1`;
}

/** Percentual estimado do arquivo com base nas etapas persistidas (0-100). */
function itemPercent(item: JobItem): number | null {
  if (item.status === "succeeded") return 100;
  if (item.status === "failed" || item.status === "cancelled") return null;
  if (item.status === "pending") return 0;
  const total = item.step_total || 0;
  if (total <= 0) return 0;
  const index = Math.min(total, Math.max(0, item.step_index || 0));
  const fraction =
    typeof item.progress === "number"
      ? Math.min(1, Math.max(0, item.progress))
      : 0;
  return Math.min(99, Math.round(((index + fraction) / total) * 100));
}

function JobStepper({ job }: { job: JobDetail }) {
  const fallback = TOOL_STEPS_FALLBACK[job.tool as Tool] ?? TOOL_STEPS_FALLBACK.remove_bg;
  const steps = job.items.find((it) => it.steps && it.steps.length > 0)?.steps ?? fallback;
  const runningItem = job.items.find((it) => it.status === "running");
  const failedItem = job.items.find((it) => it.status === "failed");
  const done = job.status === "completed";

  let current = 0;
  if (done) current = steps.length;
  else if (runningItem) current = Math.min(steps.length - 1, runningItem.step_index);
  else if (job.status === "cancelled") current = -1;
  else if (failedItem && !job.items.some((it) => it.status === "succeeded")) {
    current = Math.min(steps.length - 1, failedItem.step_index);
  } else if (job.status === "partial" || job.status === "failed") {
    current = Math.max(0, ...job.items.map((it) => it.step_index));
  } else if (job.status === "paused") {
    current = Math.max(0, ...job.items.map((it) => it.step_index));
  }

  return (
    <div className="mx-auto w-fit max-w-full space-y-2">
      <ol className="flex flex-col">
        {steps.map((label, index) => {
          const isDone = done || (current >= 0 && index < current);
          const isActive =
            !done &&
            current >= 0 &&
            index === current &&
            ["running", "queued", "paused", "cancelling"].includes(job.status);
          const isFailed =
            !done &&
            current >= 0 &&
            index === current &&
            ["failed", "partial"].includes(job.status) &&
            !!failedItem &&
            !runningItem;
          const isCancelled = job.status === "cancelled" && index === current;
          return (
            <li
              key={`${label}-${index}`}
              className="relative flex min-w-0 flex-row items-center gap-2.5 py-1"
            >
              {index < steps.length - 1 && (
                <span
                  aria-hidden
                  className={cn(
                    "absolute top-3 -bottom-3 left-3 w-0.5 -translate-x-1/2",
                    isDone ? "bg-primary" : "bg-border"
                  )}
                />
              )}
              <span
                className={cn(
                  "relative z-10 flex size-6 shrink-0 items-center justify-center rounded-full border-2 bg-card text-[10px] font-semibold transition-colors",
                  isDone && "border-primary bg-primary text-primary-foreground",
                  isActive && "border-primary text-primary",
                  isFailed && "border-destructive bg-destructive text-destructive-foreground",
                  isCancelled && "border-muted-foreground/50 text-muted-foreground",
                  !isDone &&
                    !isActive &&
                    !isFailed &&
                    !isCancelled &&
                    "border-border text-muted-foreground"
                )}
              >
                {isDone ? (
                  <Check className="size-3" />
                ) : isActive ? (
                  job.status === "paused" ? (
                    <Pause className="size-3" />
                  ) : (
                    <Loader2 className="size-3 animate-spin" />
                  )
                ) : isFailed ? (
                  <X className="size-3" />
                ) : isCancelled ? (
                  <Ban className="size-3" />
                ) : (
                  index + 1
                )}
              </span>
              <span
                className={cn(
                  "min-w-0 text-[11px] leading-tight break-words",
                  isDone || isActive
                    ? "font-medium text-foreground"
                    : "text-muted-foreground"
                )}
              >
                {label}
              </span>
            </li>
          );
        })}
      </ol>
      <div className="flex min-h-4 items-start gap-1.5 text-left text-[11px] text-muted-foreground">
        {job.status === "running" && job.current_item ? (
          <>
            <Loader2 className="mt-0.5 size-3 shrink-0 animate-spin text-primary" />
            <span className="min-w-0 truncate">
              <span className="font-medium text-foreground">{job.current_item}</span>
              {job.current_step ? ` — ${job.current_step}` : ""}
            </span>
          </>
        ) : job.status === "paused" ? (
          "Pausado — retome para continuar de onde parou."
        ) : job.status === "completed" ? (
          "Todas as entregas foram concluídas."
        ) : job.status === "cancelled" ? (
          `Cancelado — ${job.succeeded} de ${job.total_items} concluídos.`
        ) : job.status === "failed" ? (
          "Nenhum arquivo foi concluído. Veja os erros abaixo."
        ) : job.status === "partial" ? (
          "Finalizado com pendências — veja os itens abaixo."
        ) : job.status === "queued" ? (
          "Aguardando um worker livre…"
        ) : (
          "Cancelando itens em andamento…"
        )}
      </div>
    </div>
  );
}

function ItemCard({
  item,
  tool,
  onOpenResult,
}: {
  item: JobItem;
  tool: string;
  onOpenResult?: (item: JobItem) => void;
}) {
  const [imgError, setImgError] = useState(false);
  const steps = item.steps.length > 0 ? item.steps : TOOL_STEPS_FALLBACK[tool as Tool] ?? [];
  const succeeded = item.status === "succeeded";
  const failed = item.status === "failed";
  const cancelled = item.status === "cancelled";
  const running = item.status === "running";
  const badges = metricBadges(item.metrics);
  const download = downloadUrlForItem(item);
  const percent = itemPercent(item);
  const canOpenResult =
    succeeded && !!item.output_file && !!item.output_url && !!onOpenResult;

  const statusIcon = succeeded ? (
    <CheckCircle2 className="size-4 text-chart-2" />
  ) : failed ? (
    <XCircle className="size-4 text-destructive" />
  ) : cancelled ? (
    <Ban className="size-4 text-muted-foreground" />
  ) : running ? (
    <Loader2 className="size-4 animate-spin text-primary" />
  ) : (
    <Clock className="size-4 text-muted-foreground" />
  );

  return (
    <div
      className={cn(
        "rounded-lg border bg-background/50 p-3 transition-colors",
        running && "border-primary/50 bg-primary/[0.04]",
        failed && "border-destructive/40",
        succeeded && "border-chart-2/30"
      )}
    >
      <div className="flex gap-3">
        <button
          type="button"
          onClick={() => {
            if (canOpenResult) onOpenResult?.(item);
          }}
          disabled={!canOpenResult}
          title={canOpenResult ? "Ver nos resultados" : undefined}
          aria-label={canOpenResult ? `Ver ${item.input_name} nos resultados` : undefined}
          className={cn(
            "group/thumb checkerboard-sm relative flex size-16 shrink-0 items-center justify-center overflow-hidden rounded-md border transition-all",
            canOpenResult
              ? "cursor-pointer hover:border-primary hover:shadow-md focus-visible:ring-2 focus-visible:ring-primary focus-visible:outline-none"
              : "cursor-default"
          )}
        >
          {item.input_url && !imgError ? (
            <img
              src={item.input_url}
              alt={item.input_name}
              className="max-h-full max-w-full object-contain"
              loading="lazy"
              onError={() => setImgError(true)}
            />
          ) : (
            <ImageOff className="size-5 text-muted-foreground" />
          )}
          {canOpenResult && (
            <span className="pointer-events-none absolute inset-0 hidden items-center justify-center bg-background/70 opacity-0 transition-opacity group-hover/thumb:opacity-100 sm:flex">
              <span className="flex items-center gap-1 rounded-full border bg-background/95 px-1.5 py-0.5 text-[9px] font-medium shadow-xs">
                <ExternalLink className="size-2.5" /> Resultados
              </span>
            </span>
          )}
        </button>
        <div className="min-w-0 flex-1 space-y-2">
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            {statusIcon}
            <span className="min-w-0 flex-1 truncate text-sm font-medium" title={item.input_name}>
              {item.input_name}
            </span>
            {percent !== null && (
              <span
                className="shrink-0 font-mono text-xs font-semibold text-foreground/90 tabular-nums"
                title="Progresso estimado pelas etapas"
              >
                {percent}%
              </span>
            )}
            <Badge variant={statusVariant(item.status)}>{statusLabel(item.status)}</Badge>
            {item.duration_ms != null && (
              <span className="text-[11px] text-muted-foreground">{formatMs(item.duration_ms)}</span>
            )}
          </div>

          {steps.length > 0 && (
            <div className="flex gap-1" aria-hidden>
              {steps.map((_, index) => {
                const active = running && index === item.step_index;
                const complete = succeeded || (running && index < item.step_index) ||
                  (failed && index < item.step_index) ||
                  (cancelled && index < item.step_index);
                return (
                  <span
                    key={index}
                    className={cn(
                      "h-1.5 flex-1 overflow-hidden rounded-full bg-muted",
                      complete && (failed ? "bg-destructive/70" : "bg-primary/80"),
                      active && "live-gradient bg-primary/30"
                    )}
                  />
                );
              })}
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
            <span className="min-w-0 truncate">
              {running
                ? `${item.step ?? "Processando"}${item.step_total > 0 ? ` · etapa ${Math.min(item.step_index + 1, item.step_total)} de ${item.step_total}` : ""}`
                : succeeded
                  ? "Entregue"
                  : failed
                    ? "Falhou"
                    : cancelled
                      ? item.step ?? "Cancelado"
                      : "Aguardando na fila"}
            </span>
            <div className="flex flex-wrap items-center gap-2">
              {item.attempts > 1 && <span>tentativa {item.attempts}</span>}
              {canOpenResult && (
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  className="h-7 gap-1 px-2 text-[11px] text-primary hover:bg-primary/10 hover:text-primary"
                  onClick={() => onOpenResult?.(item)}
                  title="Ver este arquivo nos resultados"
                >
                  <ExternalLink className="size-3" /> Resultados
                </Button>
              )}
              {succeeded && download && (
                <Button asChild size="sm" variant="secondary" className="h-7 gap-1 px-2 text-[11px]">
                  <a href={download} download>
                    <Download className="size-3" /> Baixar
                  </a>
                </Button>
              )}
            </div>
          </div>

          {badges.length > 0 && (
            <div className="flex flex-wrap gap-1">
              {badges.map((text) => (
                <span
                  key={text}
                  className="rounded bg-muted/70 px-1.5 py-0.5 text-[10px] text-muted-foreground"
                >
                  {text}
                </span>
              ))}
            </div>
          )}

          {failed && item.error && (
            <div className="flex items-start gap-1.5 rounded-md border border-destructive/30 bg-destructive/10 px-2 py-1.5 text-xs text-destructive">
              <AlertTriangle className="mt-0.5 size-3.5 shrink-0" />
              <span className="break-words">{item.error}</span>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function LogPanel({
  logs,
  live,
  collapsed = false,
  onToggle,
}: {
  logs: JobLog[];
  live: boolean;
  collapsed?: boolean;
  onToggle?: () => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [autoScroll, setAutoScroll] = useState(true);

  useEffect(() => {
    if (autoScroll && ref.current) {
      ref.current.scrollTop = ref.current.scrollHeight;
    }
  }, [logs.length, autoScroll, collapsed]);

  return (
    <section
      data-testid="activity-log-panel"
      className={cn(
        "flex flex-col overflow-hidden rounded-xl border bg-background/60 transition-[height] duration-[380ms] ease-[cubic-bezier(0.22,1,0.36,1)] lg:h-full",
        collapsed && "shrink-0 lg:h-[50px] lg:self-start"
      )}
    >
      <div
        className={cn(
          "flex shrink-0 items-center justify-between gap-2 px-4 py-3",
          !collapsed && "border-b bg-card/30"
        )}
      >
        <div className="flex min-w-0 items-center gap-2 text-sm font-medium">
          <Terminal className="size-4 shrink-0 text-muted-foreground" />
          <span className="min-w-0 leading-tight">Registro em tempo real</span>
        </div>
        <div className="flex shrink-0 items-center gap-1.5 text-[11px] text-muted-foreground">
          {live && (
            <span className="flex items-center gap-1 text-primary">
              <span className="pulse-dot size-1.5 rounded-full bg-primary" /> ao vivo
            </span>
          )}
          <span>{logs.length} linhas</span>
          {onToggle && (
            <Button
              type="button"
              variant="ghost"
              size="icon-sm"
              className="size-6"
              onClick={onToggle}
              aria-expanded={!collapsed}
              title={collapsed ? "Expandir registro" : "Recolher registro"}
              aria-label={collapsed ? "Expandir registro" : "Recolher registro"}
            >
              <ChevronDown
                className={cn(
                  "size-3.5 transition-transform duration-300 ease-out",
                  collapsed && "-rotate-90"
                )}
              />
            </Button>
          )}
        </div>
      </div>
      <CollapsibleContent
        open={!collapsed}
        className="min-h-0 lg:flex-1"
        innerClassName="h-full"
      >
        <div className="relative h-full">
          <div
            ref={ref}
            onScroll={(e) => {
              const el = e.currentTarget;
              setAutoScroll(el.scrollHeight - el.scrollTop - el.clientHeight < 40);
            }}
            className="app-scrollbar min-h-[179px] max-h-[329px] overflow-y-auto px-3 py-2 font-mono text-[11px] leading-relaxed sm:max-h-[389px] lg:h-full lg:min-h-0 lg:max-h-none"
          >
            {logs.length === 0 ? (
              <p className="py-8 text-center text-muted-foreground">Sem registros ainda…</p>
            ) : (
              logs.map((log, index) => (
                <div
                  key={`${log.ts}-${index}`}
                  className={cn(
                    "flex gap-2 border-b border-border/40 py-1 last:border-0",
                    log.level === "error" && "text-destructive",
                    log.level === "debug" && "text-muted-foreground/70",
                    log.level === "warn" && "text-chart-4"
                  )}
                >
                  <span className="shrink-0 text-muted-foreground/60">{formatTime(log.ts)}</span>
                  <span className="min-w-0 break-words whitespace-pre-wrap">{log.message}</span>
                </div>
              ))
            )}
          </div>
          {!autoScroll && logs.length > 0 && (
            <Button
              type="button"
              size="sm"
              variant="secondary"
              className="absolute bottom-3 left-3 h-7 gap-1 rounded-full px-2.5 text-[11px] shadow-md"
              onClick={() => {
                setAutoScroll(true);
                ref.current?.scrollTo({ top: ref.current.scrollHeight, behavior: "smooth" });
              }}
            >
              <ArrowDown className="size-3" /> Ir para o final
            </Button>
          )}
        </div>
      </CollapsibleContent>
    </section>
  );
}

export function JobTracker({
  job,
  onControl,
  onGoStudio,
  onOpenResult,
  focusItemId = null,
  focusToken,
}: Props) {
  const [busy, setBusy] = useState<string | null>(null);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [tick, setTick] = useState(0);
  const [highlightItemId, setHighlightItemId] = useState<number | null>(null);
  const [collapsed, setCollapsed] = useState({ items: false, logs: false });
  const itemRefs = useRef<Map<number, HTMLDivElement>>(new Map());
  const heroTool = toolMeta(job.tool);
  const HeroToolIcon = heroTool.icon;
  const active = ACTIVE_STATUSES.has(job.status);
  const running = job.status === "running" || job.status === "cancelling";
  const terminal = isTerminalStatus(job.status);
  const hasFailures = job.failed > 0;

  useEffect(() => {
    if (!running) return;
    const id = window.setInterval(() => setTick((t) => t + 1), 1000);
    return () => window.clearInterval(id);
  }, [running]);

  useEffect(() => {
    if (focusItemId == null) return;
    setHighlightItemId(focusItemId);
    const scrollTimer = window.setTimeout(() => {
      itemRefs.current
        .get(focusItemId)
        ?.scrollIntoView({ behavior: "smooth", block: "center" });
    }, 140);
    const clearTimer = window.setTimeout(() => {
      setHighlightItemId((cur) => (cur === focusItemId ? null : cur));
    }, 3600);
    return () => {
      window.clearTimeout(scrollTimer);
      window.clearTimeout(clearTimer);
    };
  }, [focusItemId, focusToken, job.id]);

  const elapsed = useMemo(() => {
    if (running && job.started_at) {
      const start = new Date(job.started_at).getTime();
      if (!Number.isNaN(start)) return Math.max(0, (Date.now() - start) / 1000);
    }
    return job.elapsed_seconds;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [job.elapsed_seconds, job.started_at, running, tick]);

  const run = async (action: ControlAction, label: string) => {
    setBusy(action);
    try {
      await onControl(action);
      toast.success(label);
      setCancelOpen(false);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Não foi possível executar a ação.");
    } finally {
      setBusy(null);
    }
  };

  const downloadAll = `/api/jobs/${job.id}/download`;
  const canDownload = job.succeeded > 0;

  return (
    <div className="flex min-h-0 flex-col gap-4 lg:flex-1">
      <Card className="@container shrink-0 gap-0 overflow-hidden py-0">
        <div className="relative border-b bg-gradient-to-br from-primary/10 via-card to-card px-5 py-3.5">
          <div className="flex flex-col gap-3 @xl:flex-row @xl:items-center @xl:justify-between">
            <div className="min-w-0 space-y-1.5">
              <div className="flex flex-wrap items-center gap-2">
                <span
                  className={cn(
                    "flex size-9 shrink-0 items-center justify-center rounded-xl border shadow-xs",
                    heroTool.iconClass
                  )}
                >
                  <HeroToolIcon className="size-4.5" />
                </span>
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-base font-semibold tracking-tight">
                      {toolLabel(job.tool)} · Job #{job.id}
                    </h2>
                    <Badge variant={statusVariant(job.status)} className="gap-1.5">
                      {running && <span className="pulse-dot size-1.5 rounded-full bg-current" />}
                      {statusLabel(job.status)}
                    </Badge>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    {summarizeParams(job.tool, job.params)} · criado em {formatDateTime(job.created_at)}
                    {job.keep_in_inbox ? " · cópia na inbox" : ""}
                  </p>
                </div>
              </div>
            </div>

            <div className="flex shrink-0 items-end gap-4 @xl:items-center">
              <div className="text-right">
                <div className="text-3xl font-bold leading-none tracking-tight tabular-nums">
                  {Math.round(job.percent)}
                  <span className="text-sm text-muted-foreground">%</span>
                </div>
                <div className="mt-1 text-xs text-muted-foreground">
                  {job.succeeded}/{job.total_items} entregues
                </div>
              </div>
              <div className="space-y-0.5 text-right text-[11px]">
                <div className="flex items-center justify-end gap-1.5 font-medium">
                  <Clock className="size-3 text-muted-foreground" />
                  {formatEta(job)}
                </div>
                <div className="text-muted-foreground tabular-nums">
                  decorrido: {formatSeconds(elapsed)}
                </div>
              </div>
            </div>
          </div>

          <div className="mt-3 space-y-1">
            <div className="flex items-center justify-between gap-2 text-[11px]">
              <span className="font-medium text-muted-foreground">
                Progresso geral (etapas concluídas)
              </span>
              <span className="font-semibold text-foreground tabular-nums">
                {Math.round(job.percent)}% · {job.succeeded}/{job.total_items} arquivos
              </span>
            </div>
            <div className="relative">
              <Progress
                value={job.percent}
                className="h-2 bg-foreground/10"
                indicatorClassName={cn(
                  job.status === "failed" && "bg-destructive",
                  job.status === "cancelled" && "bg-muted-foreground",
                  job.status === "partial" && "bg-chart-4"
                )}
              />
              {running && (
                <div className="shimmer pointer-events-none absolute inset-0 rounded-full opacity-40" />
              )}
            </div>
          </div>
        </div>

        <CardContent className="space-y-3 px-5 py-3.5">
          <div className="grid gap-3 @sm:grid-cols-[minmax(160px,200px)_minmax(0,1fr)] @sm:items-stretch">
          <div className="grid grid-cols-2 gap-1.5 @sm:grid-cols-1 @sm:grid-rows-[repeat(5,minmax(0,1fr))]">
            <div className="flex min-w-0 items-center justify-between gap-2 rounded-lg border bg-background/40 px-2.5 py-1.5">
              <span className="min-w-0 truncate text-[11px] text-muted-foreground">Total</span>
              <span className="shrink-0 text-sm font-semibold tabular-nums">{job.total_items}</span>
            </div>
            <div className="flex min-w-0 items-center justify-between gap-2 rounded-lg border bg-background/40 px-2.5 py-1.5">
              <span className="flex min-w-0 items-center gap-1 text-[11px] text-muted-foreground">
                <CheckCircle2 className="size-3 shrink-0 text-chart-2" />
                <span className="truncate">Entregues</span>
              </span>
              <span className="shrink-0 text-sm font-semibold tabular-nums text-chart-2">
                {job.succeeded}
              </span>
            </div>
            <div className="flex min-w-0 items-center justify-between gap-2 rounded-lg border bg-background/40 px-2.5 py-1.5">
              <span className="flex min-w-0 items-center gap-1 text-[11px] text-muted-foreground">
                <XCircle className="size-3 shrink-0 text-destructive" />
                <span className="truncate">Falhas</span>
              </span>
              <span className="shrink-0 text-sm font-semibold tabular-nums">{job.failed}</span>
            </div>
            <div className="flex min-w-0 items-center justify-between gap-2 rounded-lg border bg-background/40 px-2.5 py-1.5">
              <span className="flex min-w-0 items-center gap-1 text-[11px] text-muted-foreground">
                <Ban className="size-3 shrink-0" />
                <span className="truncate">Cancelados</span>
              </span>
              <span className="shrink-0 text-sm font-semibold tabular-nums">{job.cancelled}</span>
            </div>
            <div className="col-span-2 flex min-w-0 items-center justify-between gap-2 rounded-lg border border-primary/25 bg-primary/[0.06] px-2.5 py-1.5 @sm:col-span-1">
              <span className="min-w-0 truncate text-[11px] text-muted-foreground">Progresso</span>
              <span className="shrink-0 text-sm font-semibold tabular-nums text-primary">
                {Math.round(job.percent)}%
              </span>
            </div>
          </div>

          <div className="rounded-lg border bg-background/25 p-3">
            <JobStepper job={job} />
          </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {(job.status === "queued" || job.status === "running") && (
              <Button
                variant="outline"
                size="sm"
                disabled={busy !== null}
                onClick={() => run("pause", "Job pausado.")}
              >
                {busy === "pause" ? <Loader2 className="animate-spin" /> : <Pause />}
                Pausar
              </Button>
            )}
            {job.status === "paused" && (
              <Button
                size="sm"
                disabled={busy !== null}
                onClick={() => run("resume", "Job retomado.")}
              >
                {busy === "resume" ? <Loader2 className="animate-spin" /> : <Play />}
                Retomar
              </Button>
            )}
            {job.status === "cancelled" && (
              <Button
                size="sm"
                disabled={busy !== null}
                onClick={() => run("resume", "Job retomado.")}
              >
                {busy === "resume" ? <Loader2 className="animate-spin" /> : <Play />}
                Retomar
              </Button>
            )}
            {!terminal && (
              <Button
                variant="outline"
                size="sm"
                disabled={busy !== null}
                onClick={() => setCancelOpen(true)}
                className="text-destructive hover:bg-destructive/10 hover:text-destructive"
              >
                {job.status === "cancelling" ? (
                  <>
                    <Loader2 className="animate-spin" /> Cancelando…
                  </>
                ) : (
                  <>
                    <Square /> Cancelar
                  </>
                )}
              </Button>
            )}
            {job.status === "cancelling" && (
              <Button
                variant="destructive"
                size="sm"
                disabled={busy !== null}
                onClick={() => run("cancel-force", "Cancelamento forçado solicitado.")}
              >
                {busy === "cancel-force" ? <Loader2 className="animate-spin" /> : <Zap />}
                Forçar cancelamento
              </Button>
            )}
            {hasFailures && terminal && (
              <Button
                size="sm"
                variant="secondary"
                disabled={busy !== null}
                onClick={() => run("retry", "Falhas reenfileiradas.")}
              >
                {busy === "retry" ? <Loader2 className="animate-spin" /> : <RotateCcw />}
                Repetir falhas ({job.failed})
              </Button>
            )}
            {canDownload && (
              <Button asChild size="sm" variant="secondary">
                <a href={downloadAll} download>
                  <Download /> Baixar ZIP
                </a>
              </Button>
            )}
            {terminal && (
              <Button size="sm" variant="ghost" onClick={onGoStudio}>
                Novo job <ArrowRight />
              </Button>
            )}
          </div>

          {terminal && (
            <div
              className={cn(
                "flex items-start gap-2 rounded-lg border px-3 py-2 text-xs",
                job.status === "completed" && "border-chart-2/30 bg-chart-2/10 text-chart-2",
                job.status === "failed" && "border-destructive/30 bg-destructive/10 text-destructive",
                job.status === "cancelled" && "border-border bg-muted/40 text-muted-foreground",
                job.status === "partial" && "border-chart-4/30 bg-chart-4/10 text-chart-4"
              )}
            >
              {job.status === "completed" ? (
                <CheckCircle2 className="mt-0.5 size-4 shrink-0" />
              ) : (
                <AlertTriangle className="mt-0.5 size-4 shrink-0" />
              )}
              <div>
                {job.status === "completed" && (
                  <p>
                    Recibo: {job.succeeded} arquivo(s) entregue(s) em {formatSeconds(job.elapsed_seconds)}.
                  </p>
                )}
                {job.status === "partial" && (
                  <p>
                    Recibo parcial: {job.succeeded} entregues, {job.failed} falhas, {job.cancelled} cancelados.
                  </p>
                )}
                {job.status === "failed" && (
                  <p>Job falhou: {job.error ?? "todos os itens falharam"}.</p>
                )}
                {job.status === "cancelled" && (
                  <p>
                    Cancelado: {job.succeeded} de {job.total_items} concluídos antes do cancelamento.
                    Você pode retomar para processar os restantes.
                  </p>
                )}
              </div>
            </div>
          )}

          {job.error && job.status !== "failed" && job.status !== "partial" && job.status !== "cancelled" && (
            <p className="text-xs text-destructive">{job.error}</p>
          )}
        </CardContent>
      </Card>

      <div
        className={cn(
          "activity-panels grid min-h-0 gap-4 lg:grid-cols-[1.35fr_1fr] lg:grid-rows-1",
          collapsed.items && collapsed.logs ? "lg:flex-none" : "lg:flex-1"
        )}
        data-both-collapsed={collapsed.items && collapsed.logs ? "true" : "false"}
      >
        <section
          data-testid="activity-files-panel"
          className={cn(
            "flex flex-col overflow-hidden rounded-xl border bg-background/40 transition-[height] duration-[380ms] ease-[cubic-bezier(0.22,1,0.36,1)] lg:h-full",
            collapsed.items && "shrink-0 lg:h-[50px] lg:self-start"
          )}
        >
          <div
            className={cn(
              "flex shrink-0 items-center justify-between gap-2 px-4 py-3",
              !collapsed.items && "border-b bg-card/30"
            )}
          >
            <h3 className="flex min-w-0 items-center gap-2 text-sm font-medium">
              <FileImage className="size-4 shrink-0 text-muted-foreground" />
              <span className="truncate">Arquivos ({job.items.length})</span>
            </h3>
            <div className="flex shrink-0 items-center gap-1.5">
              {job.running > 0 ? (
                <span className="flex items-center gap-1.5 text-[11px] text-muted-foreground">
                  <Loader2 className="size-3 animate-spin" />
                  {job.running} em paralelo
                </span>
              ) : (
                <span className="flex items-center gap-1.5 text-[11px] text-muted-foreground">
                  <Images className="size-3" />
                  {job.succeeded}/{job.total_items} entregues
                </span>
              )}
              <Button
                type="button"
                variant="ghost"
                size="icon-sm"
                className="size-6"
                onClick={() =>
                  setCollapsed((cur) => ({ ...cur, items: !cur.items }))
                }
                aria-expanded={!collapsed.items}
                title={collapsed.items ? "Expandir arquivos" : "Recolher arquivos"}
                aria-label={collapsed.items ? "Expandir arquivos" : "Recolher arquivos"}
              >
                <ChevronDown
                  className={cn(
                    "size-3.5 transition-transform duration-300 ease-out",
                    collapsed.items && "-rotate-90"
                  )}
                />
              </Button>
            </div>
          </div>
          <CollapsibleContent
            open={!collapsed.items}
            className="min-h-0 lg:flex-1"
            innerClassName="h-full"
          >
            <div className="app-scrollbar min-h-[179px] max-h-[329px] overflow-y-auto p-3 sm:max-h-[389px] lg:h-full lg:min-h-0 lg:max-h-none">
              <div className="grid grid-cols-1 gap-2">
                {job.items.map((item) => (
                  <div
                    key={item.id}
                    ref={(el) => {
                      if (el) itemRefs.current.set(item.id, el);
                      else itemRefs.current.delete(item.id);
                    }}
                    className={cn(
                      "rounded-lg transition-all duration-500",
                      highlightItemId === item.id &&
                        "ring-2 ring-primary ring-offset-2 ring-offset-background"
                    )}
                  >
                    <ItemCard item={item} tool={job.tool} onOpenResult={onOpenResult} />
                  </div>
                ))}
              </div>
            </div>
          </CollapsibleContent>
        </section>
        <LogPanel
          logs={job.logs}
          live={active && !terminal}
          collapsed={collapsed.logs}
          onToggle={() => setCollapsed((cur) => ({ ...cur, logs: !cur.logs }))}
        />
      </div>

      <Dialog open={cancelOpen} onOpenChange={setCancelOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Cancelar o job #{job.id}?</DialogTitle>
            <DialogDescription>
              Os arquivos já concluídos são preservados. Os que ainda não começaram serão
              marcados como cancelados e você poderá retomar depois.
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-2 rounded-lg border bg-muted/30 p-3 text-xs text-muted-foreground">
            <p>
              <strong className="text-foreground">Cancelar pendentes:</strong> deixa os itens em
              execução terminarem e cancela o restante.
            </p>
            <p>
              <strong className="text-foreground">Forçar cancelamento:</strong> encerra o worker
              imediatamente (o arquivo em andamento pode ficar incompleto).
            </p>
          </div>
          <DialogFooter className="gap-2 sm:gap-2">
            <Button variant="ghost" onClick={() => setCancelOpen(false)}>
              Voltar
            </Button>
            <Button
              variant="outline"
              disabled={busy !== null}
              onClick={() => run("cancel", "Cancelamento solicitado.")}
            >
              {busy === "cancel" && <Loader2 className="animate-spin" />}
              Cancelar pendentes
            </Button>
            {(job.running > 0 || job.status === "cancelling") && (
              <Button
                variant="destructive"
                disabled={busy !== null}
                onClick={() => run("cancel-force", "Cancelamento forçado solicitado.")}
              >
                {busy === "cancel-force" && <Loader2 className="animate-spin" />}
                Forçar agora
              </Button>
            )}
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
