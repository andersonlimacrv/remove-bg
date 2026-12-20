import type { LucideIcon } from "lucide-react";
import { Eraser, Minimize2, PenTool, Sparkles, UserRound } from "lucide-react";

import { cn } from "@/lib/utils";
import type { Tool } from "@/types";

interface ToolMeta {
  label: string;
  icon: LucideIcon;
  badgeClass: string;
  iconColor: string;
  iconClass: string;
}

export const TOOL_META: Record<Tool, ToolMeta> = {
  remove_bg: {
    label: "Remover fundo",
    icon: Eraser,
    badgeClass: "border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-300",
    iconColor: "text-amber-600 dark:text-amber-300",
    iconClass: "border-amber-500/30 bg-amber-500/10 text-amber-600 dark:text-amber-300",
  },
  compress: {
    label: "Comprimir",
    icon: Minimize2,
    badgeClass: "border-sky-500/40 bg-sky-500/10 text-sky-700 dark:text-sky-300",
    iconColor: "text-sky-600 dark:text-sky-300",
    iconClass: "border-sky-500/30 bg-sky-500/10 text-sky-600 dark:text-sky-300",
  },
  avatar: {
    label: "Formatar avatar",
    icon: UserRound,
    badgeClass: "border-violet-500/40 bg-violet-500/10 text-violet-700 dark:text-violet-300",
    iconColor: "text-violet-600 dark:text-violet-300",
    iconClass: "border-violet-500/30 bg-violet-500/10 text-violet-600 dark:text-violet-300",
  },
  vectorize: {
    label: "Vetorizar SVG",
    icon: PenTool,
    badgeClass: "border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
    iconColor: "text-emerald-600 dark:text-emerald-300",
    iconClass: "border-emerald-500/30 bg-emerald-500/10 text-emerald-600 dark:text-emerald-300",
  },
};

export function toolMeta(tool: string): ToolMeta {
  return (
    TOOL_META[tool as Tool] ?? {
      label: tool,
      icon: Sparkles,
      badgeClass: "border-border bg-muted text-foreground",
      iconColor: "text-muted-foreground",
      iconClass: "border-border bg-muted text-muted-foreground",
    }
  );
}

/** Badge com ícone relativo à ação (ferramenta) que gerou o job. */
export function ToolBadge({
  tool,
  className,
}: {
  tool: string;
  className?: string;
}) {
  const meta = toolMeta(tool);
  const Icon = meta.icon;
  return (
    <span
      className={cn(
        "inline-flex max-w-full items-center gap-1 rounded-md border px-1.5 py-0.5 text-[10px] leading-none font-medium whitespace-nowrap",
        meta.badgeClass,
        className
      )}
      title={meta.label}
    >
      <Icon className={cn("size-3 shrink-0", meta.iconColor)} aria-hidden />
      <span className="truncate">{meta.label}</span>
    </span>
  );
}
