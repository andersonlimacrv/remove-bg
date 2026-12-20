import { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  Images,
  Loader2,
  Pause,
  RefreshCw,
  Settings2,
  Wand2,
  WifiOff,
} from "lucide-react";
import { Toaster, toast } from "sonner";

import { type ControlAction } from "@/components/JobTracker";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { GalleryView } from "@/features/GalleryView";
import { JobsView } from "@/features/JobsView";
import { SettingsView } from "@/features/SettingsView";
import { StudioView } from "@/features/StudioView";
import { useJobDetail } from "@/hooks/useJobDetail";
import { ApiError, api, postJson, putJson } from "@/lib/api";
import { isTerminalStatus, toolLabel } from "@/lib/format";
import { applyTheme } from "@/lib/themes";
import { cn } from "@/lib/utils";
import type { GalleryFocus, HealthInfo, JobDetail, JobItem, Settings } from "@/types";

type View = "studio" | "jobs" | "gallery" | "settings";

const NAV: Array<{ id: View; label: string; icon: typeof Wand2 }> = [
  { id: "studio", label: "Estúdio", icon: Wand2 },
  { id: "jobs", label: "Atividade", icon: Activity },
  { id: "gallery", label: "Resultados", icon: Images },
  { id: "settings", label: "Ajustes", icon: Settings2 },
];

