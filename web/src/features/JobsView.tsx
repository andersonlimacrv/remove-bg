import { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  ChevronDown,
  Clock,
  History,
  Loader2,
  PackageOpen,
  RefreshCw,
  Sparkles,
} from "lucide-react";

import { JobTracker, type ControlAction } from "@/components/JobTracker";
import { ScrollToTopButton } from "@/components/ScrollToTopButton";
import { ToolBadge } from "@/components/ToolBadge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/progress";
import { api } from "@/lib/api";
import {
  formatDateTime,
  formatSeconds,
  statusLabel,
  statusVariant,
  summarizeParams,
} from "@/lib/format";
import { cn } from "@/lib/utils";
import type { JobDetail, JobItem, JobSummary } from "@/types";

interface Props {
  job: JobDetail | null;
  loading: boolean;
  error: string | null;
  selectedJobId: number | null;
  dataVersion: number;
  onSelectJob: (id: number) => void;
  onControl: (action: ControlAction) => Promise<void>;
  onGoStudio: () => void;
  onOpenResult?: (item: JobItem) => void;
  focusItemId?: number | null;
  focusToken?: number;
}

const ACTIVE_STATUSES = new Set(["queued", "running", "paused", "cancelling"]);

export function JobsView({
  job,
  loading,
  error,
  selectedJobId,
  dataVersion,
  onSelectJob,
  onControl,
  onGoStudio,
  onOpenResult,
  focusItemId = null,
  focusToken,
}: Props) {
  const [jobs, setJobs] = useState<JobSummary[]>([]);
  const [loadingList, setLoadingList] = useState(true);
  const [canScrollDown, setCanScrollDown] = useState(false);
  const [showTopButton, setShowTopButton] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);
  const contentRef = useRef<HTMLDivElement>(null);

  const updateScrollHint = useCallback(() => {
    const el = scrollRef.current;
    if (!el) return;
    setCanScrollDown(el.scrollHeight - el.scrollTop - el.clientHeight > 24);
    const showTop = el.scrollTop > 160;
    setShowTopButton((prev) => (prev === showTop ? prev : showTop));
  }, []);

  useEffect(() => {
    updateScrollHint();
    const el = scrollRef.current;
    const content = contentRef.current;
    if (!el) return;
    const observer = new ResizeObserver(() => updateScrollHint());
    observer.observe(el);
    if (content) observer.observe(content);
    window.addEventListener("resize", updateScrollHint);
    return () => {
      observer.disconnect();
      window.removeEventListener("resize", updateScrollHint);
    };
  }, [updateScrollHint]);

  useEffect(() => {
    const frame = window.requestAnimationFrame(updateScrollHint);
    return () => window.cancelAnimationFrame(frame);
  }, [job, jobs, selectedJobId, updateScrollHint]);

  const scrollDown = () => {
    const el = scrollRef.current;
    if (!el) return;
    el.scrollBy({
      top: Math.max(180, Math.round(el.clientHeight * 0.82)),
      behavior: "smooth",
    });
  };

  const loadJobs = useCallback(async () => {
    try {
      const data = await api<{ jobs: JobSummary[] }>("/api/jobs?limit=60");
      setJobs(data.jobs);
      return data.jobs;
    } catch {
      return [];
    } finally {
      setLoadingList(false);
    }
  }, []);

  useEffect(() => {
    void loadJobs();
  }, [loadJobs, dataVersion]);

  useEffect(() => {
    const hasActive = jobs.some((j) => ACTIVE_STATUSES.has(j.status));
    if (!hasActive) return;
    const id = window.setInterval(() => {
      void loadJobs();
    }, 5000);
    return () => window.clearInterval(id);
  }, [jobs, loadJobs]);

  useEffect(() => {
    if (selectedJobId == null && jobs.length > 0) {
      onSelectJob(jobs[0].id);
    }
  }, [jobs, selectedJobId, onSelectJob]);

  return (
    <div className="relative flex min-h-0 flex-1 flex-col">
    <div
      ref={scrollRef}
      onScroll={updateScrollHint}
      className="app-scrollbar flex min-h-0 flex-1 flex-col overflow-y-auto overscroll-contain"
    >
      <div
        ref={contentRef}
        className="flex min-h-0 flex-1 flex-col gap-3 px-[26px] sm:px-11 lg:px-6"
      >
      <div className="flex shrink-0 flex-col gap-0.5 sm:flex-row sm:items-baseline sm:gap-3">
        <h1 className="flex shrink-0 items-center gap-2 text-xl font-semibold tracking-tight">
          <Activity className="size-5 text-primary" />
          Atividade
        </h1>
        <p className="hidden truncate text-xs text-muted-foreground sm:block sm:text-sm">
          Acompanhe cada job como um pedido: etapas, arquivos em paralelo, tempo restante e
          registro em tempo real.
        </p>
      </div>

      <div className="activity-grid grid flex-none gap-4 lg:min-h-[770px] lg:flex-1 lg:grid-cols-[290px_minmax(0,1fr)] lg:grid-rows-1">
        <aside className="order-2 flex min-h-0 flex-col lg:order-1 lg:h-full">
          <Card className="flex h-[230px] min-h-0 flex-col gap-0 overflow-hidden py-0 lg:h-full">
            <div className="flex shrink-0 items-center justify-between border-b px-4 py-3">
              <div className="flex items-center gap-2 text-sm font-semibold">
                <History className="size-4 text-muted-foreground" />
                Histórico
                {jobs.length > 0 && (
                  <Badge variant="secondary">{jobs.length}</Badge>
                )}
              </div>
              <Button
                variant="ghost"
                size="icon-sm"
                onClick={() => void loadJobs()}
                title="Atualizar histórico"
                aria-label="Atualizar histórico"
              >
                <RefreshCw className={cn(loadingList && "animate-spin")} />
              </Button>
            </div>
            <div className="app-scrollbar flex min-h-0 flex-1 flex-col gap-1.5 overflow-y-auto p-2.5">
              {jobs.length === 0 && !loadingList ? (
                <p className="px-2 py-6 text-center text-xs text-muted-foreground">
                  Nenhum job executado ainda.
                </p>
              ) : (
                jobs.map((item) => {
                  const active = item.id === selectedJobId;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => onSelectJob(item.id)}
                      className={cn(
                        "w-full rounded-lg border p-2.5 text-left transition-colors",
                        active
                          ? "border-primary/60 bg-primary/10"
                          : "border-transparent bg-background/40 hover:border-border hover:bg-accent/40"
                      )}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex min-w-0 flex-wrap items-center gap-1.5">
                          <ToolBadge tool={item.tool} />
                          <span className="font-mono text-[11px] text-muted-foreground">
                            #{item.id}
                          </span>
                        </div>
                        <Badge variant={statusVariant(item.status)} className="shrink-0 text-[10px]">
                          {statusLabel(item.status)}
                        </Badge>
                      </div>
                      <div className="mt-1.5 truncate text-[11px] text-muted-foreground">
                        {summarizeParams(item.tool, item.params)}
                      </div>
                      <div className="mt-1.5 flex items-center justify-between text-[11px] text-muted-foreground">
                        <span className="flex items-center gap-1">
                          <Clock className="size-3" />
                          {formatDateTime(item.created_at)}
                        </span>
                        <span className="tabular-nums">
                          {item.succeeded}/{item.total_items}
                          {item.elapsed_seconds != null
                            ? ` · ${formatSeconds(item.elapsed_seconds)}`
                            : ""}
                        </span>
                      </div>
                      {ACTIVE_STATUSES.has(item.status) && (
                        <div className="mt-1.5 h-1 overflow-hidden rounded-full bg-muted">
                          <div
                            className="h-full rounded-full bg-primary transition-all"
                            style={{ width: `${Math.max(4, item.percent)}%` }}
                          />
                        </div>
                      )}
                    </button>
                  );
                })
              )}
            </div>
          </Card>
        </aside>

        <main className="order-1 flex min-h-0 min-w-0 flex-col lg:order-2 lg:h-full">
          {loading && !job ? (
            <div className="space-y-4">
              <Skeleton className="h-52 w-full rounded-xl" />
              <div className="grid gap-4 lg:grid-cols-2">
                <Skeleton className="h-64 w-full rounded-xl" />
                <Skeleton className="h-64 w-full rounded-xl" />
              </div>
            </div>
          ) : error ? (
            <Card>
              <CardContent className="py-10 text-center">
                <p className="text-sm text-destructive">{error}</p>
              </CardContent>
            </Card>
          ) : job ? (
            <JobTracker
              job={job}
              onControl={onControl}
              onGoStudio={onGoStudio}
              onOpenResult={onOpenResult}
              focusItemId={focusItemId}
              focusToken={focusToken}
            />
          ) : (
            <Card className="border-dashed">
              <CardContent className="flex flex-col items-center gap-3 py-16 text-center">
                <span className="flex size-12 items-center justify-center rounded-full bg-muted">
                  <PackageOpen className="size-6 text-muted-foreground" />
                </span>
                <div className="space-y-1">
                  <h3 className="text-base font-semibold">Nenhum job selecionado</h3>
                  <p className="max-w-sm text-sm text-muted-foreground">
                    Escolha uma ferramenta no Estúdio, envie imagens e acompanhe o
                    processamento aqui em tempo real.
                  </p>
                </div>
                <Button onClick={onGoStudio}>
                  <Sparkles /> Ir para o Estúdio
                </Button>
              </CardContent>
            </Card>
          )}
        </main>
      </div>
      </div>
    </div>

    {canScrollDown && (
      <>
        <div className="pointer-events-none absolute inset-x-0 bottom-0 z-10 h-16 bg-gradient-to-t from-background via-background/75 to-transparent" />
        <button
          type="button"
          data-testid="scroll-hint"
          onClick={scrollDown}
          className="absolute bottom-3 left-1/2 z-20 flex -translate-x-1/2 items-center gap-1.5 rounded-full border border-primary/45 bg-card/95 px-3 py-1.5 text-xs font-medium shadow-lg backdrop-blur-md transition-colors hover:border-primary hover:bg-card focus-visible:ring-2 focus-visible:ring-primary focus-visible:outline-none"
          aria-label="Rolar para ver mais"
        >
          <ChevronDown className="size-3.5 animate-bounce text-primary" />
          Rolar para ver mais
        </button>
      </>
    )}
    <ScrollToTopButton
      visible={showTopButton}
      onClick={() => scrollRef.current?.scrollTo({ top: 0, behavior: "smooth" })}
      className="absolute right-3 bottom-3 z-30 sm:right-4 sm:bottom-4"
    />
    </div>
  );
}
