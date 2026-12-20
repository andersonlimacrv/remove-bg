import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

interface CollapsibleContentProps {
  open: boolean;
  children: ReactNode;
  className?: string;
  /** Classes do bloco interno que recebe o fade + crescimento (ex.: pt-2, h-full). */
  innerClassName?: string;
  id?: string;
}

/**
 * Conteúdo colapsável com crescimento perceptível de altura (grid 0fr → 1fr)
 * + fade/scale/growth interno. O conteúdo permanece montado para animar tanto
 * ao abrir quanto ao fechar; quando fechado fica inerte e fora da árvore de a11y.
 */
export function CollapsibleContent({
  open,
  children,
  className,
  innerClassName,
  id,
}: CollapsibleContentProps) {
  return (
    <div
      id={id}
      aria-hidden={!open}
      inert={!open}
      data-state={open ? "open" : "closed"}
      className={cn(
        "grid transition-[grid-template-rows] duration-[380ms] ease-[cubic-bezier(0.22,1,0.36,1)]",
        open ? "grid-rows-[1fr]" : "grid-rows-[0fr]",
        className
      )}
    >
      <div className="min-h-0 overflow-hidden">
        <div
          className={cn(
            "origin-top transition-[opacity,transform] duration-[340ms] ease-[cubic-bezier(0.22,1,0.36,1)]",
            open
              ? "translate-y-0 scale-y-100 opacity-100"
              : "-translate-y-2.5 scale-y-[0.92] opacity-0",
            innerClassName
          )}
        >
          {children}
        </div>
      </div>
    </div>
  );
}
