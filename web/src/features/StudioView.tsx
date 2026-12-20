import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Check,
  ChevronDown,
  Eraser,
  ImageIcon,
  Info,
  Loader2,
  Minimize2,
  PenTool,
  Play,
  RefreshCw,
  ScanSearch,
  Sparkles,
  Trash2,
  UploadCloud,
  UserRound,
  X,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { toast } from "sonner";

import { CollapsibleContent } from "@/components/CollapsibleContent";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Slider } from "@/components/ui/slider";
import { Switch } from "@/components/ui/switch";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  api,
  postJson,
  uploadFilesWithProgress,
} from "@/lib/api";
import { formatKB } from "@/lib/format";
import type { Recommendation } from "@/lib/recommend";
import { cn } from "@/lib/utils";
import { AnalyzePanel } from "@/features/AnalyzePanel";
import type {
  AnalyzeResult,
  InboxFile,
  JobDetail,
  Settings,
  Tool,
} from "@/types";

interface Props {
  settings: Settings;
  dataVersion: number;
  onJobCreated: (job: JobDetail) => void;
}

const TOOL_ICONS: Record<Tool, typeof Eraser> = {
  remove_bg: Eraser,
  compress: Minimize2,
  avatar: UserRound,
  vectorize: PenTool,
};

function OptionalNumber({
  label,
  value,
  onChange,
  placeholder,
  min,
  max,
  step,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  min?: number;
  max?: number;
  step?: number;
}) {
  return (
    <div className="space-y-1.5">
      <Label className="text-xs text-muted-foreground">{label}</Label>
      <Input
        type="number"
        inputMode="numeric"
        value={value}
        min={min}
        max={max}
        step={step}
        placeholder={placeholder}
        onChange={(e) => onChange(e.target.value)}
        className="h-8"
      />
    </div>
  );
}

