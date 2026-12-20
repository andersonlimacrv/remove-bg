import { ArrowUp } from "lucide-react";

import { cn } from "@/lib/utils";

export function ScrollToTopButton({
  visible,
  onClick,
  className,
}: {
  visible: boolean;
  onClick: () => void;
  className?: string;
}) {
  if (!visible) return null;
  return (
    <button
      type="button"
      data-testid="scroll-to-top"
      onClick={onClick}
      title="Voltar ao topo"
      aria-label="Voltar ao topo"
      className={cn(
        "flex size-10 items-center justify-center rounded-full border border-border/80 bg-card/95 text-foreground shadow-lg backdrop-blur-md transition-all hover:-translate-y-0.5 hover:border-primary/60 hover:bg-card hover:text-primary focus-visible:ring-2 focus-visible:ring-primary focus-visible:outline-none",
        className
      )}
    >
      <ArrowUp className="size-4" />
    </button>
  );
}
