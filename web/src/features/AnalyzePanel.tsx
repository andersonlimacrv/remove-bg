import {
  CheckCircle2,
  Info,
  Layers,
  Lightbulb,
  Loader2,
  ScanLine,
  ScanSearch,
  ShieldCheck,
  Sparkles,
  Wand2,
  X,
} from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { formatKB } from "@/lib/format";
import {
  recommendationsFor,
  recommendationSummary,
  type Recommendation,
} from "@/lib/recommend";
import { cn } from "@/lib/utils";
import type { AnalyzeResult, InboxFile } from "@/types";

interface Props {
  files: InboxFile[];
  targetNames: string[];
  results: AnalyzeResult[] | null;
  analyzing: boolean;
  onClose: () => void;
  onApply: (name: string, rec: Recommendation) => void;
}

function complexityVariant(
  complexity: string | undefined
): "success" | "warning" | "destructive" | "outline" {
  if (complexity === "Low") return "success";
  if (complexity === "Medium") return "warning";
  if (complexity === "High") return "destructive";
  return "outline";
}

function ScannerCard({
  name,
  file,
  index,
}: {
  name: string;
  file: InboxFile | undefined;
  index: number;
}) {
  return (
    <div
      className="animate-in fade-in-0 fill-mode-both overflow-hidden rounded-xl border border-primary/25 bg-background/50 duration-500"
      style={{ animationDelay: `${index * 90}ms` }}
    >
      <div className="scanner-grid relative aspect-[4/3] overflow-hidden">
        {file ? (
          <img
            src={file.url}
            alt={name}
            className="absolute inset-0 size-full object-contain p-5 opacity-70 saturate-[0.65]"
          />
        ) : null}
        <div
          className="scanner-beam"
          style={{ animationDelay: `${(index % 3) * -0.35}s` }}
        />
        <span className="scan-corner scan-corner-tl" />
        <span className="scan-corner scan-corner-tr" />
        <span className="scan-corner scan-corner-bl" />
        <span className="scan-corner scan-corner-br" />

        <div className="absolute top-2.5 left-2.5 flex items-center gap-1.5 rounded-full border border-primary/40 bg-background/90 px-2 py-0.5 text-[10px] font-medium text-primary shadow-xs">
          <Loader2 className="size-3 animate-spin" />
          Escaneando…
        </div>
        <div className="absolute top-2.5 right-2.5 flex items-center gap-1 rounded-full bg-background/80 px-1.5 py-0.5 font-mono text-[9px] text-muted-foreground">
          <ScanLine className="size-3" /> IA
        </div>

        <div className="absolute inset-x-3 bottom-2.5 space-y-1.5">
          <div className="scan-shimmer h-1.5 w-4/5 rounded-full" />
          <div className="scan-shimmer h-1.5 w-3/5 rounded-full" />
        </div>
      </div>
      <div className="space-y-2 p-3">
        <div className="flex items-center justify-between gap-2">
          <span className="truncate text-xs font-medium" title={name}>
            {name}
          </span>
          {file && (
            <span className="shrink-0 text-[10px] text-muted-foreground">
              {formatKB(file.size_kb)}
            </span>
          )}
        </div>
        <div className="space-y-1.5">
          <div className="scan-shimmer h-1.5 w-full rounded-full" />
          <div className="scan-shimmer h-1.5 w-2/3 rounded-full" />
        </div>
        <div className="flex gap-1.5 pt-0.5">
          <div className="scan-shimmer h-5 w-16 rounded-full" />
          <div className="scan-shimmer h-5 w-20 rounded-full" />
          <div className="scan-shimmer h-5 w-12 rounded-full" />
        </div>
      </div>
    </div>
  );
}

