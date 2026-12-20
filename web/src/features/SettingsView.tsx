import { useState } from "react";
import {
  AlertTriangle,
  Check,
  Cpu,
  FolderTree,
  Info,
  Loader2,
  Moon,
  Palette,
  RefreshCw,
  ShieldCheck,
  SlidersHorizontal,
  Sun,
  Terminal,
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
import { Switch } from "@/components/ui/switch";
import { THEMES, themeSwatches } from "@/lib/themes";
import { cn } from "@/lib/utils";
import type { HealthInfo, Settings } from "@/types";

interface Props {
  settings: Settings;
  health: HealthInfo | null;
  onUpdateSettings: (patch: Partial<Settings>) => Promise<void>;
  onRefreshHealth: () => Promise<void>;
}

export function SettingsView({
  settings,
  health,
  onUpdateSettings,
  onRefreshHealth,
}: Props) {
  const [refreshing, setRefreshing] = useState(false);

  const refresh = async () => {
    setRefreshing(true);
    try {
      await onRefreshHealth();
    } finally {
      setRefreshing(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-1">
        <h1 className="flex items-center gap-2 text-xl font-semibold tracking-tight">
          <SlidersHorizontal className="size-5 text-primary" />
          Ajustes
        </h1>
        <p className="text-sm text-muted-foreground">
          Tema TweakCN, preferências de processamento e status do ambiente local.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-base">
            <Palette className="size-4 text-primary" />
            Aparência
          </CardTitle>
          <CardDescription>
            Temas do TweakCN aplicados sobre shadcn/ui + Tailwind CSS v4, com um único{" "}
            <code>index.css</code> como fonte de verdade.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            {THEMES.map((theme) => {
              const active = settings.theme === theme.id;
              return (
                <button
                  key={theme.id}
                  type="button"
                  onClick={() => void onUpdateSettings({ theme: theme.id })}
                  className={cn(
                    "flex flex-col gap-2.5 rounded-xl border bg-background/40 p-3.5 text-left transition-all",
                    active
                      ? "border-primary ring-2 ring-primary/40"
                      : "border-border hover:border-primary/40 hover:bg-accent/30"
                  )}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold">{theme.label}</span>
                    {active && (
                      <span className="flex size-5 items-center justify-center rounded-full bg-primary text-primary-foreground">
                        <Check className="size-3" />
                      </span>
                    )}
                  </div>
                  <p className="min-h-8 text-xs text-muted-foreground">{theme.description}</p>
                  <div className="flex items-center gap-1.5">
                    {themeSwatches(theme).map((color, index) => (
                      <span
                        key={index}
                        className="size-5 rounded-full border shadow-inner"
                        style={{ background: color }}
                      />
                    ))}
                    <span className="ml-auto font-mono text-[10px] text-muted-foreground">
                      {theme.id === "default" ? "claude" : theme.id}
                    </span>
                  </div>
                </button>
              );
            })}
          </div>

          <div className="flex flex-col gap-3 rounded-lg border bg-background/40 px-3 py-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <div className="text-sm font-medium">Modo de cor</div>
              <div className="text-xs text-muted-foreground">
                Cada tema TweakCN traz variantes clara e escura.
              </div>
            </div>
            <div className="flex gap-1 rounded-lg bg-muted p-1">
              <Button
                type="button"
                size="sm"
                variant={settings.color_mode === "dark" ? "default" : "ghost"}
                className="h-8"
                onClick={() => void onUpdateSettings({ color_mode: "dark" })}
              >
                <Moon className="size-3.5" /> Escuro
              </Button>
              <Button
                type="button"
                size="sm"
                variant={settings.color_mode === "light" ? "default" : "ghost"}
                className="h-8"
                onClick={() => void onUpdateSettings({ color_mode: "light" })}
              >
                <Sun className="size-3.5" /> Claro
              </Button>
            </div>
          </div>
          <p className="text-xs text-muted-foreground">
            Para trocar o tema padrão via CLI do TweakCN (skill <code>tweakcn-themes</code>):
            <code className="ml-1 rounded bg-muted px-1.5 py-0.5">
              npx shadcn@4.24.1 add https://tweakcn.com/r/themes/&lt;id&gt;.json
            </code>{" "}
            em <code>web/</code>.
          </p>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-base">Preferências de processamento</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex items-start justify-between gap-4 rounded-lg border bg-background/40 px-3 py-3">
            <div className="space-y-0.5">
              <div className="text-sm font-medium">Manter cópia na inbox por padrão</div>
              <div className="text-xs text-muted-foreground">
                <strong className="text-foreground">Ligado por padrão:</strong> o original é
                copiado para <code>originals/</code> e permanece em <code>app/images/</code>.
                Desligue para movê-lo (comportamento do CLI).
              </div>
            </div>
            <Switch
              checked={settings.keep_in_inbox}
              onCheckedChange={(value) => void onUpdateSettings({ keep_in_inbox: value })}
              aria-label="Manter cópia na inbox por padrão"
            />
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <div className="flex items-start justify-between gap-3">
            <div>
              <CardTitle className="flex items-center gap-2 text-base">
                <Cpu className="size-4 text-primary" />
                Sistema
              </CardTitle>
              <CardDescription>
                Diagnóstico do servidor local, workers e dependências.
              </CardDescription>
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={() => void refresh()}
              disabled={refreshing}
            >
              <RefreshCw className={cn(refreshing && "animate-spin")} />
              Atualizar
            </Button>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {!health ? (
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="size-4 animate-spin" /> Carregando informações…
            </div>
          ) : (
            <>
              <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded-lg border bg-background/40 px-3 py-2.5">
                  <div className="text-[11px] text-muted-foreground">Versão</div>
                  <div className="text-sm font-medium">{health.version}</div>
                </div>
                <div className="rounded-lg border bg-background/40 px-3 py-2.5">
                  <div className="text-[11px] text-muted-foreground">Python / SO</div>
                  <div className="text-sm font-medium">
                    {health.python} · {health.os}
                  </div>
                </div>
                <div className="rounded-lg border bg-background/40 px-3 py-2.5">
                  <div className="text-[11px] text-muted-foreground">Workers</div>
                  <div className="text-sm font-medium">
                    {health.scheduler.alive_workers}/{health.scheduler.max_workers} ativos
                    {health.scheduler.running_tasks > 0
                      ? ` · ${health.scheduler.running_tasks} em execução`
                      : ""}
                  </div>
                </div>
                <div className="rounded-lg border bg-background/40 px-3 py-2.5">
                  <div className="text-[11px] text-muted-foreground">Modelo rembg</div>
                  <div className="mt-0.5 flex flex-wrap gap-1.5">
                    <Badge variant={health.rembg.available ? "success" : "destructive"}>
                      {health.rembg.available ? "rembg instalado" : "rembg ausente"}
                    </Badge>
                    <Badge variant={health.rembg.model_downloaded ? "success" : "warning"}>
                      {health.rembg.model_downloaded
                        ? `modelo em cache${health.rembg.model_name ? ` (${health.rembg.model_name})` : ""}`
                        : "baixa na 1ª execução"}
                    </Badge>
                  </div>
                </div>
              </div>

              {!health.rembg.model_downloaded && (
                <div className="flex items-start gap-2 rounded-lg border bg-muted/30 px-3 py-2.5 text-xs text-muted-foreground">
                  <Info className="mt-0.5 size-3.5 shrink-0" />
                  <span>
                    O modelo de IA padrão (<code>bria-rmbg</code>, ~1 GB) ainda não está em{" "}
                    <code className="break-all">{health.rembg.model_path}</code>. A primeira
                    execução de “Remover fundo” com IA precisará de internet e pode demorar;
                    o progresso do download aparece no terminal do servidor.
                  </span>
                </div>
              )}

              <div className="rounded-lg border bg-background/40 px-3 py-3">
                <div className="mb-2 flex items-center gap-2 text-sm font-medium">
                  <FolderTree className="size-4 text-muted-foreground" />
                  Caminhos
                </div>
                <dl className="grid gap-1.5 text-xs sm:grid-cols-[110px_1fr]">
                  <dt className="text-muted-foreground">Base</dt>
                  <dd className="font-mono break-all">{health.paths.base}</dd>
                  <dt className="text-muted-foreground">Banco SQLite</dt>
                  <dd className="font-mono break-all">{health.paths.db_path}</dd>
                  <dt className="text-muted-foreground">Frontend</dt>
                  <dd className="font-mono break-all">
                    {health.paths.web_dir}{" "}
                    <Badge variant={health.paths.web_built ? "success" : "warning"}>
                      {health.paths.web_built ? "build presente" : "sem build"}
                    </Badge>
                  </dd>
                </dl>
              </div>

              <div className="rounded-lg border bg-background/40 px-3 py-3">
                <div className="mb-2 flex items-center gap-2 text-sm font-medium">
                  <Terminal className="size-4 text-muted-foreground" />
                  CLI equivalente (continua funcionando)
                </div>
                <div className="flex flex-wrap gap-1.5 font-mono text-[11px]">
                  {[
                    "remove-bg serve --open",
                    "rmbg --type ai",
                    "cmpss --quality 80",
                    "anlz-cmpss",
                    "fmt-avt --max-size 500",
                    "img2svg --mode outline",
                  ].map((cmd) => (
                    <code key={cmd} className="rounded bg-muted px-2 py-1">
                      {cmd}
                    </code>
                  ))}
                </div>
              </div>

              <div className="flex items-start gap-2 rounded-lg border bg-muted/30 px-3 py-2.5 text-xs text-muted-foreground">
                <ShieldCheck className="mt-0.5 size-4 shrink-0 text-chart-2" />
                <span>
                  Uso local: por padrão escuta em <code>127.0.0.1:{health.port_default}</code>{" "}
                  e não possui autenticação. Não exponha a porta à internet; para acessar de
                  outro dispositivo na mesma rede use <code>--host 0.0.0.0</code> apenas em
                  rede confiável.
                </span>
              </div>
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
