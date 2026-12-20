# remove-bg 🔥

<p align="center">
  <img src="logo.png" alt="remove-bg before/after logo" width="280" style="border-radius: 8px;">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-0.2.0-blue" alt="Versão 0.2.0">
  <img src="https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white" alt="Python 3.12+">
  <img src="https://img.shields.io/badge/uv-package%20manager-DE5FE9" alt="uv">
  <img src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white" alt="SQLite">
  <img src="https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black" alt="React 19">
  <img src="https://img.shields.io/badge/Vite-8-646CFF?logo=vite&logoColor=white" alt="Vite">
  <img src="https://img.shields.io/badge/Tailwind%20CSS-v4-06B6D4?logo=tailwindcss&logoColor=white" alt="Tailwind CSS v4">
  <img src="https://img.shields.io/badge/shadcn%2Fui-TweakCN-black" alt="shadcn/ui + TweakCN">
  <img src="https://img.shields.io/badge/Playwright-tested-2EAD33?logo=playwright&logoColor=white" alt="Playwright">
  <img src="https://img.shields.io/badge/License-MIT-green" alt="License MIT">
</p>

App **local** para remover fundo, comprimir, formatar avatares e vetorizar imagens em SVG.
A mesma base em Python atende à **CLI** (`rmbg`, `cmpss`, `anlz-cmpss`, `fmt-avt`,
`img2svg`) e à **interface web** (`remove-bg serve`), sem upload para servidores externos.

- 🖥️ **Web local** em `http://127.0.0.1:8010` — SQLite em `data/remove_bg.db`, arquivos em `app/`.
- ⚙️ **CLI** — os mesmos comandos de sempre, operando sobre `app/images/`.
- 🔒 **100% local**, sem autenticação e sem dependência de GPU.

---

## 📸 Capturas de tela

Interface real (tema Claude escuro, capturada com **Playwright** usando imagens sintéticas).
Arquivos em [`docs/screenshots/`](docs/screenshots).

### Estúdio
| Inbox e upload | Ferramenta e parâmetros |
| --- | --- |
| ![Estúdio — Inbox](docs/screenshots/01-estudio.png) | ![Estúdio — Ferramenta](docs/screenshots/02-estudio-ferramenta.png) |

### Análise inteligente
![Estúdio — Análise inteligente](docs/screenshots/03-estudio-analise.png)

### Atividade
| Em andamento | Concluída |
| --- | --- |
| ![Atividade — em andamento](docs/screenshots/04-atividade-em-andamento.png) | ![Atividade — concluída](docs/screenshots/05-atividade-concluida.png) |

![Atividade — cancelar job](docs/screenshots/06-cancelar-job.png)

### Resultados
| Galeria | Preview |
| --- | --- |
| ![Resultados — galeria](docs/screenshots/07-resultados.png) | ![Resultados — preview](docs/screenshots/08-resultados-preview.png) |

### Ajustes
![Ajustes — temas e preferências](docs/screenshots/09-ajustes.png)

### Mobile (390×844)
| Estúdio | Atividade | Arquivos e registro |
| --- | --- | --- |
| ![Mobile — Estúdio](docs/screenshots/10-mobile-estudio.png) | ![Mobile — Atividade](docs/screenshots/11-mobile-atividade.png) | ![Mobile — Arquivos e registro](docs/screenshots/12-mobile-atividade-paineis.png) |

---

## ✨ O que dá para fazer

| Ferramenta | Recursos | Saída |
| --- | --- | --- |
| 🧠 **Remover fundo** | `auto` (heurística), `ai` (rembg/ONNX em CPU) ou `color` (cor sólida + tolerância) | PNG transparente `<nome>_HHMMSS_NO_BG.png` |
| 🗜️ **Comprimir** | WebP/JPG/PNG, qualidade, lossless, manter formato; arquivos < 50 KB são copiados | `<nome>_HHMMSS.<ext>` |
| 👤 **Avatar** | Até 1024px, WebP ou manter formato; reduz qualidade até caber no limite em KB | `<nome>_HHMMSS.<ext>` |
| 🔠 **Vetorizar SVG** | `outline` (vtracer: color/binary, presets, hierarquia, upscale, overrides) ou `centerline` (skeleton, traço único) | `<nome>_HHMMSS.svg` |
| 🔍 **Analisar** | Transparência, complexidade, formato/qualidade sugeridos e redução esperada — sem alterar arquivos | Recomendação por imagem |