function SwitchRow({
  label,
  description,
  checked,
  onCheckedChange,
  disabled,
}: {
  label: string;
  description?: string;
  checked: boolean;
  onCheckedChange: (value: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <div
      className={cn(
        "flex items-start justify-between gap-3 rounded-lg border bg-background/40 px-3 py-2.5",
        disabled && "opacity-60"
      )}
    >
      <div className="space-y-0.5">
        <div className="text-sm font-medium">{label}</div>
        {description && <div className="text-xs text-muted-foreground">{description}</div>}
      </div>
      <Switch
        checked={checked}
        onCheckedChange={onCheckedChange}
        disabled={disabled}
        aria-label={label}
      />
    </div>
  );
}

export function StudioView({ settings, dataVersion, onJobCreated }: Props) {
  const [files, setFiles] = useState<InboxFile[]>([]);
  const [loadingInbox, setLoadingInbox] = useState(true);
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [uploading, setUploading] = useState(false);
  const [uploadPercent, setUploadPercent] = useState(0);
  const [dragOver, setDragOver] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const dragCounter = useRef(0);

  const [analyzing, setAnalyzing] = useState(false);
  const [analyzeResults, setAnalyzeResults] = useState<AnalyzeResult[] | null>(null);
  const [analyzeOpen, setAnalyzeOpen] = useState(false);
  const [analyzeTargets, setAnalyzeTargets] = useState<string[]>([]);
  const analyzeRef = useRef<HTMLDivElement>(null);
  const toolRef = useRef<HTMLDivElement>(null);

  const [tool, setTool] = useState<Tool>("remove_bg");
  const [submitting, setSubmitting] = useState(false);

  // remove_bg
  const [bgType, setBgType] = useState<"auto" | "ai" | "color">("auto");
  const [colorChoice, setColorChoice] = useState<"auto" | "white" | "black" | "custom">("auto");
  const [customColor, setCustomColor] = useState("#ffffff");
  const [tolerance, setTolerance] = useState(15);
  // compress
  const [quality, setQuality] = useState(80);
  const [format, setFormat] = useState<"auto" | "webp" | "jpg" | "png">("auto");
  const [keepFormat, setKeepFormat] = useState(false);
  const [lossless, setLossless] = useState(false);
  // avatar
  const [maxSize, setMaxSize] = useState(1000);
  const [avatarKeepFormat, setAvatarKeepFormat] = useState(false);
  // vectorize
  const [vMode, setVMode] = useState<"outline" | "centerline">("outline");
  const [colormode, setColormode] = useState<"color" | "binary">("color");
  const [preset, setPreset] = useState<"excellent" | "standard" | "draft">("excellent");
  const [hierarchical, setHierarchical] = useState<"stacked" | "cutout">("stacked");
  const [upscale, setUpscale] = useState(1);
  const [advanced, setAdvanced] = useState(false);
  const [filterSpeckle, setFilterSpeckle] = useState("");
  const [colorPrecision, setColorPrecision] = useState("");
  const [cornerThreshold, setCornerThreshold] = useState("");
  const [lengthThreshold, setLengthThreshold] = useState("");
  const [pathPrecision, setPathPrecision] = useState("");
  const [threshold, setThreshold] = useState("");
  const [invert, setInvert] = useState(false);
  const [strokeWidth, setStrokeWidth] = useState(3);
  // shared
  const [keepInInbox, setKeepInInbox] = useState(settings.keep_in_inbox);

  useEffect(() => {
    setKeepInInbox(settings.keep_in_inbox);
  }, [settings.keep_in_inbox]);

  const loadInbox = useCallback(async () => {
    try {
      const data = await api<{ files: InboxFile[] }>("/api/inbox");
      setFiles(data.files);
      setSelected((prev) => {
        const names = new Set(data.files.map((f) => f.name));
        const next = new Set<string>();
        for (const name of prev) if (names.has(name)) next.add(name);
        return next;
      });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Erro ao carregar a inbox.");
    } finally {
      setLoadingInbox(false);
    }
  }, []);

  useEffect(() => {
    void loadInbox();
  }, [loadInbox, dataVersion]);

  const handleUpload = useCallback(
    async (list: FileList | File[]) => {
      const incoming = Array.from(list);
      if (incoming.length === 0) return;
      setUploading(true);
      setUploadPercent(0);
      try {
        const result = await uploadFilesWithProgress(incoming, setUploadPercent);
        if (result.uploaded.length > 0) {
          toast.success(
            `${result.uploaded.length} arquivo(s) enviado(s) para a inbox.`
          );
          setSelected((prev) => {
            const next = new Set(prev);
            for (const item of result.uploaded) next.add(item.name);
            return next;
          });
        }
        for (const error of result.errors) {
          toast.error(`${error.name}: ${error.error}`);
        }
        await loadInbox();
      } catch (err) {
        toast.error(err instanceof Error ? err.message : "Falha no upload.");
      } finally {
        setUploading(false);
        setUploadPercent(0);
        if (inputRef.current) inputRef.current.value = "";
      }
    },
    [loadInbox]
  );

  const toggleSelected = (name: string) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(name)) next.delete(name);
      else next.add(name);
      return next;
    });
  };

  const selectAll = () => setSelected(new Set(files.map((f) => f.name)));
  const clearSelection = () => setSelected(new Set());
  const allSelected = files.length > 0 && selected.size === files.length;
  const targetFiles = selected.size > 0 ? [...selected] : null;

  const handleDelete = async (name: string) => {
    try {
      await api(`/api/inbox/${encodeURIComponent(name)}`, { method: "DELETE" });
      setFiles((prev) => prev.filter((f) => f.name !== name));
      setSelected((prev) => {
        const next = new Set(prev);
        next.delete(name);
        return next;
      });
      toast.success(`${name} removido da inbox.`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Erro ao remover arquivo.");
    }
  };

  const handleAnalyze = async () => {
    if (files.length === 0) {
      toast.error("Envie imagens para a inbox primeiro.");
      return;
    }
    const names =
      selected.size > 0 ? [...selected] : files.map((f) => f.name);
    setAnalyzeOpen(true);
    setAnalyzing(true);
    setAnalyzeResults(null);
    setAnalyzeTargets(names);
    requestAnimationFrame(() => {
      window.setTimeout(
        () =>
          analyzeRef.current?.scrollIntoView({
            behavior: "smooth",
            block: "start",
          }),
        60
      );
    });
    try {
      const [{ results }] = await Promise.all([
        postJson<{ results: AnalyzeResult[] }>("/api/analyze", {
          files: targetFiles,
        }),
        // mantém o scanner visível por tempo suficiente para ser percebido
        new Promise((resolve) => window.setTimeout(resolve, 1400)),
      ]);
      setAnalyzeResults(results);
    } catch (err) {
      setAnalyzeOpen(false);
      toast.error(err instanceof Error ? err.message : "Erro ao analisar imagens.");
    } finally {
      setAnalyzing(false);
    }
  };

  const applyRecommendation = (name: string, rec: Recommendation) => {
    const p = rec.params;
    setSelected(new Set([name]));
    setTool(rec.tool);
    if (rec.tool === "remove_bg") {
      setBgType((p.type as "auto" | "ai" | "color") ?? "auto");
      const color = String(p.color ?? "auto");
      if (color === "auto" || color === "white" || color === "black") {
        setColorChoice(color);
      } else {
        setColorChoice("custom");
        setCustomColor(color);
      }
      setTolerance(Number(p.tolerance ?? 15));
    } else if (rec.tool === "compress") {
      setQuality(Number(p.quality ?? 80));
      setKeepFormat(Boolean(p.keep_format));
      setFormat(
        p.format === "webp" || p.format === "jpg" || p.format === "png"
          ? p.format
          : "auto"
      );
      setLossless(Boolean(p.lossless));
    } else if (rec.tool === "avatar") {
      setMaxSize(Number(p.max_size ?? 1000));
      setAvatarKeepFormat(Boolean(p.keep_format));
    } else if (rec.tool === "vectorize") {
      if (p.mode === "centerline") {
        setVMode("centerline");
        setThreshold(p.threshold == null ? "" : String(p.threshold));
        setInvert(Boolean(p.invert));
        setStrokeWidth(Number(p.stroke_width ?? 3));
      } else {
        setVMode("outline");
        setColormode(p.colormode === "binary" ? "binary" : "color");
        setPreset(
          p.preset === "standard" || p.preset === "draft" ? p.preset : "excellent"
        );
        setHierarchical(p.hierarchical === "cutout" ? "cutout" : "stacked");
        setUpscale(Number(p.upscale ?? 1));
        setFilterSpeckle("");
        setColorPrecision("");
        setCornerThreshold("");
        setLengthThreshold("");
        setPathPrecision("");
        setAdvanced(false);
      }
    }
    setAnalyzeOpen(false);
    toast.success(`Recomendação aplicada a ${name}: ${rec.title}`);
    window.setTimeout(
      () =>
        toolRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }),
      80
    );
  };

  const buildParams = (): Record<string, unknown> => {
    if (tool === "remove_bg") {
      const color =
        bgType === "color"
          ? colorChoice === "custom"
            ? customColor
            : colorChoice
          : "auto";
      return { type: bgType, color, tolerance };
    }
    if (tool === "compress") {
      return {
        quality,
        format: keepFormat ? "auto" : format,
        keep_format: keepFormat,
        lossless,
      };
    }
    if (tool === "avatar") {
      return { max_size: maxSize, keep_format: avatarKeepFormat };
    }
    if (vMode === "centerline") {
      const cleaned: Record<string, unknown> = {
        mode: "centerline",
        invert,
        stroke_width: strokeWidth,
      };
      if (threshold.trim() !== "" && !Number.isNaN(Number(threshold))) {
        cleaned.threshold = Number(threshold);
      }
      return cleaned;
    }
    const params: Record<string, unknown> = {
      mode: "outline",
      colormode,
      hierarchical,
      preset,
      upscale,
    };
    const optional: Array<[string, string]> = [
      ["filter_speckle", filterSpeckle],
      ["color_precision", colorPrecision],
      ["corner_threshold", cornerThreshold],
      ["length_threshold", lengthThreshold],
      ["path_precision", pathPrecision],
    ];
    for (const [key, raw] of optional) {
      if (raw.trim() !== "" && !Number.isNaN(Number(raw))) {
        params[key] = Number(raw);
      }
    }
    return params;
  };

  const handleSubmit = async () => {
    if (files.length === 0) {
      toast.error("A inbox está vazia. Envie imagens primeiro.");
      return;
    }
    setSubmitting(true);
    try {
      const job = await postJson<JobDetail>("/api/jobs", {
        tool,
        params: buildParams(),
        files: targetFiles,
        keep_in_inbox: keepInInbox,
      });
      toast.success(`Job #${job.id} iniciado — acompanhe ao vivo.`);
      clearSelection();
      setAnalyzeOpen(false);
      setAnalyzeResults(null);
      onJobCreated(job);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Não foi possível iniciar o job.");
    } finally {
      setSubmitting(false);
    }
  };

  const selectionLabel = useMemo(() => {
    if (files.length === 0) return "nenhum arquivo na inbox";
    if (selected.size === 0) return `todos os ${files.length} arquivos da inbox`;
    return `${selected.size} de ${files.length} arquivo(s) selecionado(s)`;
  }, [files.length, selected.size]);

  const dropHandlers = {
    onDragEnter: (e: React.DragEvent) => {
      e.preventDefault();
      dragCounter.current += 1;
      setDragOver(true);
    },
    onDragOver: (e: React.DragEvent) => {
      e.preventDefault();
      e.dataTransfer.dropEffect = "copy";
    },
    onDragLeave: (e: React.DragEvent) => {
      e.preventDefault();
      dragCounter.current = Math.max(0, dragCounter.current - 1);
      if (dragCounter.current === 0) setDragOver(false);
    },
    onDrop: (e: React.DragEvent) => {
      e.preventDefault();
      dragCounter.current = 0;
      setDragOver(false);
      if (e.dataTransfer.files?.length) void handleUpload(e.dataTransfer.files);
    },
  };

  return (
    <div className="space-y-5">
      <input
        ref={inputRef}
        type="file"
        multiple
        accept=".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp"
        className="hidden"
        onChange={(e) => {
          if (e.target.files?.length) void handleUpload(e.target.files);
        }}
      />

      {/* --------------------------------------------------------------- Inbox */}
      <Card>
        <CardHeader>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
            <div>
              <CardTitle className="flex items-center gap-2 text-base">
                <ImageIcon className="size-4 text-primary" />
                Inbox
                {files.length > 0 && (
                  <Badge variant="secondary">{files.length} arquivo(s)</Badge>
                )}
              </CardTitle>
              <CardDescription>
                Envie imagens ou use as que já estão em <code>app/images/</code>. Sem seleção,
                a ferramenta processa todos os arquivos.
              </CardDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={handleAnalyze}
                disabled={analyzing || files.length === 0}
              >
                {analyzing ? <Loader2 className="animate-spin" /> : <ScanSearch />}
                Analisar
              </Button>
              <Button
                variant="ghost"
                size="icon-sm"
                onClick={() => void loadInbox()}
                title="Atualizar inbox"
                aria-label="Atualizar inbox"
              >
                <RefreshCw className={cn(loadingInbox && "animate-spin")} />
              </Button>
            </div>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {files.length === 0 && !loadingInbox ? (
            <button
              type="button"
              onClick={() => inputRef.current?.click()}
              {...dropHandlers}
              className={cn(
                "flex w-full flex-col items-center justify-center gap-2 rounded-xl border-2 border-dashed px-4 py-12 text-center transition-colors",
                dragOver
                  ? "border-primary bg-primary/10"
                  : "border-border bg-background/40 hover:border-primary/50 hover:bg-accent/30"
              )}
            >
              <UploadCloud className="size-9 text-muted-foreground" />
              <span className="text-sm font-medium">
                {uploading ? `Enviando… ${uploadPercent}%` : "Arraste imagens aqui ou clique para enviar"}
              </span>
              <span className="text-xs text-muted-foreground">
                PNG, JPG/JPEG ou WebP · até {50} MB por arquivo
              </span>
            </button>
          ) : (
            <>
              <div
                {...dropHandlers}
                onClick={() => !uploading && inputRef.current?.click()}
                role="button"
                tabIndex={0}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") inputRef.current?.click();
                }}
                className={cn(
                  "flex cursor-pointer flex-col gap-2 rounded-lg border border-dashed px-3 py-2.5 transition-colors sm:flex-row sm:items-center sm:justify-between",
                  dragOver
                    ? "border-primary bg-primary/10"
                    : "border-border bg-background/30 hover:border-primary/40 hover:bg-accent/20"
                )}
              >
                <div className="flex items-center gap-2 text-sm">
                  {uploading ? (
                    <Loader2 className="size-4 animate-spin text-primary" />
                  ) : (
                    <UploadCloud className="size-4 text-muted-foreground" />
                  )}
                  <span>
                    {uploading
                      ? `Enviando arquivos… ${uploadPercent}%`
                      : "Arraste mais imagens aqui ou clique para enviar"}
                  </span>
                </div>
                <div className="flex items-center gap-2 text-xs text-muted-foreground">
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={(e) => {
                      e.stopPropagation();
                      allSelected ? clearSelection() : selectAll();
                    }}
                  >
                    {allSelected ? "Limpar seleção" : "Selecionar todos"}
                  </Button>
                </div>
              </div>
              {uploading && <Progress value={uploadPercent} className="h-1.5" />}

              <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-5">
                {files.map((file) => {
                  const isSelected = selected.has(file.name);
                  return (
                    <div
                      key={file.name}
                      role="checkbox"
                      aria-checked={isSelected}
                      tabIndex={0}
                      onClick={() => toggleSelected(file.name)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" || e.key === " ") {
                          e.preventDefault();
                          toggleSelected(file.name);
                        }
                      }}
                      className={cn(
                        "group relative cursor-pointer overflow-hidden rounded-lg border bg-background/40 transition-all",
                        isSelected
                          ? "border-primary ring-2 ring-primary/40"
                          : "border-border hover:border-primary/40"
                      )}
                    >
                      <div className="checkerboard-sm flex aspect-[4/3] items-center justify-center overflow-hidden p-2">
                        <img
                          src={file.url}
                          alt={file.name}
                          loading="lazy"
                          className="max-h-full max-w-full object-contain drop-shadow-sm"
                        />
                      </div>
                      <div className="space-y-0.5 border-t bg-card/80 p-2">
                        <div className="truncate text-xs font-medium" title={file.name}>
                          {file.name}
                        </div>
                        <div className="text-[11px] text-muted-foreground">
                          {file.width && file.height ? `${file.width}×${file.height} · ` : ""}
                          {formatKB(file.size_kb)}
                        </div>
                      </div>
                      <span
                        className={cn(
                          "absolute top-2 left-2 flex size-5 items-center justify-center rounded-full border transition-all",
                          isSelected
                            ? "border-primary bg-primary text-primary-foreground"
                            : "border-white/60 bg-black/30 text-transparent opacity-80 group-hover:opacity-100"
                        )}
                      >
                        <Check className="size-3" />
                      </span>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          void handleDelete(file.name);
                        }}
                        className="absolute top-1.5 right-1.5 flex size-6 items-center justify-center rounded-md bg-black/45 text-white opacity-80 transition hover:bg-destructive hover:opacity-100"
                        title="Remover da inbox"
                        aria-label={`Remover ${file.name}`}
                      >
                        <X className="size-3.5" />
                      </button>
                    </div>
                  );
                })}
              </div>
            </>
          )}
        </CardContent>
      </Card>

      <AnimatePresence initial={false}>
        {analyzeOpen && (
          <motion.div
            ref={analyzeRef}
            key="analyze-panel"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{
              height: { duration: 0.36, ease: [0.22, 1, 0.36, 1] },
              opacity: { duration: 0.24, ease: "easeOut" },
            }}
            className="overflow-hidden"
          >
            <motion.div
              initial={{ y: -12, scaleY: 0.92, opacity: 0.45 }}
              animate={{ y: 0, scaleY: 1, opacity: 1 }}
              exit={{ y: -8, scaleY: 0.95, opacity: 0 }}
              transition={{ duration: 0.32, ease: [0.22, 1, 0.36, 1] }}
              className="origin-top"
            >
              <AnalyzePanel
                files={files}
                targetNames={analyzeTargets}
                results={analyzeResults}
                analyzing={analyzing}
                onClose={() => setAnalyzeOpen(false)}
                onApply={applyRecommendation}
              />
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* ----------------------------------------------------------- Ferramentas */}
      <div ref={toolRef} className="scroll-mt-20">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Sparkles className="size-4 text-primary" />
            Ferramenta
          </CardTitle>
          <CardDescription>
            Escolha o que fazer com <strong>{selectionLabel}</strong>. Os originais são
            arquivados em <code>originals/AAAA-MM-DD/</code> e as saídas ficam organizadas por
            data.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <Tabs value={tool} onValueChange={(value) => setTool(value as Tool)}>
            <TabsList className="grid h-auto w-full grid-cols-2 gap-1 p-1 sm:grid-cols-4">
              {(Object.keys(TOOL_ICONS) as Tool[]).map((key) => {
                const Icon = TOOL_ICONS[key];
                const labels: Record<Tool, string> = {
                  remove_bg: "Remover fundo",
                  compress: "Comprimir",
                  avatar: "Avatar",
                  vectorize: "Vetorizar",
                };
                return (
                  <TabsTrigger key={key} value={key} className="h-8 gap-1.5 px-2 text-xs sm:text-sm">
                    <Icon className="size-3.5" />
                    {labels[key]}
                  </TabsTrigger>
                );
              })}
            </TabsList>

            <TabsContent value="remove_bg" className="mt-4 space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label>Estratégia</Label>
                  <Select value={bgType} onValueChange={(v) => setBgType(v as typeof bgType)}>
                    <SelectTrigger className="w-full">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="auto">Automático (auto)</SelectItem>
                      <SelectItem value="ai">IA — rembg (ai)</SelectItem>
                      <SelectItem value="color">Por cor sólida (color)</SelectItem>
                    </SelectContent>
                  </Select>
                  <p className="text-xs text-muted-foreground">
                    {bgType === "auto"
                      ? "Fundo claro/sólido → cor; fundo complexo → IA (rembg)."
                      : bgType === "ai"
                        ? "Melhor para fotos, pessoas e fundos complexos."
                        : "Remove pixels próximos da cor-alvo em toda a imagem."}
                  </p>
                </div>

                <div className="space-y-1.5">
                  <Label>Tolerância de cor: {tolerance}</Label>
                  <Slider
                    value={[tolerance]}
                    min={0}
                    max={80}
                    step={1}
                    onValueChange={(v) => setTolerance(v[0] ?? 15)}
                  />
                  <p className="text-xs text-muted-foreground">
                    Vale para estratégia por cor (inclusive quando o modo automático escolhe cor).
                  </p>
                </div>

                {bgType === "color" && (
                  <div className="space-y-1.5 sm:col-span-2">
                    <Label>Cor do fundo</Label>
                    <div className="flex flex-wrap items-center gap-2">
                      <Select
                        value={colorChoice}
                        onValueChange={(v) => setColorChoice(v as typeof colorChoice)}
                      >
                        <SelectTrigger className="w-[170px]">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="auto">Detectar automaticamente</SelectItem>
                          <SelectItem value="white">Branco</SelectItem>
                          <SelectItem value="black">Preto</SelectItem>
                          <SelectItem value="custom">Cor personalizada</SelectItem>
                        </SelectContent>
                      </Select>
                      {colorChoice === "custom" && (
                        <>
                          <input
                            type="color"
                            value={customColor}
                            onChange={(e) => setCustomColor(e.target.value)}
                            className="h-9 w-12 cursor-pointer rounded-md border bg-transparent p-1"
                            aria-label="Selecionar cor"
                          />
                          <Input
                            value={customColor}
                            onChange={(e) => setCustomColor(e.target.value)}
                            className="w-[120px] font-mono"
                            placeholder="#ffffff"
                          />
                        </>
                      )}
                    </div>
                  </div>
                )}
              </div>
              {bgType !== "color" && (
                <div className="flex items-start gap-2 rounded-lg border bg-muted/30 px-3 py-2 text-xs text-muted-foreground">
                  <Info className="mt-0.5 size-3.5 shrink-0" />
                  <span>
                    A IA usa o modelo padrão do <code>rembg</code> (<code>bria-rmbg</code>,
                    ONNX em CPU, ~1 GB em <code>~/.rembg/models/</code>). Na primeira execução
                    o download pode demorar; acompanhe o progresso no terminal do servidor.
                  </span>
                </div>
              )}
            </TabsContent>

            <TabsContent value="compress" className="mt-4 space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label>Qualidade: {quality}</Label>
                  <Slider
                    value={[quality]}
                    min={10}
                    max={100}
                    step={5}
                    onValueChange={(v) => setQuality(v[0] ?? 80)}
                  />
                  <p className="text-xs text-muted-foreground">
                    Usada em WebP/JPG (perda). Arquivos &lt; 50 KB são copiados sem alteração.
                  </p>
                </div>
                <div className="space-y-1.5">
                  <Label>Formato de saída</Label>
                  <Select
                    value={format}
                    onValueChange={(v) => setFormat(v as typeof format)}
                    disabled={keepFormat}
                  >
                    <SelectTrigger className="w-full">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="auto">Automático (analisa a imagem)</SelectItem>
                      <SelectItem value="webp">WebP</SelectItem>
                      <SelectItem value="jpg">JPG</SelectItem>
                      <SelectItem value="png">PNG</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>
              <div className="grid gap-2.5 sm:grid-cols-2">
                <SwitchRow
                  label="Manter formato original"
                  description="Ignora a conversão e só recompacta no mesmo formato."
                  checked={keepFormat}
                  onCheckedChange={setKeepFormat}
                />
                <SwitchRow
                  label="Lossless (sem perda)"
                  description="Aplicável apenas quando a saída for WebP."
                  checked={lossless}
                  onCheckedChange={setLossless}
                />
              </div>
            </TabsContent>

            <TabsContent value="avatar" className="mt-4 space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label>Tamanho máximo (KB)</Label>
                  <div className="flex items-center gap-2">
                    <Input
                      type="number"
                      min={10}
                      max={100000}
                      value={maxSize}
                      onChange={(e) => setMaxSize(Math.max(0, Number(e.target.value) || 0))}
                      className="w-32"
                    />
                    {[500, 1000, 2000].map((presetSize) => (
                      <Button
                        key={presetSize}
                        type="button"
                        size="sm"
                        variant={maxSize === presetSize ? "default" : "outline"}
                        onClick={() => setMaxSize(presetSize)}
                      >
                        {presetSize >= 1000 ? `${presetSize / 1000} MB` : `${presetSize} KB`}
                      </Button>
                    ))}
                  </div>
                  <p className="text-xs text-muted-foreground">
                    Redimensiona para no máximo 1024px e reduz a qualidade (90 → 10) até caber.
                  </p>
                </div>
                <SwitchRow
                  label="Manter formato original"
                  description="Sem conversão para WebP."
                  checked={avatarKeepFormat}
                  onCheckedChange={setAvatarKeepFormat}
                />
              </div>
            </TabsContent>

            <TabsContent value="vectorize" className="mt-4 space-y-4">
              <div className="grid gap-4 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <Label>Modo</Label>
                  <Select value={vMode} onValueChange={(v) => setVMode(v as typeof vMode)}>
                    <SelectTrigger className="w-full">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="outline">Outline — vtracer (formas preenchidas)</SelectItem>
                      <SelectItem value="centerline">Centerline — traço único (escrita)</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
                {vMode === "outline" ? (
                  <div className="space-y-1.5">
                    <Label>Cores</Label>
                    <Select value={colormode} onValueChange={(v) => setColormode(v as typeof colormode)}>
                      <SelectTrigger className="w-full">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="color">Color — preserva paleta</SelectItem>
                        <SelectItem value="binary">Binary — preto e branco</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                ) : (
                  <div className="space-y-1.5">
                    <Label>Threshold: {threshold || "Otsu automático"}</Label>
                    <Input
                      type="number"
                      min={0}
                      max={255}
                      placeholder="Otsu automático (0-255)"
                      value={threshold}
                      onChange={(e) => setThreshold(e.target.value)}
                    />
                  </div>
                )}
              </div>

              {vMode === "outline" ? (
                <>
                  <div className="grid gap-4 sm:grid-cols-3">
                    <div className="space-y-1.5">
                      <Label>Preset de qualidade</Label>
                      <Select value={preset} onValueChange={(v) => setPreset(v as typeof preset)}>
                        <SelectTrigger className="w-full">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="excellent">Excellent (padrão)</SelectItem>
                          <SelectItem value="standard">Standard</SelectItem>
                          <SelectItem value="draft">Draft (rápido)</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="space-y-1.5">
                      <Label>Hierarquia</Label>
                      <Select
                        value={hierarchical}
                        onValueChange={(v) => setHierarchical(v as typeof hierarchical)}
                      >
                        <SelectTrigger className="w-full">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="stacked">Stacked</SelectItem>
                          <SelectItem value="cutout">Cutout</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                    <div className="space-y-1.5">
                      <Label>Upscale (1-8×)</Label>
                      <Input
                        type="number"
                        min={1}
                        max={8}
                        value={upscale}
                        onChange={(e) =>
                          setUpscale(Math.min(8, Math.max(1, Number(e.target.value) || 1)))
                        }
                      />
                    </div>
                  </div>
                  <div>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      className="-ml-2"
                      onClick={() => setAdvanced((v) => !v)}
                      aria-expanded={advanced}
                      aria-controls="vectorize-advanced"
                    >
                      <ChevronDown
                        className={cn(
                          "transition-transform duration-300 ease-out",
                          advanced && "rotate-180"
                        )}
                      />
                      Ajustes avançados (override do preset)
                    </Button>
                    <CollapsibleContent
                      id="vectorize-advanced"
                      open={advanced}
                      innerClassName="pt-2"
                    >
                      <div className="grid gap-3 rounded-lg border bg-background/40 p-3 sm:grid-cols-3 lg:grid-cols-5">
                        <OptionalNumber
                          label="filter_speckle"
                          value={filterSpeckle}
                          onChange={setFilterSpeckle}
                          placeholder="preset"
                          min={0}
                        />
                        <OptionalNumber
                          label="color_precision"
                          value={colorPrecision}
                          onChange={setColorPrecision}
                          placeholder="preset (1-8)"
                          min={1}
                          max={8}
                        />
                        <OptionalNumber
                          label="corner_threshold"
                          value={cornerThreshold}
                          onChange={setCornerThreshold}
                          placeholder="preset"
                          min={0}
                          max={180}
                        />
                        <OptionalNumber
                          label="length_threshold"
                          value={lengthThreshold}
                          onChange={setLengthThreshold}
                          placeholder="preset"
                          min={0.1}
                          step={0.1}
                        />
                        <OptionalNumber
                          label="path_precision"
                          value={pathPrecision}
                          onChange={setPathPrecision}
                          placeholder="preset"
                          min={0}
                          max={16}
                        />
                      </div>
                    </CollapsibleContent>
                  </div>
                </>
              ) : (
                <div className="grid gap-4 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <Label>Espessura do traço: {strokeWidth}px</Label>
                    <Slider
                      value={[strokeWidth]}
                      min={1}
                      max={12}
                      step={1}
                      onValueChange={(v) => setStrokeWidth(v[0] ?? 3)}
                    />
                    <p className="text-xs text-muted-foreground">
                      Ideal para animação de escrita (stroke-dasharray / pathLength=1).
                    </p>
                  </div>
                  <SwitchRow
                    label="Inverter (traço claro em fundo escuro)"
                    checked={invert}
                    onCheckedChange={setInvert}
                  />
                </div>
              )}
            </TabsContent>
          </Tabs>

          <div className="flex flex-col gap-3 border-t pt-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <Switch
                  id="keep-in-inbox"
                  checked={keepInInbox}
                  onCheckedChange={setKeepInInbox}
                />
                <Label htmlFor="keep-in-inbox" className="cursor-pointer">
                  Manter cópia na inbox
                </Label>
              </div>
              <p className="text-xs text-muted-foreground">
                {keepInInbox
                  ? "O original é copiado para originals/ e permanece na inbox."
                  : "O original é movido da inbox para originals/AAAA-MM-DD/."}
              </p>
            </div>
            <Button
              size="lg"
              onClick={handleSubmit}
              disabled={submitting || files.length === 0 || (tool === "avatar" && maxSize < 10)}
              className="min-w-[200px]"
            >
              {submitting ? <Loader2 className="animate-spin" /> : <Play />}
              {submitting
                ? "Iniciando…"
                : selected.size > 0
                  ? `Executar · ${selected.size} selecionado(s)`
                  : "Executar · todos da inbox"}
            </Button>
          </div>
        </CardContent>
      </Card>
      </div>
    </div>
  );
}