export default function App() {
  const [view, setView] = useState<View>("studio");
  const [settings, setSettings] = useState<Settings>({
    theme: "default",
    color_mode: "dark",
    keep_in_inbox: true,
  });
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [online, setOnline] = useState(true);
  const [selectedJobId, setSelectedJobId] = useState<number | null>(null);
  const [galleryFocus, setGalleryFocus] = useState<GalleryFocus | null>(null);
  const [jobFocus, setJobFocus] = useState<{
    jobId: number;
    itemId: number | null;
    token: number;
  } | null>(null);
  const [dataVersion, setDataVersion] = useState(0);
  const [jobStreamKey, setJobStreamKey] = useState(0);
  const settingsRef = useRef(settings);
  settingsRef.current = settings;
  const trackedActiveRef = useRef<Set<number>>(new Set());
  const mainRef = useRef<HTMLElement>(null);

  const refreshHealth = useCallback(async () => {
    try {
      const info = await api<HealthInfo>("/api/health");
      setHealth(info);
      setOnline(true);
    } catch {
      setOnline(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const res = await api<{ settings: Settings }>("/api/settings");
        if (!cancelled) setSettings(res.settings);
      } catch {
        /* mantém padrões */
      }
      await refreshHealth();
      try {
        const active = await api<{ job: JobDetail | null }>("/api/jobs/active");
        if (!cancelled && active.job) {
          if (!isTerminalStatus(active.job.status)) {
            trackedActiveRef.current.add(active.job.id);
          }
          setSelectedJobId(active.job.id);
        }
      } catch {
        /* ignore */
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [refreshHealth]);

  useEffect(() => {
    applyTheme(settings.theme, settings.color_mode);
  }, [settings.theme, settings.color_mode]);

  useEffect(() => {
    mainRef.current?.scrollTo({ top: 0 });
  }, [view]);

  const updateSettings = useCallback(async (patch: Partial<Settings>) => {
    const previous = settingsRef.current;
    setSettings({ ...previous, ...patch });
    try {
      const res = await putJson<{ settings: Settings }>("/api/settings", patch);
      setSettings(res.settings);
    } catch (err) {
      setSettings(previous);
      toast.error(err instanceof Error ? err.message : "Erro ao salvar preferências.");
    }
  }, []);

  const handleTerminal = useCallback(
    (finished: JobDetail, wasActive: boolean) => {
      const tracked = trackedActiveRef.current.delete(finished.id);
      setDataVersion((v) => v + 1);
      void refreshHealth();
      if (!wasActive && !tracked) return;
      if (finished.status === "completed") {
        toast.success(
          `Job #${finished.id} concluído — ${finished.succeeded}/${finished.total_items} arquivo(s) entregues.`
        );
      } else if (finished.status === "partial") {
        toast.warning(
          `Job #${finished.id} finalizado com pendências (${finished.succeeded} ok, ${finished.failed} falhas).`
        );
      } else if (finished.status === "failed") {
        toast.error(`Job #${finished.id} falhou. Veja os erros no acompanhamento.`);
      } else if (finished.status === "cancelled") {
        toast.message(
          `Job #${finished.id} cancelado — ${finished.succeeded} de ${finished.total_items} concluídos.`
        );
      }
    },
    [refreshHealth]
  );

  const { job, loading, error } = useJobDetail(selectedJobId, {
    onTerminal: handleTerminal,
    streamKey: jobStreamKey,
  });

  const handleJobCreated = useCallback(
    (created: JobDetail) => {
      trackedActiveRef.current.add(created.id);
      setSelectedJobId(created.id);
      setDataVersion((v) => v + 1);
      setView("jobs");
      void refreshHealth();
    },
    [refreshHealth]
  );

  const handleOpenJobFromGallery = useCallback(
    (jobId: number, itemId: number | null) => {
      setSelectedJobId(jobId);
      setJobFocus({ jobId, itemId, token: Date.now() });
      setView("jobs");
    },
    []
  );

  const handleOpenResultFromJob = useCallback((item: JobItem) => {
    if (!item.output_file) return;
    setGalleryFocus({
      category: item.output_file.category,
      date: item.output_file.date,
      name: item.output_file.name,
      token: Date.now(),
    });
    setView("gallery");
  }, []);

  const clearGalleryFocus = useCallback(() => setGalleryFocus(null), []);

  const handleControl = useCallback(
    async (action: ControlAction) => {
      if (selectedJobId == null) throw new Error("Nenhum job selecionado.");
      const base = `/api/jobs/${selectedJobId}`;
      try {
        if (action === "pause") {
          await postJson(`${base}/pause`);
        } else if (action === "resume") {
          await postJson(`${base}/resume`);
          trackedActiveRef.current.add(selectedJobId);
          // O job pode ter saído de um estado terminal (SSE encerrado):
          // força o hook a buscar o estado atual e reabrir SSE/polling.
          setJobStreamKey((key) => key + 1);
          void refreshHealth();
        } else if (action === "retry") {
          await postJson(`${base}/retry`);
          trackedActiveRef.current.add(selectedJobId);
          setJobStreamKey((key) => key + 1);
          void refreshHealth();
        } else if (action === "cancel") {
          await postJson(`${base}/cancel`, { force: false });
        } else if (action === "cancel-force") {
          await postJson(`${base}/cancel`, { force: true });
        }
      } catch (err) {
        if (err instanceof ApiError && err.status === 409) {
          // Estado da tela ficou defasado: ressincroniza com o servidor.
          setJobStreamKey((key) => key + 1);
        }
        throw err;
      }
      setDataVersion((v) => v + 1);
    },
    [selectedJobId, refreshHealth]
  );

  const activeJob = job && !isTerminalStatus(job.status) ? job : null;
  const trackedJob = job && isTerminalStatus(job.status) ? job : null;

  return (
    <div className="flex h-dvh flex-col overflow-hidden">
      <header className="z-30 shrink-0 border-b bg-background/85 backdrop-blur-md">
        <div className="mx-auto flex w-full max-w-7xl flex-col gap-2 px-4 py-2.5 sm:h-14 sm:flex-row sm:items-center sm:justify-between sm:gap-4 sm:py-0">
          <div className="flex items-center justify-between gap-3">
            <button
              type="button"
              onClick={() => setView("studio")}
              className="flex items-center gap-2.5 text-left"
            >
              <span className="flex size-8 items-center justify-center rounded-lg bg-primary text-base font-bold text-primary-foreground shadow-xs">
                r
              </span>
              <span className="flex flex-col leading-tight">
                <span className="text-sm font-semibold tracking-tight">remove-bg</span>
                <span className="text-[10px] text-muted-foreground">
                  estúdio local de imagens
                </span>
              </span>
            </button>
            <div className="flex items-center gap-2 sm:hidden">
              <span
                className={cn(
                  "size-2 rounded-full",
                  online ? "bg-chart-2" : "bg-destructive"
                )}
                title={online ? "Servidor conectado" : "Servidor offline"}
              />
            </div>
          </div>

          <nav className="grid w-full grid-cols-4 gap-1 sm:flex sm:w-auto sm:items-center">
            {NAV.map((item) => {
              const Icon = item.icon;
              const active = view === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setView(item.id)}
                  className={cn(
                    "flex h-8 min-w-0 shrink-0 items-center justify-center gap-1 rounded-md px-1.5 text-xs font-medium transition-colors sm:gap-1.5 sm:px-2.5 sm:text-sm",
                    active
                      ? "bg-secondary text-secondary-foreground"
                      : "text-muted-foreground hover:bg-accent hover:text-accent-foreground"
                  )}
                >
                  <Icon className="size-3.5 shrink-0 sm:size-4" />
                  <span className="truncate">{item.label}</span>
                  {item.id === "jobs" && activeJob && (
                    <span className="pulse-dot ml-0.5 hidden size-1.5 rounded-full bg-primary sm:block" />
                  )}
                </button>
              );
            })}
          </nav>

          <div className="hidden items-center gap-2 sm:flex">
            <span className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <span
                className={cn(
                  "size-2 rounded-full",
                  online ? "bg-chart-2" : "bg-destructive"
                )}
              />
              {online ? "local" : "offline"}
            </span>
            <Badge variant="outline" className="font-mono text-[10px]">
              :{window.location.port || "80"}
            </Badge>
          </div>
        </div>
      </header>

      <main
        ref={mainRef}
        className={cn(
          "mx-auto w-full max-w-7xl min-h-0 flex-1",
          view === "jobs"
            ? "flex flex-col overflow-hidden px-0 py-3 sm:px-0 sm:py-4"
            : "app-scrollbar overflow-y-auto px-4 py-5 pb-28 sm:px-6 sm:py-6"
        )}
      >
        {!online && (
          <div className="mb-4 flex flex-col gap-2 rounded-lg border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive sm:flex-row sm:items-center sm:justify-between">
            <span className="flex items-center gap-2">
              <WifiOff className="size-4 shrink-0" />
              Servidor local indisponível. Verifique se <code>remove-bg serve</code> está em
              execução.
            </span>
            <Button
              size="sm"
              variant="outline"
              onClick={() => {
                void refreshHealth();
                setDataVersion((v) => v + 1);
              }}
            >
              <RefreshCw /> Tentar novamente
            </Button>
          </div>
        )}

        {view === "studio" && (
          <StudioView
            settings={settings}
            dataVersion={dataVersion}
            onJobCreated={handleJobCreated}
          />
        )}
        {view === "jobs" && (
          <JobsView
            job={job}
            loading={loading}
            error={error}
            selectedJobId={selectedJobId}
            dataVersion={dataVersion}
            onSelectJob={setSelectedJobId}
            onControl={handleControl}
            onGoStudio={() => setView("studio")}
            onOpenResult={handleOpenResultFromJob}
            focusItemId={
              jobFocus && jobFocus.jobId === selectedJobId ? jobFocus.itemId : null
            }
            focusToken={jobFocus?.token}
          />
        )}
        {view === "gallery" && (
          <GalleryView
            dataVersion={dataVersion}
            focus={galleryFocus}
            onFocusConsumed={clearGalleryFocus}
            onOpenJob={handleOpenJobFromGallery}
          />
        )}
        {view === "settings" && (
          <SettingsView
            settings={settings}
            health={health}
            onUpdateSettings={updateSettings}
            onRefreshHealth={refreshHealth}
          />
        )}
      </main>

      {activeJob && view !== "jobs" && (
        <button
          type="button"
          onClick={() => setView("jobs")}
          className="fixed right-3 bottom-3 left-3 z-40 overflow-hidden rounded-xl border bg-card/95 p-3 text-left shadow-lg backdrop-blur transition-colors hover:border-primary/50 sm:left-auto sm:w-80"
        >
          <div className="flex items-center gap-3">
            <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-primary/15 text-primary">
              {activeJob.status === "paused" ? (
                <Pause className="size-4" />
              ) : (
                <Loader2 className="size-4 animate-spin" />
              )}
            </span>
            <div className="min-w-0 flex-1">
              <div className="flex items-center justify-between gap-2">
                <span className="truncate text-xs font-semibold">
                  {toolLabel(activeJob.tool)} · Job #{activeJob.id}
                </span>
                <span className="shrink-0 text-xs font-semibold tabular-nums">
                  {Math.round(activeJob.percent)}%
                </span>
              </div>
              <div className="truncate text-[11px] text-muted-foreground">
                {activeJob.status === "paused"
                  ? "Pausado — toque para retomar"
                  : activeJob.current_item
                    ? `${activeJob.current_item}${activeJob.current_step ? ` — ${activeJob.current_step}` : ""}`
                    : activeJob.status === "queued"
                      ? "Aguardando worker…"
                      : "Processando…"}
              </div>
            </div>
          </div>
          <div className="absolute right-0 bottom-0 left-0 h-1 bg-muted">
            <div
              className="h-full bg-primary transition-all duration-500"
              style={{ width: `${Math.max(3, activeJob.percent)}%` }}
            />
          </div>
        </button>
      )}

      {trackedJob && view !== "jobs" && (
        <span className="sr-only">
          Job #{trackedJob.id} {trackedJob.status}
        </span>
      )}

      <Toaster
        theme={settings.color_mode}
        position="top-right"
        offset={{ top: 68, right: 16 }}
        richColors
        closeButton
        toastOptions={{ duration: 4500 }}
      />
    </div>
  );
}
