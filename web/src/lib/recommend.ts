import type { AnalyzeResult, Tool } from "@/types";

export interface Recommendation {
  id: string;
  title: string;
  tool: Tool;
  params: Record<string, unknown>;
  reason: string;
  primary?: boolean;
}

export interface FileMeta {
  width?: number | null;
  height?: number | null;
}

/**
 * Transforma a análise técnica (transparência, complexidade, tamanho, formato
 * sugerido) em receitas acionáveis de ferramenta, por imagem.
 * O Avatar fica sempre disponível como alternativa.
 */
export function recommendationsFor(
  result: AnalyzeResult,
  file?: FileMeta
): Recommendation[] {
  if (result.error) return [];
  const transparency = !!result.transparency;
  const complexity = result.complexity ?? "Medium";
  const low = complexity === "Low";
  const sizeKb = result.size_kb ?? 0;
  const tooSmall = result.skip_suggested ?? sizeKb < 50;
  const bigDimension =
    (!!file?.width && file.width > 1024) || (!!file?.height && file.height > 1024);

  const compressWebp = (lossless: boolean): Recommendation => ({
    id: lossless ? "compress-webp-lossless" : "compress-webp-lossy",
    title: lossless
      ? "Comprimir para WebP sem perda (lossless)"
      : "Comprimir para WebP (qualidade 80)",
    tool: "compress",
    params: {
      quality: 80,
      format: "webp",
      keep_format: false,
      lossless,
    },
    reason: lossless
      ? "Cores chapadas/gradientes suaves: WebP lossless reduz bastante sem artefatos."
      : "Foto/imagem complexa: WebP com qualidade 80 costuma reduzir 60–80% com boa fidelidade.",
  });

  const vectorize = (colormode: "color" | "binary", primary = false): Recommendation => ({
    id: `vectorize-${colormode}`,
    title: `Vetorizar para SVG (outline · ${colormode === "color" ? "color" : "binary"})`,
    tool: "vectorize",
    params: {
      mode: "outline",
      colormode,
      hierarchical: "stacked",
      preset: "excellent",
      upscale: 1,
    },
    reason:
      colormode === "color"
        ? "Logo/ícone com transparência: outline preserva o alpha e escala sem perder qualidade."
        : "Arte de baixa complexidade: SVG escala infinitamente e costuma ficar leve.",
    primary,
  });

  const vectorizeCenterline = (): Recommendation => ({
    id: "vectorize-centerline",
    title: "Vetorizar traço (centerline)",
    tool: "vectorize",
    params: { mode: "centerline", threshold: null, invert: false, stroke_width: 3 },
    reason: "Se for assinatura, escrita ou line-art fina, gera um traço único pronto para animação.",
  });

  const removeBgAi = (): Recommendation => ({
    id: "remove-bg-ai",
    title: "Remover fundo com IA (rembg)",
    tool: "remove_bg",
    params: { type: "ai", color: "auto", tolerance: 15 },
    reason:
      "Se for foto, pessoa ou produto e você precisar de fundo transparente. A primeira execução baixa o modelo (~1 GB).",
  });

  const removeBgColor = (): Recommendation => ({
    id: "remove-bg-color",
    title: "Remover fundo por cor sólida",
    tool: "remove_bg",
    params: { type: "color", color: "auto", tolerance: 15 },
    reason:
      "Se o fundo for uma cor sólida (branco, preto ou cor única), remove rápido sem baixar modelo.",
  });

  const avatar = (): Recommendation => ({
    id: "avatar",
    title: "Padronizar como avatar (até 1024px, WebP)",
    tool: "avatar",
    params: { max_size: 1000, keep_format: false },
    reason: bigDimension
      ? "A imagem passa de 1024px: o Avatar redimensiona e converte para WebP leve."
      : "Reduz e padroniza para uso como foto de perfil/avatar em WebP (limite de 1000 KB).",
  });

  let primary: Recommendation | undefined;
  const alternatives: Recommendation[] = [];
  const addAlt = (rec: Recommendation) => alternatives.push(rec);

  if (low && transparency) {
    primary = vectorize("color", true);
    if (!tooSmall) addAlt(compressWebp(true));
    addAlt(vectorizeCenterline());
  } else if (low && !transparency) {
    if (!tooSmall) {
      primary = { ...compressWebp(true), primary: true };
      addAlt(vectorize("binary"));
      addAlt(removeBgColor());
    } else {
      primary = vectorize("binary", true);
      addAlt(removeBgColor());
      addAlt(vectorizeCenterline());
    }
  } else if (transparency) {
    if (!tooSmall) {
      primary = { ...compressWebp(false), primary: true };
      addAlt(vectorize("color"));
    } else {
      primary = { ...vectorize("color"), primary: true };
    }
    addAlt(vectorizeCenterline());
  } else if (!tooSmall) {
    primary = { ...compressWebp(false), primary: true };
    addAlt(removeBgAi());
  } else {
    addAlt(removeBgAi());
    addAlt(vectorizeCenterline());
    addAlt(removeBgColor());
  }

  // Avatar sempre presente como opção (primeira entre as alternativas).
  const avatarRec = avatar();
  const seen = new Set<string>(primary ? [primary.id] : []);
  const mergedAlternatives: Recommendation[] = [];
  for (const rec of [avatarRec, ...alternatives]) {
    if (seen.has(rec.id)) continue;
    seen.add(rec.id);
    mergedAlternatives.push(rec);
  }
  const capped = mergedAlternatives.slice(0, primary ? 3 : 4);
  return primary ? [primary, ...capped] : capped;
}

export function recommendationSummary(rec: Recommendation): string {
  if (rec.tool === "compress") {
    const lossless = rec.params.lossless ? "lossless" : `qualidade ${rec.params.quality}`;
    return `Comprimir · ${String(rec.params.format ?? "auto").toUpperCase()} · ${lossless}`;
  }
  if (rec.tool === "vectorize") {
    return rec.params.mode === "centerline"
      ? "Vetorizar · centerline"
      : `Vetorizar · outline ${String(rec.params.colormode ?? "color")}`;
  }
  if (rec.tool === "remove_bg") {
    return `Remover fundo · ${rec.params.type === "ai" ? "IA (rembg)" : "por cor"}`;
  }
  return `Avatar · até ${rec.params.max_size ?? 1000} KB`;
}
