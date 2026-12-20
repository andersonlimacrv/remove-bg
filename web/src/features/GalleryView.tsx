import { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Archive,
  Download,
  Eraser,
  Eye,
  ImageIcon,
  Images,
  Loader2,
  Minimize2,
  PenTool,
  RefreshCw,
  Trash2,
  UserRound,
} from "lucide-react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Skeleton } from "@/components/ui/progress";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api } from "@/lib/api";
import { formatKB } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { GalleryFile, GalleryFocus, GalleryResponse } from "@/types";

interface Props {
  dataVersion: number;
  focus?: GalleryFocus | null;
  onFocusConsumed?: () => void;
  onOpenJob?: (jobId: number, itemId: number | null) => void;
}

const CATEGORIES = [
  { id: "no-bg", label: "Sem fundo", icon: Eraser },
  { id: "compressed", label: "Comprimidos", icon: Minimize2 },
  { id: "avatars", label: "Avatares", icon: UserRound },
  { id: "vectorized", label: "Vetorizados", icon: PenTool },
  { id: "originals", label: "Originais", icon: Archive },
] as const;

export function GalleryView({
  dataVersion,
  focus = null,
  onFocusConsumed,
  onOpenJob,
}: Props) {
  const [category, setCategory] = useState<string>(focus?.category ?? "no-bg");
  const [date, setDate] = useState<string>(focus?.date ?? "");
  const [data, setData] = useState<GalleryResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [preview, setPreview] = useState<GalleryFile | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<GalleryFile | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [highlightName, setHighlightName] = useState<string | null>(null);
  const handledFocusRef = useRef<number | null>(null);
  const focusTimersRef = useRef<number[]>([]);
  const cardRefs = useRef<Map<string, HTMLDivElement>>(new Map());

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ category });
      if (date) params.set("date", date);
      const response = await api<GalleryResponse>(`/api/files?${params.toString()}`);
      setData(response);
    } catch {
      setData({ category, dates: [], date: null, files: [] });
    } finally {
      setLoading(false);
    }
  }, [category, date]);

  useEffect(() => {
    void load();
  }, [load, dataVersion]);

  // foco vindo da página Atividade: abre a categoria/data corretas
  useEffect(() => {
    if (!focus) return;
    setCategory(focus.category);
    setDate(focus.date);
    setHighlightName(null);
  }, [focus]);

  useEffect(() => {
    return () => {
      for (const timer of focusTimersRef.current) window.clearTimeout(timer);
      focusTimersRef.current = [];
    };
  }, []);

  // depois do carregamento, destaca/rola até o arquivo e abre o preview
  useEffect(() => {
    if (!focus || loading || !data) return;
    if (handledFocusRef.current === focus.token) return;
    if (data.category !== focus.category) return;
    if ((data.date ?? "") !== focus.date) return;
    handledFocusRef.current = focus.token;
    const target = data.files.find((file) => file.name === focus.name);
    if (!target) {
      toast.info("Arquivo não encontrado nos resultados — ele pode ter sido excluído.");
      onFocusConsumed?.();
      return;
    }
    setHighlightName(target.name);
    const scrollTimer = window.setTimeout(() => {
      const key = `${target.category}/${target.date}/${target.name}`;
      cardRefs.current.get(key)?.scrollIntoView({ behavior: "smooth", block: "center" });
      setPreview(target);
    }, 180);
    const clearTimer = window.setTimeout(() => {
      setHighlightName((cur) => (cur === target.name ? null : cur));
    }, 3600);
    focusTimersRef.current.push(scrollTimer, clearTimer);
    onFocusConsumed?.();
  }, [focus, loading, data, onFocusConsumed]);

  const categoryLabel = (id: string) =>
    CATEGORIES.find((c) => c.id === id)?.label ?? id;

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await api<{ deleted: string }>(
        `/api/files/${deleteTarget.category}/${deleteTarget.date}/${encodeURIComponent(deleteTarget.name)}`,
        { method: "DELETE" }
      );
      toast.success(`${deleteTarget.name} excluído permanentemente.`);
      if (preview?.url === deleteTarget.url) setPreview(null);
      setDeleteTarget(null);
      await load();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Não foi possível excluir o arquivo.");
    } finally {
      setDeleting(false);
    }
  };

  const files = data?.files ?? [];
  const activeDate = data?.date ?? "";

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-1">
        <h1 className="flex items-center gap-2 text-xl font-semibold tracking-tight">
          <Images className="size-5 text-primary" />
          Resultados
        </h1>
        <p className="text-sm text-muted-foreground">
          Tudo o que foi gerado fica organizado por categoria e data em <code>app/</code>,
          igual ao CLI.
        </p>
      </div>

      <Card>
        <CardHeader>
          <div className="flex flex-col gap-3 lg:flex-row lg:items-start lg:justify-between">
            <div>
              <CardTitle className="flex items-center gap-2 text-base">
                <ImageIcon className="size-4 text-muted-foreground" />
                Galeria
                {!loading && (
                  <Badge variant="secondary">{files.length} arquivo(s)</Badge>
                )}
              </CardTitle>
              <CardDescription>
                Pré-visualize, baixe, exclua ou abra a atividade que gerou cada arquivo. SVGs
                são servidos com sandbox por segurança.
              </CardDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Select
                value={activeDate || "none"}
                onValueChange={(value) => setDate(value === "none" ? "" : value)}
                disabled={!(data?.dates?.length)}
              >
                <SelectTrigger className="w-[190px]">
                  <SelectValue placeholder="Selecione a data" />
                </SelectTrigger>
                <SelectContent>
                  {(data?.dates ?? []).length === 0 ? (
                    <SelectItem value="none">Sem datas</SelectItem>
                  ) : (
                    <>
                      <SelectItem value="none">Mais recente</SelectItem>
                      {(data?.dates ?? []).map((d) => (
                        <SelectItem key={d} value={d}>
                          {d}
                        </SelectItem>
                      ))}
                    </>
                  )}
                </SelectContent>
              </Select>
              <Button
                variant="outline"
                size="icon"
                onClick={() => void load()}
                title="Atualizar galeria"
                aria-label="Atualizar galeria"
              >
                <RefreshCw className={cn(loading && "animate-spin")} />
              </Button>
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <Tabs
            value={category}
            onValueChange={(value) => {
              setCategory(value);
              setDate("");
            }}
          >
            <TabsList className="grid h-auto w-full grid-cols-2 gap-1 p-1 sm:grid-cols-3 lg:grid-cols-5">
              {CATEGORIES.map((item) => {
                const Icon = item.icon;
                return (
                  <TabsTrigger key={item.id} value={item.id} className="h-8 gap-1.5 text-xs sm:text-sm">
                    <Icon className="size-3.5" />
                    {item.label}
                  </TabsTrigger>
                );
              })}
            </TabsList>
          </Tabs>

          {loading ? (
            <div className="grid grid-cols-1 gap-3 min-[420px]:grid-cols-2 sm:grid-cols-3 lg:grid-cols-4">
              {Array.from({ length: 4 }).map((_, i) => (
                <Skeleton key={i} className="aspect-[4/5] w-full rounded-xl" />
              ))}
            </div>
          ) : files.length === 0 ? (
            <div className="flex flex-col items-center gap-2 rounded-xl border border-dashed py-16 text-center">
              <Images className="size-8 text-muted-foreground" />
              <p className="text-sm font-medium">Nenhum resultado nesta categoria</p>
              <p className="max-w-sm text-xs text-muted-foreground">
                Execute uma ferramenta no Estúdio para gerar arquivos aqui.
              </p>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-3 min-[420px]:grid-cols-2 sm:grid-cols-3 lg:grid-cols-4">
              {files.map((file) => (
                <div
                  key={`${file.date}-${file.name}`}
                  ref={(el) => {
                    const key = `${file.category}/${file.date}/${file.name}`;
                    if (el) cardRefs.current.set(key, el);
                    else cardRefs.current.delete(key);
                  }}
                  data-file-name={file.name}
                  className={cn(
                    "group flex flex-col overflow-hidden rounded-xl border bg-background/40 transition-all duration-500 hover:border-primary/40",
                    highlightName === file.name &&
                      "border-primary shadow-lg ring-2 ring-primary/60"
                  )}
                >
                  <button
                    type="button"
                    onClick={() => setPreview(file)}
                    className={cn(
                      "relative flex aspect-[4/3] items-center justify-center overflow-hidden p-3",
                      file.name.endsWith(".svg") ? "bg-background" : "checkerboard-sm"
                    )}
                    title="Ver pré-visualização"
                  >
                    <img
                      src={file.url}
                      alt={file.name}
                      loading="lazy"
                      className="max-h-full max-w-full object-contain drop-shadow-sm"
                    />
                    <span className="absolute top-2 right-2 flex size-7 items-center justify-center rounded-md bg-black/45 text-white opacity-0 transition-opacity group-hover:opacity-100">
                      <Eye className="size-3.5" />
                    </span>
                  </button>
                  <div className="flex flex-1 flex-col gap-1 border-t p-2.5">
                    <div className="truncate text-xs font-medium" title={file.name}>
                      {file.name}
                    </div>
                    <div className="text-[11px] text-muted-foreground">
                      {file.width && file.height ? `${file.width}×${file.height} · ` : ""}
                      {formatKB(file.size_kb)} · {file.date}
                    </div>
                    <div className="mt-1 flex items-center gap-1.5">
                      <Button
                        asChild
                        size="sm"
                        variant="secondary"
                        className="h-7 min-w-0 flex-1 gap-1 px-2 text-[11px]"
                      >
                        <a href={file.download_url} download>
                          <Download className="size-3" /> Baixar
                        </a>
                      </Button>
                      {file.job_id != null && onOpenJob && (
                        <Button
                          size="icon-sm"
                          variant="ghost"
                          className="size-6 text-primary hover:bg-primary/10 hover:text-primary sm:size-7"
                          onClick={() => onOpenJob(file.job_id!, file.item_id ?? null)}
                          title={`Ver atividade (Job #${file.job_id})`}
                          aria-label={`Ver atividade de ${file.name}`}
                        >
                          <Activity className="size-3.5" />
                        </Button>
                      )}
                      <Button
                        size="icon-sm"
                        variant="ghost"
                        className="size-6 text-destructive hover:bg-destructive/10 hover:text-destructive sm:size-7"
                        onClick={() => setDeleteTarget(file)}
                        title="Excluir arquivo"
                        aria-label={`Excluir ${file.name}`}
                      >
                        <Trash2 className="size-3.5" />
                      </Button>
                      <Button
                        size="icon-sm"
                        variant="ghost"
                        className="size-6 sm:size-7"
                        onClick={() => setPreview(file)}
                        title="Pré-visualizar"
                        aria-label={`Pré-visualizar ${file.name}`}
                      >
                        <Eye className="size-3.5" />
                      </Button>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <Dialog open={preview !== null} onOpenChange={(open) => !open && setPreview(null)}>
        <DialogContent className="sm:max-w-3xl">
          {preview && (
            <>
              <DialogHeader>
                <DialogTitle className="truncate pr-6">{preview.name}</DialogTitle>
                <DialogDescription>
                  {preview.category} · {preview.date} · {formatKB(preview.size_kb)}
                  {preview.width && preview.height
                    ? ` · ${preview.width}×${preview.height}`
                    : ""}
                  {preview.job_id != null ? ` · Job #${preview.job_id}` : ""}
                </DialogDescription>
              </DialogHeader>
              <div
                className={cn(
                  "flex max-h-[65dvh] items-center justify-center overflow-auto rounded-lg border p-4",
                  preview.name.endsWith(".svg") ? "bg-background" : "checkerboard"
                )}
              >
                <img
                  src={preview.url}
                  alt={preview.name}
                  className="max-h-[58dvh] max-w-full object-contain"
                />
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  {preview.job_id != null && onOpenJob && (
                    <Button
                      variant="outline"
                      onClick={() => {
                        const jobId = preview.job_id!;
                        const itemId = preview.item_id ?? null;
                        setPreview(null);
                        onOpenJob(jobId, itemId);
                      }}
                    >
                      <Activity /> Ver atividade
                    </Button>
                  )}
                  <Button
                    variant="outline"
                    className="text-destructive hover:bg-destructive/10 hover:text-destructive"
                    onClick={() => {
                      setDeleteTarget(preview);
                      setPreview(null);
                    }}
                  >
                    <Trash2 /> Excluir arquivo
                  </Button>
                </div>
                <Button asChild>
                  <a href={preview.download_url} download>
                    <Download /> Baixar arquivo
                  </a>
                </Button>
              </div>
            </>
          )}
        </DialogContent>
      </Dialog>

      <Dialog
        open={deleteTarget !== null}
        onOpenChange={(open) => {
          if (!open && !deleting) setDeleteTarget(null);
        }}
      >
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle className="flex items-center gap-2">
              <span className="flex size-8 shrink-0 items-center justify-center rounded-full bg-destructive/15 text-destructive">
                <AlertTriangle className="size-4" />
              </span>
              Excluir arquivo permanentemente?
            </DialogTitle>
            <DialogDescription>
              O arquivo será removido do disco e não poderá ser recuperado. Outros arquivos
              e jobs não são afetados.
            </DialogDescription>
          </DialogHeader>
          {deleteTarget && (
            <div className="space-y-1.5 rounded-lg border bg-muted/30 p-3">
              <div className="text-sm font-medium break-all">{deleteTarget.name}</div>
              <div className="text-xs text-muted-foreground">
                {categoryLabel(deleteTarget.category)} · {deleteTarget.date} ·{" "}
                {formatKB(deleteTarget.size_kb)}
              </div>
              <div className="font-mono text-[11px] break-all text-muted-foreground">
                app/{deleteTarget.category}/{deleteTarget.date}/{deleteTarget.name}
              </div>
            </div>
          )}
          <DialogFooter className="gap-2 sm:gap-2">
            <Button
              variant="ghost"
              onClick={() => setDeleteTarget(null)}
              disabled={deleting}
            >
              Cancelar
            </Button>
            <Button
              variant="destructive"
              onClick={() => void confirmDelete()}
              disabled={deleting}
            >
              {deleting ? <Loader2 className="animate-spin" /> : <Trash2 />}
              {deleting ? "Excluindo…" : "Excluir permanentemente"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