function ResultCard({
  result,
  file,
  index,
  onApply,
}: {
  result: AnalyzeResult;
  file: InboxFile | undefined;
  index: number;
  onApply: (name: string, rec: Recommendation) => void;
}) {
  const recommendations = recommendationsFor(result, file);
  const primary = recommendations.find((r) => r.primary);
  const alternatives = recommendations.filter((r) => r !== primary);

  return (
    <div
      className="animate-in fade-in-0 slide-in-from-bottom-2 fill-mode-both overflow-hidden rounded-xl border bg-background/40 duration-500"
      style={{ animationDelay: `${index * 70}ms` }}
    >
      <div className="flex items-start gap-3 border-b bg-card/40 p-3">
        <div className="checkerboard-sm relative flex size-16 shrink-0 items-center justify-center overflow-hidden rounded-lg border">
          {file ? (
            <img
              src={file.url}
              alt={result.name}
              className="max-h-full max-w-full object-contain"
              loading="lazy"
            />
          ) : (
            <ScanSearch className="size-5 text-muted-foreground" />
          )}
          <span className="absolute right-0.5 bottom-0.5 flex size-4 items-center justify-center rounded-full bg-background text-chart-2 shadow-xs">
            <CheckCircle2 className="size-3.5" />
          </span>
        </div>
        <div className="min-w-0 flex-1 space-y-1.5">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="min-w-0 max-w-full truncate text-sm font-semibold" title={result.name}>
              {result.name}
            </span>
            {result.size_kb != null && (
              <Badge variant="secondary" className="text-[10px]">
                {formatKB(result.size_kb)}
              </Badge>
            )}
            {file?.width && file?.height ? (
              <span className="text-[10px] text-muted-foreground">
                {file.width}×{file.height}px
              </span>
            ) : null}
          </div>
          {result.error ? (
            <Badge variant="destructive">Não foi possível analisar</Badge>
          ) : (
            <div className="flex flex-wrap items-center gap-1.5">
              <Badge
                variant={result.transparency ? "default" : "outline"}
                className="gap-1 text-[10px]"
              >
                <Layers className="size-2.5" />
                {result.transparency ? "Com transparência" : "Sem transparência"}
              </Badge>
              <Badge
                variant={complexityVariant(result.complexity)}
                className="text-[10px]"
              >
                Complexidade {result.complexity}
              </Badge>
              {result.skip_suggested ? (
                <Badge variant="muted" className="text-[10px]">
                  &lt; 50 KB · pular compressão
                </Badge>
              ) : (
                <Badge variant="outline" className="text-[10px]">
                  Sugestão: {String(result.suggested_format).toUpperCase()} ·{" "}
                  {result.suggested_quality === "lossless"
                    ? "lossless"
                    : `q=${result.suggested_quality}`}
                </Badge>
              )}
            </div>
          )}
        </div>
      </div>

      <div className="space-y-2.5 p-3">
        {result.error ? (
          <p className="rounded-md border border-destructive/30 bg-destructive/10 px-2.5 py-2 text-xs text-destructive">
            {result.error}
          </p>
        ) : (
          <>
            <p className="flex items-start gap-1.5 text-xs text-muted-foreground">
              <Info className="mt-0.5 size-3.5 shrink-0" />
              <span>
                {result.reason}
                {!result.skip_suggested && result.expected_reduction
                  ? ` · redução esperada ${result.expected_reduction}`
                  : ""}
              </span>
            </p>

            {primary ? (
              <div className="space-y-2 rounded-lg border border-primary/40 bg-primary/[0.07] p-2.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="flex items-center gap-1 text-[10px] font-semibold tracking-wide text-primary uppercase">
                    <Lightbulb className="size-3" />
                    Melhor próximo passo
                  </span>
                  <Badge className="text-[9px]">Recomendado</Badge>
                </div>
                <div className="space-y-0.5">
                  <div className="text-sm leading-snug font-semibold">{primary.title}</div>
                  <div className="font-mono text-[10px] text-muted-foreground">
                    {recommendationSummary(primary)}
                  </div>
                </div>
                <p className="text-xs text-muted-foreground">{primary.reason}</p>
                <Button
                  size="sm"
                  className="w-full gap-1.5"
                  onClick={() => onApply(result.name, primary)}
                >
                  <Wand2 className="size-3.5" />
                  Aplicar recomendação
                </Button>
              </div>
            ) : (
              <div className="flex items-start gap-2 rounded-lg border border-dashed bg-muted/30 px-2.5 py-2 text-xs text-muted-foreground">
                <Sparkles className="mt-0.5 size-3.5 shrink-0 text-primary" />
                <span>
                  Já está leve (menos de 50 KB): comprimir não traria ganho. Se precisar de
                  outro formato ou de um SVG, veja as alternativas abaixo.
                </span>
              </div>
            )}

            {alternatives.length > 0 && (
              <div className="space-y-1.5">
                <div className="text-[10px] font-semibold tracking-wide text-muted-foreground uppercase">
                  {primary ? "Outras opções" : "Alternativas"}
                </div>
                {alternatives.map((rec) => (
                  <div
                    key={rec.id}
                    className="flex items-start justify-between gap-2 rounded-md border bg-background/50 p-2"
                  >
                    <div className="min-w-0 space-y-0.5">
                      <div className="truncate text-xs font-medium" title={rec.title}>
                        {rec.title}
                      </div>
                      <p className="line-clamp-2 text-[11px] text-muted-foreground">
                        {rec.reason}
                      </p>
                    </div>
                    <Button
                      size="sm"
                      variant="outline"
                      className="h-7 shrink-0 px-2 text-[11px]"
                      onClick={() => onApply(result.name, rec)}
                    >
                      Usar
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}

export function AnalyzePanel({
  files,
  targetNames,
  results,
  analyzing,
  onClose,
  onApply,
}: Props) {
  const fileByName = new Map(files.map((f) => [f.name, f]));
  const scanning = analyzing || results === null;
  const done = results?.filter((r) => !r.error).length ?? 0;

  return (
    <Card
      className={cn(
        "scroll-mt-24 overflow-hidden border-primary/30",
        scanning && "border-primary/50"
      )}
    >
      <div
        className={cn(
          "h-0.5 w-full",
          scanning
            ? "live-gradient bg-primary/20"
            : "bg-gradient-to-r from-primary/70 via-primary/20 to-transparent"
        )}
      />
      <CardHeader>
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-start gap-3">
            <span
              className={cn(
                "flex size-9 shrink-0 items-center justify-center rounded-lg border",
                scanning
                  ? "border-primary/40 bg-primary/10 text-primary"
                  : "border-chart-2/30 bg-chart-2/10 text-chart-2"
              )}
            >
              {scanning ? (
                <ScanSearch className="size-4.5 animate-pulse" />
              ) : (
                <CheckCircle2 className="size-4.5" />
              )}
            </span>
            <div className="space-y-1">
              <CardTitle className="flex flex-wrap items-center gap-2 text-base">
                Análise inteligente
                {scanning ? (
                  <Badge variant="default" className="gap-1 text-[10px]">
                    <Loader2 className="size-2.5 animate-spin" />
                    Escaneando
                  </Badge>
                ) : (
                  <Badge variant="success" className="text-[10px]">
                    Análise concluída · {done} imagem(ns)
                  </Badge>
                )}
              </CardTitle>
              <CardDescription>
                {scanning
                  ? `Escaneando ${targetNames.length} imagem(ns) para detectar transparência, complexidade e o melhor próximo passo.`
                  : "Sugestões por imagem, calculadas sem modificar nenhum arquivo. Aplique uma receita para carregar a ferramenta já configurada."}
              </CardDescription>
            </div>
          </div>
          <Button
            variant="ghost"
            size="icon-sm"
            onClick={onClose}
            title="Fechar análise"
            aria-label="Fechar análise"
          >
            <X />
          </Button>
        </div>
      </CardHeader>
      <CardContent className="space-y-3">
        {scanning ? (
          <>
            <div className="flex items-center gap-2 rounded-lg border border-primary/25 bg-primary/[0.05] px-3 py-2 text-xs text-muted-foreground">
              <ScanLine className="size-3.5 shrink-0 animate-pulse text-primary" />
              <span className="live-gradient bg-clip-text font-medium text-transparent">
                Lendo pixels, canais alpha e textura…
              </span>
            </div>
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              {targetNames.map((name, index) => (
                <ScannerCard
                  key={name}
                  name={name}
                  file={fileByName.get(name)}
                  index={index}
                />
              ))}
            </div>
          </>
        ) : (
          <>
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
              {(results ?? []).map((result, index) => (
                <ResultCard
                  key={result.name}
                  result={result}
                  file={fileByName.get(result.name)}
                  index={index}
                  onApply={onApply}
                />
              ))}
            </div>
            <div className="flex items-center gap-2 rounded-lg border bg-muted/25 px-3 py-2 text-[11px] text-muted-foreground">
              <ShieldCheck className="size-3.5 shrink-0 text-chart-2" />
              A análise só lê os arquivos — nada foi movido, comprimido ou alterado.
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}
