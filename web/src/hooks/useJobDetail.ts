import { useEffect, useRef, useState } from "react";

import { api } from "@/lib/api";
import { isTerminalStatus } from "@/lib/format";
import type { JobDetail, JobLog } from "@/types";

interface Options {
  onTerminal?: (job: JobDetail, wasActive: boolean) => void;
  /** Incrementar para forçar reconexão (ex.: após retomar/repetir um job terminal). */
  streamKey?: number;
}

function logKey(ts: string, message: string) {
  return `${ts}|${message}`;
}

export function useJobDetail(jobId: number | null, options: Options = {}) {
  const { streamKey = 0 } = options;
  const [job, setJob] = useState<JobDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const onTerminalRef = useRef(options.onTerminal);
  onTerminalRef.current = options.onTerminal;

  useEffect(() => {
    if (jobId == null) {
      setJob(null);
      setLoading(false);
      setError(null);
      return;
    }
    let disposed = false;
    let es: EventSource | null = null;
    let pollId: number | null = null;
    let terminalHandled: number | null = null;
    let observedActive = false;
    let lastSeq = 0;
    const seenLogs = new Set<string>();

    setJob(null);
    setError(null);
    setLoading(true);

    const closeStreams = () => {
      if (es) {
        es.close();
        es = null;
      }
      if (pollId != null) {
        window.clearInterval(pollId);
        pollId = null;
      }
    };

    const finish = (full: JobDetail) => {
      if (!isTerminalStatus(full.status)) return;
      if (terminalHandled === full.id) return;
      terminalHandled = full.id;
      closeStreams();
      onTerminalRef.current?.(full, observedActive);
    };

    const connect = (afterSeq: number = lastSeq) => {
      if (disposed || es) return;
      // Começa depois do snapshot já carregado via GET: evita replay de
      // eventos terminais de ciclos antigos (job retomado/repetido).
      es = new EventSource(`/api/jobs/${jobId}/events?after=${afterSeq}`);
      es.onmessage = (message) => {
        if (disposed) return;
        let event: {
          seq: number;
          type: string;
          payload: Record<string, unknown>;
          created_at: string;
        };
        try {
          event = JSON.parse(message.data);
        } catch {
          return;
        }
        if (typeof event.seq === "number") {
          lastSeq = Math.max(lastSeq, event.seq);
        }
        if (event.type === "job") {
          const summary = event.payload.job as JobDetail;
          setJob((prev) => (prev ? { ...prev, ...summary } : prev));
          if (summary?.status && !isTerminalStatus(summary.status)) observedActive = true;
          if (summary?.status && isTerminalStatus(summary.status)) {
            // Confirma no servidor antes de encerrar: um evento terminal
            // antigo não pode congelar a tela de um job ativo.
            api<JobDetail>(`/api/jobs/${jobId}`)
              .then((full) => {
                if (disposed) return;
                if (typeof full.last_event_seq === "number") {
                  lastSeq = Math.max(lastSeq, full.last_event_seq);
                }
                setJob(full);
                if (isTerminalStatus(full.status)) {
                  finish(full);
                } else {
                  observedActive = true;
                  if (pollId == null) {
                    pollId = window.setInterval(() => {
                      if (!disposed) void refresh();
                    }, 4000);
                  }
                }
              })
              .catch(() => {});
          }
          return;
        }
        if (event.type === "item") {
          const item = event.payload.item as JobDetail["items"][number];
          const summary = event.payload.job as JobDetail;
          setJob((prev) => {
            if (!prev) return prev;
            const exists = prev.items.some((it) => it.id === item.id);
            const items = exists
              ? prev.items.map((it) => (it.id === item.id ? { ...it, ...item } : it))
              : [...prev.items, item];
            return { ...prev, ...summary, items };
          });
          return;
        }
        if (event.type === "log") {
          const payload = event.payload as { level: string; message: string };
          const key = logKey(event.created_at, payload.message);
          if (seenLogs.has(key)) return;
          seenLogs.add(key);
          const log: JobLog = {
            ts: event.created_at,
            level: payload.level,
            message: payload.message,
            item_id: (event.payload.item_id as number | null) ?? null,
          };
          setJob((prev) =>
            prev ? { ...prev, logs: [...prev.logs, log].slice(-600) } : prev
          );
        }
      };
      es.onerror = () => {
        // o EventSource reconecta sozinho; o polling cobre lacunas
      };
    };

    const refresh = async () => {
      try {
        const full = await api<JobDetail>(`/api/jobs/${jobId}`);
        if (disposed) return;
        if (typeof full.last_event_seq === "number") {
          lastSeq = Math.max(lastSeq, full.last_event_seq);
        }
        setJob(full);
        setError(null);
        if (terminalHandled !== full.id) {
          seenLogs.clear();
          for (const log of full.logs) seenLogs.add(logKey(log.ts, log.message));
        }
        if (isTerminalStatus(full.status)) {
          finish(full);
        } else if (!disposed) {
          observedActive = true;
          connect(lastSeq);
          if (pollId == null) {
            pollId = window.setInterval(() => {
              if (!disposed) void refresh();
            }, 4000);
          }
        }
      } catch (err) {
        if (!disposed) {
          setError(err instanceof Error ? err.message : "Erro ao carregar job.");
        }
      }
    };

    refresh().finally(() => {
      if (!disposed) setLoading(false);
    });

    return () => {
      disposed = true;
      closeStreams();
    };
  }, [jobId, streamKey]);

  return { job, loading, error };
}