- Saídas organizadas por dia em `app/no-bg/`, `app/compressed/`, `app/avatars/`,
  `app/vectorized/`; originais em `app/originals/AAAA-MM-DD/`.
- Nomes levam `HHMMSS`; colisões no mesmo segundo recebem `-1`, `-2`… (nunca sobrescreve).
- **Manter cópia na inbox** vem ligado por padrão (`keep_in_inbox: true`).
- Avatares antigos em `compressed/` são migrados automaticamente para `avatars/`.

---

## 🔄 Fluxo na interface web

1. **Estúdio** — arraste imagens (ou use a inbox de `app/images/`), selecione arquivos ou
   deixe todos.
2. **Analisar** *(opcional)* — veja recomendações por imagem e clique em **Aplicar
   recomendação** para carregar a ferramenta já configurada.
3. **Executar** — escolha ferramenta/parâmetros; cada arquivo vira uma “entrega” de um
   job processado em paralelo.
4. **Atividade** — acompanhe etapas, percentual, ETA, arquivos e log ao vivo; use
   **Pausar**, **Retomar**, **Cancelar**, **Forçar cancelamento** ou **Repetir falhas**;
   baixe tudo em **Baixar ZIP**.
5. **Resultados** — filtre por categoria/data, visualize no modal, baixe, exclua ou abra
   o job de origem (**Atividade**).

### Telas

- **Estúdio** — upload múltiplo por drag & drop, miniaturas, seleção, análise e
  formulários das 4 ferramentas.
- **Atividade** — tracker estilo pedido: checklist vertical, contadores (Total,
  Entregues, Falhas, Cancelados, Progresso), cards por arquivo, registro em tempo real e
  histórico lateral com badges por ação. Layout `100dvh` com scroll interno e versão
  mobile empilhada (painéis colapsáveis animados de 230px até 380/440px).
- **Resultados** — abas **Sem fundo**, **Comprimidos**, **Avatares**, **Vetorizados** e
  **Originais**; preview com fundo xadrez, ações de baixar/excluir/ver atividade.
- **Ajustes** — temas TweakCN, modo claro/escuro, preferência da inbox e diagnóstico do
  sistema (workers, modelo rembg, caminhos, CLI equivalente).

---

## 🚀 Começando

**Requisitos:** Python 3.12+ e [uv](https://docs.astral.sh/uv/) · Node.js 20+ e npm ·
Linux, macOS ou Windows. A IA usa `rembg` 2.x em CPU e baixa `bria-rmbg` (~1 GB) para
`~/.rembg/models/` na primeira execução.

```bash
# dependências + frontend
uv sync --dev
cd web && npm install && npm run build && cd ..

# servidor web local (http://127.0.0.1:8010)
uv run remove-bg serve --open

# alternativas
./run.sh                         # Linux/macOS (compila o frontend se precisar)
Executar_remove_bg.bat           # Windows
```

Opções de `serve`: `--port 8010`, `--host 127.0.0.1`, `--open`, `--base app/`,
`--data-dir data/`, `--web-dir web/dist`, `--workers` (padrão `min(4, CPU-1)`).

**Acesso pelo celular (mesma rede Wi-Fi):**

```bash
uv run remove-bg serve --host 0.0.0.0 --port 8010 --open
```

Abra `http://<IP-da-máquina>:8010`. ⚠️ Sem autenticação: use só em rede local confiável.

**Desenvolvimento do frontend:**

```bash
uv run remove-bg serve --port 8010   # terminal 1
cd web && npm run dev                # terminal 2 (Vite em 5173 com proxy /api)
```

---

## ⌨️ CLI

Todos os comandos usam o mesmo núcleo e a mesma inbox `app/images/`. Detalhes em `--help`.

| Comando | Para que serve | Exemplo |
| --- | --- | --- |
| `rmbg` | Remover fundo | `uv run rmbg --type ai` |
| `cmpss` | Comprimir/converter | `uv run cmpss --format webp --quality 80` |
| `anlz-cmpss` | Analisar imagens sem alterar | `uv run anlz-cmpss` |
| `fmt-avt` | Gerar avatar ≤ limite KB | `uv run fmt-avt --max-size 500` |
| `img2svg` | Vetorizar SVG | `uv run img2svg --mode outline --colormode color` |

```bash
uv run rmbg --type color --color white --tolerance 25
uv run rmbg --type auto
uv run cmpss --keep-format --lossless
uv run fmt-avt --keep-format
uv run img2svg --mode outline --preset excellent --colormode binary
uv run img2svg --mode centerline --threshold 128 --invert --stroke-width 4
uv run img2svg entrada.png -o saida.svg --no-preserve-original
```

---

## ⚙️ Como funciona

- **Backend** — FastAPI + Uvicorn em `127.0.0.1:8010`; SQLite (`data/remove_bg.db`, WAL)
  para jobs, itens, eventos e ajustes. Sem shell: só bibliotecas Python e processos
  controlados.
- **Workers** — pool persistente de processos (`multiprocessing`, `spawn`), cada worker
  com sua própria fila. Limites por lane: `remove_bg_ai = 1`, `vectorize = 2`,
  `vectorize_centerline = 2`, demais até o total de workers.
- **Jobs** — estados `queued → running → completed | partial | failed | cancelled`
  (com `paused` e `cancelling`). Estado persistido: jobs interrompidos são recuperados no
  restart e itens concluídos nunca são reprocessados.
- **Tempo real** — SSE em `/api/jobs/{id}/events` com replay por `Last-Event-ID`/`after`,
  heartbeat e polling de segurança. Retomar/repetir inicia novo ciclo de tempo e ignora
  eventos terminais de ciclos antigos.
- **Cancelamento** — normal deixa o item atual terminar; forçado encerra o worker dono da
  tarefa e o orquestrador o recria; cancelar job terminal é idempotente.
- **Watchdog** — worker morto é substituído; item sem heartbeat por 60s falha; tarefa sem
  `started` em 15s falha e o worker é recriado.
- **Segurança local** — extensões/tamanho/Pillow validados, limite de pixels, nomes
  sanitizados, contenção de caminho (anti path traversal), SVG servido com CSP `sandbox`.

<details>
<summary><strong>Banco de dados</strong></summary>

| Tabela | Conteúdo |
| --- | --- |
| `jobs` | ferramenta, parâmetros JSON, status, contadores, `cancel_requested`, timestamps, erro |
| `job_items` | entrada, original, saída, status, etapa/índice/total, tentativas, pid, métricas, duração |
| `job_events` | trilha append-only (`seq`) para SSE e logs |
| `settings` | `theme`, `color_mode`, `keep_in_inbox` |

</details>

<details>
<summary><strong>API HTTP</strong></summary>

| Área | Rotas |
| --- | --- |
| Saúde e ajustes | `GET /api/health` · `GET/PUT /api/settings` |
| Inbox | `GET /api/inbox` · `POST /api/uploads` · `GET/DELETE /api/inbox/{nome}` |
| Análise | `POST /api/analyze` |
| Jobs | `POST /api/jobs` · `GET /api/jobs` · `GET /api/jobs/active` · `GET /api/jobs/{id}` · `GET /api/jobs/{id}/events` (SSE) · `POST /api/jobs/{id}/{pause,resume,cancel,retry}` · `GET /api/jobs/{id}/download` |
| Arquivos | `GET /api/files?category=&date=` · `GET/DELETE /api/files/{category}/{date}/{name}` |

`GET /api/jobs/{id}` inclui `items[]`, `logs[]` e `last_event_seq`.
`POST /api/jobs` aceita `{tool, params, files?, keep_in_inbox?}`:

- `remove_bg`: `type: auto|ai|color`, `color`, `tolerance`
- `compress`: `quality`, `format: auto|webp|jpg|jpeg|png`, `keep_format`, `lossless`
- `avatar`: `max_size` (KB), `keep_format`
- `vectorize`: `mode: outline|centerline` (+ `colormode`, `preset`, `hierarchical`,
  `upscale`, overrides; ou `threshold`, `invert`, `stroke_width`)

</details>

---

## 🎨 Temas e frontend

- **React 19 + TypeScript + Vite 8 + Tailwind CSS v4 + shadcn/ui**, com **motion** para
  animações e um único CSS em `web/src/index.css`.
- **6 temas TweakCN**: Claude (padrão), Vercel, Catppuccin, Modern Minimal, Northern
  Lights e Darkmatter, com modo claro/escuro em **Ajustes → Aparência**.
- Tema padrão gerenciado pelo CLI do shadcn/TweakCN; demais em `web/src/lib/themes.ts`.
- Animações de colapso/expansão (altura + fade + escala) e `prefers-reduced-motion`
  respeitado.

---

## 🧪 Testes e CI

```bash
uv run pytest                                # 33 testes
uv run ruff check app tests --select F,E9
cd web && npm run build                      # tsc --noEmit + vite build
```

- Testes usam imagens sintéticas e diretórios temporários; a IA do rembg não é baixada.
- Cobertura: processor, vectorizer, filesystem, API, scheduler e SSE (pausa, cancelamento
  forçado, retomada, retry, replay, path traversal, upload).
- **GitHub Actions** em `.github/workflows/tests.yml`: matriz
  **Ubuntu / Windows / macOS** com uv, Node, build do frontend, pytest e lint.
- Capturas de tela geradas/validadas com **Playwright** (desktop 1440×900 e mobile
  390×844).

---

## 📁 Estrutura

```text
remove-bg/
├── app/
│   ├── config.py / fs.py          # caminhos, inbox, arquivamento, nomes com timestamp
│   ├── processor.py / vectorizer.py  # rembg/cor, compressão, avatar, análise, SVG
│   ├── worker.py / scheduler.py   # workers, filas, jobs, pausa/cancelamento/watchdog
│   ├── db.py / migrations.py      # SQLite, migração de avatares
│   ├── events.py / presenters.py  # broker SSE, resumo/progresso/ETA
│   ├── server.py / cli.py / main.py  # FastAPI, `remove-bg serve`, comandos CLI
│   └── images|originals|no-bg|compressed|avatars|vectorized/  # runtime (gitignored)
├── web/src/
│   ├── features/                  # StudioView, JobsView, GalleryView, SettingsView, AnalyzePanel
│   ├── components/                # JobTracker, CollapsibleContent, ToolBadge, ui/ (shadcn)
│   ├── hooks/useJobDetail.ts      # SSE + polling + reconexão
│   ├── lib/                       # api, format, recommend, themes TweakCN
│   └── index.css                  # único CSS (Tailwind v4 + tema Claude)
├── docs/screenshots/              # capturas da UI geradas com Playwright
├── tests/                         # pytest
├── .github/workflows/tests.yml
├── run.sh / Executar_remove_bg.bat
├── pyproject.toml / uv.lock / web/package.json / web/package-lock.json
└── README.md
```

---

## ⚠️ Limitações

- `auto` só detecta fundo quase branco; para fundos escuros/coloridos use `color`.
- Remoção por cor é global por pixel (sem flood-fill) e não suaviza bordas.
- IA roda em CPU e baixa o modelo na primeira execução.
- `fmt-avt --keep-format` com PNG pode não atingir o limite em KB (qualidade não se aplica a PNG).
- Entrada raster limitada a PNG/JPG/JPEG/WebP (saída SVG só em `img2svg`/Vetorizar).
- Sem autenticação: não exponha a porta à internet. O banco e arquivos são locais e não
  versionados.

---

## 📄 Licença

MIT — uso pessoal e comercial livre.
