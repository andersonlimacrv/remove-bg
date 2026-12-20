# remove-bg 🔥

<p align="center">
  <img src="logo.png" alt="remove-bg before/after logo" width="300" style="border-radius: 8px;">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-0.2.0-blue" alt="Versão 0.2.0">
  <img src="https://img.shields.io/badge/Python-3.12+-blue?logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/uv-package%20manager-blueviolet" alt="uv">
  <img src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/React-19-61dafb?logo=react&logoColor=white" alt="React">
  <img src="https://img.shields.io/badge/Tailwind%20CSS-v4-38bdf8?logo=tailwindcss&logoColor=white" alt="Tailwind CSS v4">
  <img src="https://img.shields.io/badge/shadcn%2Fui-TweakCN-black" alt="shadcn/ui + TweakCN">
  <img src="https://img.shields.io/badge/License-MIT-green" alt="License">
</p>

Aplicação **local** para remover fundo, comprimir, formatar avatares e vetorizar imagens
para SVG. Tem duas portas de entrada que compartilham o mesmo núcleo em Python:

- **CLI** (`rmbg`, `cmpss`, `anlz-cmpss`, `fmt-avt`, `img2svg`) — o fluxo por scripts de
  sempre, operando sobre `app/images/`.
- **Interface web local** (`remove-bg serve`) — upload por arrastar-e-soltar, formulários
  para cada ferramenta, **jobs em processos paralelos** com progresso em tempo real
  (estilo rastreio de pedido), pausar/retomar/cancelar/forçar cancelamento/repetir falhas,
  galeria de resultados por data e temas do **TweakCN**.

Tudo roda na sua máquina: SQLite local em `data/remove_bg.db`, arquivos organizados em
`app/`, servidor em `127.0.0.1` sem autenticação.

---

## 📸 Capturas de tela

Interface real (tema Claude escuro) capturada com **Playwright** em um servidor
temporário com imagens sintéticas — nenhum dado real do usuário. Os arquivos ficam em
[`docs/screenshots/`](docs/screenshots).

### Estúdio
| Inbox e upload | Ferramenta e parâmetros |
| --- | --- |
| ![Estúdio — Inbox](docs/screenshots/01-estudio.png) | ![Estúdio — Ferramenta](docs/screenshots/02-estudio-ferramenta.png) |
| Miniaturas, seleção por arquivo (ou todos), upload por arrastar-e-soltar e análise. | Abas das 4 ferramentas, parâmetros, cópia na inbox e **Executar**. |

### Análise inteligente
![Estúdio — Análise inteligente](docs/screenshots/03-estudio-analise.png)

Scanner com skeleton/feixe animado e, ao concluir, recomendações por imagem (próximo
passo + alternativas) com **Aplicar recomendação** carregando a ferramenta já configurada.

### Atividade
| Em andamento | Concluída |
| --- | --- |
| ![Atividade — em andamento](docs/screenshots/04-atividade-em-andamento.png) | ![Atividade — concluída](docs/screenshots/05-atividade-concluida.png) |
| Checklist de etapas, percentual, ETA, contadores, arquivos em paralelo e log ao vivo. | Recibo final, itens entregues, miniaturas, métricas e **Baixar ZIP**. |

![Atividade — cancelar job](docs/screenshots/06-cancelar-job.png)

Modal de cancelamento com as opções **Cancelar pendentes** (deixa o item atual terminar)
e **Forçar agora** (encerra o worker dono da tarefa e o recria).

### Resultados
| Galeria por categoria/data | Preview em modal |
| --- | --- |
| ![Resultados — galeria](docs/screenshots/07-resultados.png) | ![Resultados — preview](docs/screenshots/08-resultados-preview.png) |
| Abas Sem fundo, Comprimidos, Avatares, Vetorizados e Originais, com **Baixar**, **Atividade**, **Excluir** e **Visualizar**. | Fundo xadrez para transparência; **Ver atividade**, **Excluir arquivo** e **Baixar arquivo**. |

### Ajustes
![Ajustes — temas e preferências](docs/screenshots/09-ajustes.png)

Temas TweakCN (Claude padrão), modo claro/escuro, preferência de inbox e diagnóstico do
sistema.

### Mobile (390×844)
| Estúdio | Atividade | Arquivos e registro |
| --- | --- | --- |
| ![Mobile — Estúdio](docs/screenshots/10-mobile-estudio.png) | ![Mobile — Atividade](docs/screenshots/11-mobile-atividade.png) | ![Mobile — Arquivos e registro](docs/screenshots/12-mobile-atividade-paineis.png) |
| Inbox em 2 colunas com navegação e upload adaptados. | Hero empilhado, contadores e checklist vertical centralizado. | Painéis colapsáveis com altura mínima de 230px, máxima de 380px e scroll interno. |

---

## ✨ Recursos

### Interface web
- **Estúdio**: inbox com upload múltiplo (drag & drop + progresso), miniaturas, seleção
  por arquivo (ou todos), análise de compressão sem efeitos colaterais, formulários para
  as 4 ferramentas e opção “manter cópia na inbox”.
- **Atividade (tracker de jobs)**: card principal com status, percentual, ETA, cronômetro
  ao vivo, **stepper de etapas**, contadores (total/entregues/falhas/cancelados), pistas
  por arquivo com miniaturas, etapas individuais, métricas e download; **registro em tempo
  real**; recibo final.
- **Controle total do job**: pausar, retomar, cancelar pendentes, **forçar cancelamento**
  (encerra o worker dono da tarefa e o recria), **retomar job cancelado** e **repetir falhas**.
  Após retomar/repetir, a tela reconecta o SSE/polling e ressincroniza o estado mesmo se a
  API responder `409`; cancelar um job já terminal é idempotente (devolve o estado atual).
  O SSE reconecta a partir do último evento já incluído no snapshot (`?after=`), então
  eventos terminais de ciclos antigos não congelam a tela; o tempo decorrido/ETA recomeça
  no novo ciclo (e, ao retomar de uma pausa, o tempo pausado é descontado).
- **Paralelismo real**: pool persistente de processos trabalhadores (contorna o GIL),
  com limites de concorrência por ferramenta (ex.: IA do rembg = 1 por vez; compressão e
  avatar até o número de workers).
- **Retomada após queda/restart**: estado persistido em SQLite; jobs interrompidos voltam
  para a fila e itens já concluídos nunca são reprocessados.
- **Progresso em tempo real**: eventos por etapa persistidos e transmitidos via **SSE**
  (`/api/jobs/{id}/events`) com replay por `Last-Event-ID`/`after`, heartbeat e fallback de
  polling; ETA calculado por velocidade real de conclusão. Jobs retomados/repetidos têm
  ciclos separados: o replay ignora eventos terminais de ciclos anteriores.
- **Resultados**: galeria por categoria/data (sem fundo, comprimidos, **avatares**,
  vetorizados, originais), preview em modal, fundo xadrez para transparência, download
  individual, **excluir arquivo com confirmação** (botão ao lado de visualizar), **Ver
  atividade** (abre o job que gerou o arquivo) e ZIP do job.
- **Ajustes**: 6 temas TweakCN embutidos + modo claro/escuro, preferência de inbox,
  diagnóstico do sistema (workers, rembg/modelo, caminhos, CLI equivalente).
- **Responsivo** (320px+) e acessível (`role=progressbar`, `aria-live`, `prefers-reduced-motion`).

### Ferramentas de imagem
- 🧠 **Remoção de fundo**: `auto` (heurística), `ai` (rembg/ONNX em CPU) ou `color`
  (cor sólida com tolerância; detecção automática da cor da borda).
- 🗜️ **Compressão/conversão**: WebP/JPG/PNG, qualidade, lossless, manter formato;
  arquivos < 50 KB são copiados sem alteração.
- 🔍 **Análise** (`anlz-cmpss` / botão Analisar): transparência, complexidade,
  formato/qualidade sugeridos, redução esperada e trade-offs — sem modificar arquivos.
- 👤 **Avatar**: reduz para até 1024px e converte para WebP (ou mantém formato),
  baixando a qualidade (90 → 10) até caber no limite em KB.
- 🔠 **Vetorização SVG**:
  - `outline` (vtracer): `color`/`binary`, presets `excellent`/`standard`/`draft`,
    `hierarchical` (`stacked`/`cutout`), `upscale` e overrides avançados; preserva
    transparência (chroma-key + recolor de monocromáticos).
  - `centerline` (scikit-image skeleton): traço único com `pathLength="1"`, ideal para
    animação de escrita (`stroke-dasharray`).

---

## 🧰 Requisitos

- Python **3.12+** e [uv](https://docs.astral.sh/uv/) (recomendado; o projeto usa
  `pyproject.toml` PEP 621 + `uv.lock`).
- Node.js **20+** e npm (para compilar o frontend em `web/`).
- GPU não é necessária. A IA usa `rembg` 2.x + `onnxruntime` em CPU; na primeira execução
  o modelo padrão `bria-rmbg` (~1 GB) é baixado para
  `~/.rembg/models/bria-rmbg/bria-rmbg.onnx` (modelos legados em `~/.u2net/` também são
  reconhecidos pelo diagnóstico).
- Linux / macOS / Windows.

---

## 📦 Instalação

```bash
uv sync --dev

# frontend (uma vez, ou após mudar arquivos em web/src)
cd web
npm install
npm run build
cd ..
```

> O `run.sh` / `Executar_remove_bg.bat` compilam o frontend automaticamente se
> `web/dist/index.html` não existir e o npm estiver disponível.

---

## ▶️ Execução

### Interface web local

```bash
uv run remove-bg serve --open
# ou
./run.sh
```

- Por padrão escuta em `http://127.0.0.1:8010/`. Para escolher outra porta use
  `--port <número>` (portas abaixo de 1024 exigem root no macOS/Linux).
- Opções de `serve`: `--host` (padrão `127.0.0.1`), `--port` (padrão `8010`), `--open`, `--base` (diretório
  de trabalho com `images/`, `originals/` etc.; padrão `app/`), `--data-dir` (padrão
  `data/`), `--web-dir` (padrão `web/dist`), `--workers` (nº de processos trabalhadores;
  padrão `min(4, CPU-1)`).

### Acessar pelo celular (mesma rede Wi-Fi)

```bash
uv run remove-bg serve --host 0.0.0.0 --port 8010 --open
```

Depois abra `http://<IP-da-máquina>:8010`. **Atenção:** o app não tem autenticação; use
apenas em rede local confiável e nunca exponha a porta à internet.

### Desenvolvimento do frontend

```bash
# terminal 1 — backend na 8010
uv run remove-bg serve --port 8010
# terminal 2 — Vite em 5173 com proxy /api → 127.0.0.1:8010
cd web && npm run dev
```

`npm run build` roda `tsc --noEmit` e gera `web/dist`, servido pelo FastAPI.

### Launchers nativos

- **Linux/macOS:** `./run.sh` (aceita argumentos extras, ex.: `./run.sh --port 8010`).
- **Windows:** dê dois cliques em `Executar_remove_bg.bat` (usa `uv` se existir; senão
  `py`/`python` com `PYTHONPATH`).

---

## 🖥️ Interface web

### Estúdio
1. Envie imagens (PNG/JPG/JPEG/WebP, até 50 MB cada) por arrastar-e-soltar ou use o que já
   está em `app/images/`.
2. Opcionalmente clique em **Analisar**: abre um painel de escaneamento (com skeleton e
   feixe animado por imagem) e, ao concluir, mostra **sugestões separadas por imagem**:
   transparência, complexidade, formato/qualidade sugeridos e **receitas acionáveis**
   (“Melhor próximo passo” + alternativas, incluindo **Avatar** para qualquer imagem).
   O botão **Aplicar recomendação** seleciona
   aquele arquivo, carrega a ferramenta já configurada e rola até o formulário. Nada é
   alterado durante a análise.
3. Escolha a ferramenta (**Remover fundo**, **Comprimir**, **Avatar**, **Vetorizar**),
   ajuste os parâmetros, decida se mantém cópia na inbox e clique em **Executar**.
   *Por padrão “manter cópia na inbox” vem **ligado**: o original é copiado para
   `originals/` e permanece em `app/images/`; desligue o switch para movê-lo.*
4. Sem seleção, a ferramenta processa todos os arquivos da inbox.

### Atividade (job estilo rastreio de pedido)
- Cabeçalho: ferramenta, `#id`, status, parâmetros, **percentual em destaque** (no bloco
  superior direito, no card **Progresso**, na legenda da barra e em cada arquivo), ETA,
  tempo decorrido, barra de progresso e contadores (Total, Entregues, Falhas, Cancelados
  e **Progresso** por último).
- **Stepper / checklist e contadores**: o corpo do card usa **container queries** e fica
  em duas colunas lado a lado quando o card tem ≥ 384px: à **esquerda** os contadores
  (Total, Entregues, Falhas, Cancelados, **Progresso** por último) empilhados um embaixo
  do outro; à
  **direita** o checklist de etapas na vertical (Recebido → Arquivando original → … →
  Salvando, com conectores e legenda de status), centralizado horizontalmente no painel
  com os círculos alinhados entre si. Em cards mais estreitos (celulares) os
  contadores ficam em 2 colunas e o checklist vem logo abaixo, também vertical. Nada de
  scroll horizontal ou rótulos cortados.
- **Histórico**: cada job aparece com um **badge colorido com ícone da ação**
  (*Remover fundo* âmbar, *Comprimir* azul, *Formatar avatar* violeta, *Vetorizar SVG*
  verde), `#id`, status e parâmetros.
- **Arquivos**: cada arquivo é uma “entrega”, com a miniatura da imagem (sem miniatura
  sobreposta de saída), barra de etapas, **percentual do arquivo**
  (`etapas concluídas / total`), etapa atual, tempo, tentativas, erro e badges de
  métricas. **Clicar na miniatura** (ou no botão *Resultados*) de um item concluído abre
  a galeria na categoria/data correta, destaca o arquivo e abre o preview.
- **Registro**: log estruturado ao vivo com timestamp; ao rolar para cima aparece o botão
  **Ir para o final**.
- **Layout 100dvh adaptativo**: em alturas confortáveis a página Atividade ocupa a
  viewport (cabeçalho + conteúdo) com *Histórico*, *Arquivos* e *Registro em tempo real*
  alinhados pela borda inferior e *Arquivos*/*Registro* com a mesma altura e scroll
  interno. Quando a altura não é suficiente (ex.: 1366×768, 1440×500 ou menos), o
  conteúdo mantém uma altura mínima confortável no desktop (painéis ~305px; no modo
  empilhado valem os limites de 230px a 380/440px abaixo) e a área de Atividade
  ganha **scroll vertical próprio** com barra estilizada (`.app-scrollbar`), guia
  **“Rolar para ver mais”** com gradiente na base (some ao chegar ao fim) e
  *Histórico* acompanha a altura total do conteúdo, alinhado aos painéis, e não há
  rolagem horizontal. O scroll do mouse também encadeia dos painéis internos para o
  scroll da Atividade ao atingir o fim de cada lista.
- **Alturas no modo empilhado (mobile/tablet, < 1024px)**: *Arquivos* e *Registro em
  tempo real* têm altura **mínima de 230px** (a mesma do painel *Histórico*, ~1,5 card)
  e **máxima de 380px** (440px a partir de `sm`). O painel cresce conforme o conteúdo
  entre esses limites — sem espaço em branco sobrando com poucos itens — e ativa o
  scroll interno ao atingir a altura máxima. No desktop (`lg+`) continuam preenchendo a
  altura da linha lado a lado.
- **Margens laterais no modo empilhado**: quando os cards ficam um sobre o outro
  (largura < 1024px), a área rolável ganha margens laterais internas (`26px` no celular,
  `44px` em tablets, `24px` no desktop) por onde é possível rolar com o mouse sem estar
  sobre um card.
- **Botão “Voltar ao topo”**: ao rolar a Atividade além de ~160px aparece um botão
  circular no canto inferior direito; ele rola suavemente de volta ao topo e some quando
  o scroll chega ao início. A pílula **“Rolar para ver mais”** permanece centralizada na
  base enquanto houver conteúdo abaixo.
- **Painéis colapsáveis**: os cabeçalhos de *Arquivos* e *Registro em tempo real* têm um
  botão de chevron para recolher/expandir cada painel, com **animação visível de
  crescimento/recolhimento** (~380ms: altura + fade + leve escala vertical) e chevron
  girando em 300ms. O conteúdo permanece montado (inerte quando recolhido) para animar
  na abertura e no fechamento. Ao recolher, só o cabeçalho fica visível e o outro painel
  mantém a altura cheia; com ambos recolhidos a página encolhe. O botão **Ir para o
  final** do log fica no canto inferior esquerdo do painel.
- **Outros colapsáveis**: *Ajustes avançados* do Vetorizar usa o mesmo componente
  (`CollapsibleContent`), com crescimento de altura + fade/escala; o painel *Análise
  inteligente* também entra/sai com animação de altura + fade/escala (Motion).
- **Controles**:
  - **Pausar**: não agenda novos itens; os em execução terminam; itens restantes ficam
    pendentes.
  - **Retomar**: volta a agendar pendentes (ou cancelados, no caso de job cancelado).
  - **Cancelar pendentes**: cancela o que ainda não começou e deixa os itens em execução
    terminarem; o que já foi concluído é preservado.
  - **Forçar cancelamento**: encerra o processo worker que está executando a tarefa
    (respawn imediato pelo orquestrador) e marca o item como cancelado; itens concluídos
    continuam preservados. Cancelamento normal também descarta tarefas que ainda não
    começaram, evitando itens presos em “Aguardando worker”.
  - **Repetir falhas**: reenfileira apenas itens com status `failed`.
  - **Baixar ZIP**: junta as saídas concluídas do job.
- Mini-tracker flutuante aparece nas demais telas enquanto há job ativo.

### Resultados
- Abas: **Sem fundo**, **Comprimidos**, **Avatares**, **Vetorizados**, **Originais**;
  seletor de data.
- Preview em modal com fundo xadrez para transparência; SVGs servidos com
  `Content-Security-Policy: sandbox`.
- Cada arquivo tem **Baixar**, **Atividade** (quando gerado por um job; leva ao job
  concluído na página Atividade com o item destacado), **Excluir** (com confirmação) e
  **Visualizar**. O modal de preview também oferece **Ver atividade**, **Excluir arquivo**
  e **Baixar arquivo**.
- **Avatares** ficam em `app/avatars/AAAA-MM-DD/` (WebP por padrão). Saídas antigas de
  avatar em `compressed/` são **migradas automaticamente** para `avatars/` no próximo
  início do servidor (idempotente, atualizando `job_items.output_path`).

### Ajustes
- **Temas TweakCN** (Claude padrão, Vercel, Catppuccin, Modern Minimal, Northern Lights,
  Darkmatter) e modo **claro/escuro**; preferência salva em SQLite.
- Status do sistema: versão, Python/SO, workers vivos, modelo rembg em cache, caminhos e
  comandos CLI equivalentes.

---

## 🎨 Temas, Tailwind CSS v4, shadcn/ui e TweakCN

- Frontend: **React 19 + TypeScript + Vite 8 + Tailwind CSS v4** (`@tailwindcss/vite`) +
  **shadcn/ui** (componentes em `web/src/components/ui`) + `lucide-react`, `sonner`,
  `motion`.
- **Arquivo único de CSS:** `web/src/index.css` concentra Tailwind, tokens shadcn
  (`:root` claro e `.dark` escuro), `@theme inline`, base e utilitários próprios
  (`.checkerboard`, shimmer etc.). Não há outros arquivos `.css`.
- O tema padrão (**Claude**, `https://tweakcn.com/r/themes/claude.json`) foi aplicado no
  `index.css` com o CLI do shadcn, seguindo a skill **`tweakcn-themes`**:
  ```bash
  cd web
  npx shadcn@4.24.1 add "https://tweakcn.com/r/themes/claude.json" --yes
  ```
  Os blocos `:root` e `.dark` são mantidos separados (exatamente como o CLI espera) e as
  extensões do projeto ficam em blocos próprios fora deles. `components.json` aponta
  `tailwind.css` para `src/index.css` e os aliases para `@/`.
- Os demais temas TweakCN ficam em `web/src/lib/themes.ts` (variáveis `theme`/`light`/`dark`
  dos registries oficiais) e são aplicados em tempo de execução via variáveis CSS no
  `<html>`; o tema `default` (Claude) apenas alterna a classe `.dark`. O seletor fica em
  **Ajustes → Aparência**.
- Para trocar o tema padrão, rode o comando acima com outro id (ex.: `catppuccin`) e
  ajuste a lista em `themes.ts` se quiser que ele também apareça no seletor.

---

## 🧠 Como funciona

### Pastas e arquivamento
- Inbox: `app/images/` (ou `--base`).
- Originais arquivados por data: `app/originals/AAAA-MM-DD/`.
- Saídas por data: `app/no-bg/`, `app/compressed/`, `app/avatars/`, `app/vectorized/`.
- **Nunca sobrescreve**: saídas levam timestamp curto `HHMMSS` no nome e colisões no
  mesmo segundo ainda ganham sufixo `-1`, `-2`, ...
- Por padrão o original é **copiado** (cópia na inbox ligada): fica em `app/images/` e
  uma cópia vai para `originals/AAAA-MM-DD/`. Desligando “manter cópia na inbox” (ou
  `keep_in_inbox: false`), o original é movido. Itens retomados reutilizam o original já
  arquivado (o arquivo nunca é movido/copiado duas vezes pelo mesmo item).
- Se o original sumiu e o caminho não foi registrado (ex.: queda durante o arquivamento),
  o worker procura pelo nome em `originals/*/`.

### Detalhes de cada ferramenta
- **Remover fundo**
  - `ai`: `rembg.remove()` com o modelo padrão do rembg 2.x (`bria-rmbg`, ONNX em CPU,
    ~1 GB baixado na primeira execução em `~/.rembg/models/`; o progresso do download
    aparece no terminal do servidor e o evento inicial é registrado no log do job).
  - `color`: remove (alpha 0) todos os pixels dentro da tolerância em relação à cor-alvo
    (vetorizado com NumPy). Não faz flood-fill: pixels da mesma cor dentro do sujeito
    também são removidos, e bordas suavizadas podem deixar halo.
  - `auto`: olha os primeiros 200 pixels; se > 65% forem quase brancos (canais > 240),
    usa `color` com cor detectada na borda; caso contrário usa IA. Fundos sólidos escuros
    ou coloridos vão para IA.
  - Saída sempre PNG (`<nome>_HHMMSS_NO_BG.png`) com transparência.
- **Comprimir**: prioridade `keep_format` > `format` > automático (análise por bytes/pixel
  + transparência). JPG achata transparência sobre branco; PNG usa `optimize`; `lossless`
  tem efeito em WebP. Arquivos < 50 KB são copiados sem alteração. Saída em
  `app/compressed/AAAA-MM-DD/<nome>_HHMMSS.<ext>`.
- **Avatar**: `max_size` em KB (padrão 1000), `keep_format`; redimensiona apenas se
  exceder 1024px (LANCZOS). Saída em `app/avatars/AAAA-MM-DD/<nome>_HHMMSS.<ext>
  (também no CLI `fmt-avt`). Com `keep_format` em PNG, a qualidade não reduz o tamanho e o
  limite pode não ser atingido (limitação conhecida).
- **Vetorizar**:
  - `outline`: vtracer (suporta API nova `Config`/`convert_file` do vtracer ≥ 1.0 e a API
    antiga). Presets: excellent (padrão), standard, draft. Transparência: monocromático
    vira binary + recolor na cor dominante; multicolor usa chroma-key magenta removido do
    SVG final (fundo transparente real).
  - `centerline`: binariza (Otsu ou threshold fixo), limpeza morfológica, `skeletonize`,
    traça polylines, simplifica (Douglas-Peucker) e gera `<path>` com `fill="none"`,
    `pathLength="1"` e `stroke-dasharray`. Usa polylines (sem Bézier).
  - SVG mantém as dimensões originais via `viewBox`; saída `app/vectorized/AAAA-MM-DD/<nome>_HHMMSS.svg`.

> **Nomes com timestamp**: todas as saídas levam `HHMMSS` (hora local) antes da extensão
> (e antes de `_NO_BG` no caso de remoção de fundo) para não sobrescrever arquivos gerados
> no mesmo dia. Em colisões dentro do mesmo segundo, o sufixo `-1`, `-2`… ainda é aplicado.
- **Formatos**: entrada PNG/JPG/JPEG/WebP; saída PNG, JPG, WebP ou SVG.

### Motor de jobs
- Orquestrador em thread + **pool persistente de processos** (`multiprocessing`, contexto
  `spawn`); cada worker executa um item por vez, tem **fila própria** (o orquestrador é o
  único dono do despacho; o worker não disputa tarefas com os demais) e envia eventos de
  etapa pela fila de eventos.
- **Lanes e limites**: `remove_bg_ai = 1`, `vectorize = 2`, `vectorize_centerline = 2`,
  `remove_bg` (cor) / `compress` / `avatar` = até o total de workers.
- **Etapas reais por ferramenta** persistidas em `job_items` (`step`, `step_index`,
  `step_total`, `steps`). Percentual do job = média ponderada dos itens (concluídos valem
  1; em execução valem `step_index / step_total`).
- **ETA** = itens restantes ÷ velocidade média observada no job (após ~0,3s e algum
  progresso); antes disso mostra “Calculando…”.
- **Watchdog**: workers que morrem são substituídos (com backoff) e o item falha com
  mensagem clara; itens sem heartbeat por 60s são encerrados e marcados como falha; tarefas
  que não iniciam em 15s (worker não confirma `started`) falham e o worker é recriado.
- **Encerramento limpo** (`SIGINT`/`SIGTERM`): itens em execução voltam a `pending` e o
  job para `queued`; os processos filhos são terminados. No próximo boot os jobs
  pendentes/em execução são recuperados; jobs em `cancelling` têm os restantes cancelados.
- Nenhum comando é executado via shell; o processamento usa apenas bibliotecas Python (ou
  processos filhos controlados pelo `multiprocessing`).

---

## 🗄️ Banco de dados e eventos

SQLite em `data/remove_bg.db` (WAL, `busy_timeout`, schema versionado por
`PRAGMA user_version`; **não** versionado no Git — `data/` está no `.gitignore`).

| Tabela | Conteúdo |
|---|---|
| `jobs` | ferramenta, parâmetros (JSON), status, contadores, `cancel_requested`, timestamps, erro |
| `job_items` | arquivo de entrada, original arquivado, saída, status, etapa atual/índice/total/lista, tentativas, pid do worker, métricas JSON, erro, duração |
| `job_events` | trilha append-only de eventos (`seq` autoincremento) para SSE e logs (`type = log`) |
| `settings` | `theme`, `color_mode`, `keep_in_inbox` (padrão `true`) |

Status de job: `queued → running → (paused ⇄ running) → completed | partial | failed | cancelled`.
Job cancelado pode ser retomado → `queued`; falhas podem ser repetidas (`retry`).

---

## 🔌 API

Base: `http://127.0.0.1:8010` (sem autenticação, uso local).
Erros: `400` validação/pré-condição, `404` não encontrado, `409` estado inválido, `422`
tipo inválido.

| Método e rota | Descrição |
|---|---|
| `GET /api/health` | versão, Python/SO, caminhos, status do rembg/modelo, scheduler/workers, job ativo |
| `POST /api/uploads` | multipart `files` → salva na inbox com nome seguro/deduplicado; retorna `uploaded[]` e `errors[]` |
| `GET /api/inbox` | lista arquivos da inbox com dimensões, tamanho, `modified_at`, `url` |
| `GET /api/inbox/{nome}` | serve a imagem da inbox (`?download=1` força download) |
| `DELETE /api/inbox/{nome}` | remove arquivo da inbox |
| `POST /api/analyze` | `{files?: [nomes]}` → resultado bruto de `analyze_image` por arquivo (sem efeitos); a UI transforma em recomendações por imagem |
| `POST /api/jobs` | `{tool, params, files?, keep_in_inbox?}` → `202` com o job criado |
| `GET /api/jobs?limit=&status=` | histórico (resumos) + lista de ativos |
| `GET /api/jobs/active` | `{job: detalhe | null}` do job ativo mais recente |
| `GET /api/jobs/{id}` | detalhe completo: resumo + `items[]` + `logs[]` + `last_event_seq` (usado para conectar o SSE sem replay antigo) |
| `GET /api/jobs/{id}/events` | **SSE** (`id: seq`, `data: {seq,type,payload,created_at}`); aceita `?after=` ou `Last-Event-ID`; encerra em estado terminal |
| `POST /api/jobs/{id}/pause` | pausa (409 se não estiver `queued`/`running`) |
| `POST /api/jobs/{id}/resume` | retoma job `paused` ou `cancelled` |
| `POST /api/jobs/{id}/cancel` | `{force?: bool}` — cancela pendentes ou força o worker dono da tarefa; idempotente (200) se o job já terminou |
| `POST /api/jobs/{id}/retry` | reenfileira itens `failed` |
| `GET /api/jobs/{id}/download` | ZIP das saídas concluídas do job |
| `GET /api/files?category=&date=` | galeria: categorias `originals`, `no-bg`, `compressed`, `avatars`, `vectorized`; datas e arquivos; cada arquivo inclui `job_id`, `item_id` e `tool` quando gerado/arquivado por um job (senão `null`) |
| `GET /api/files/{category}/{date}/{name}` | serve arquivo (`?download=1`); SVG com CSP sandbox |
| `DELETE /api/files/{category}/{date}/{name}` | exclui o arquivo do disco (galeria) e remove o diretório do dia se ficar vazio |
| `GET /api/settings` / `PUT /api/settings` | preferências (`theme`, `color_mode`, `keep_in_inbox`) |
| `GET /` + `/{path}` | build do frontend (`web/dist`) com fallback SPA |

Parâmetros aceitos em `POST /api/jobs`:
- `remove_bg`: `{type: auto|ai|color, color: auto|white|black|#hex, tolerance: 0-255}`
- `compress`: `{quality: 0-100, format: auto|webp|jpg|jpeg|png, keep_format, lossless}`
- `avatar`: `{max_size: 10-100000 (KB), keep_format}`
- `vectorize`: `{mode: outline|centerline}`; outline: `colormode`, `hierarchical`, `preset`,
  `upscale` (1-8), opcionais `filter_speckle`, `color_precision`, `corner_threshold`,
  `length_threshold`, `path_precision`; centerline: `threshold` (0-255 ou null = Otsu),
  `invert`, `stroke_width` (1-100).

Eventos SSE (`type`): `job` (`{job: resumo}`), `item` (`{job, item}`), `log`
(`{level, message}`). O cliente também mantém polling de segurança a cada 4s.

Segurança local: extensões e tamanho de upload validados, verificação de imagem pelo
Pillow, limite de pixels, sanitização de nomes, contenção de caminho (anti path traversal),
`X-Content-Type-Options: nosniff`, SVG com `Content-Security-Policy: sandbox`, nenhum
upload em diretório fora de `app/images/`.

---

## ⌨️ CLI (continua funcionando)

Todos os comandos operam sobre `app/images/` (originais movidos para
`app/originals/AAAA-MM-DD/`) e aceitam as mesmas opções de antes.

```bash
# remover fundo
uv run rmbg                          # auto
uv run rmbg --type ai                # força IA (rembg)
uv run rmbg --type color --color white --tolerance 25
uv run rmbg --type color --color "#f5f5f5"

# analisar (sem modificar)
uv run anlz-cmpss

# comprimir/converter
uv run cmpss                         # automático
uv run cmpss --quality 75
uv run cmpss --format webp
uv run cmpss --keep-format
uv run cmpss --lossless

# avatar (≤ 1024px, ≤ limite KB; WebP por padrão)
uv run fmt-avt
uv run fmt-avt --max-size 500 --keep-format

# vetorizar (lote na inbox ou arquivo único com -o)
uv run img2svg --mode outline --preset excellent --colormode binary
uv run img2svg --mode outline --preset excellent --colormode color
uv run img2svg --mode centerline --threshold 128 --invert --stroke-width 4
uv run img2svg /caminho/entrada.png -o ./saida.svg --no-preserve-original
```

Opções extras de `img2svg`: `--hierarchical stacked|cutout`, `--filter-speckle`,
`--color-precision`, `--corner-threshold`, `--length-threshold`, `--path-precision`,
`--upscale`. Os comandos aceitam `--help`.

`generate_logo.py` continua sendo um script avulso para gerar o `logo.png` before/after
usando rembg.

---

## 🧪 Testes e qualidade

```bash
uv run pytest                       # 33 testes: processor, vectorizer, fs, API, scheduler e SSE
uv run ruff check app tests --select F,E9
cd web && npm run build             # tsc --noEmit + vite build
```

- Testes de backend usam diretórios temporários e não tocam `app/` nem o banco real.
  A IA do rembg não é baixada nos testes; itens usam estratégia por cor, compressão,
  avatar e vetorização reais em imagens sintéticas.
- Cenários cobertos incluem: pausa/retomada, cancelamento normal e forçado (com respawn
  de worker), regressão `force cancel → resume → cancel normal` sem worker órfão nem item
  preso em “Aguardando worker”, cancelamento idempotente em job terminal, nomes de saída
  com timestamp `HHMMSS`, tempo/SSE reiniciados ao retomar (sem replay do ciclo antigo),
  retry de falhas, recuperação após restart, paralelismo com 2 workers, replay de SSE,
  upload/validação, path traversal e fallback SPA.
- O fluxo de UI (upload, análise, execução, pausa/retomada, cancelamento, vetorização,
  galeria, preview, temas, modo claro e layout mobile) foi validado com
  Playwright/Chromium durante o desenvolvimento; `playwright` fica em `web/package.json`
  como dependência de desenvolvimento. As imagens de `docs/screenshots/` foram geradas
  pelo Playwright em 1440×900 e 390×844 (DPR 2) contra um servidor temporário com
  imagens sintéticas, sem dados reais.
- Scroll e altura da página Atividade foram validados com Playwright em 1440×900,
  1366×768, 1280×700, 1280×600, 1440×500, 1024×500, 390×844 e 844×390: alinhamento das
  bordas, altura mínima dos painéis, scroll interno, guia “Rolar para ver mais”, colapso
  dos painéis, botão “Voltar ao topo”, wheel nas margens e encadeamento de scroll.
- No modo empilhado, alturas de *Arquivos* e *Registro* foram medidas com Playwright em
  390×844 (1 item → 230px; 10 itens → 380px com scroll) e 700×800 (1 item → 230px;
  10 itens → 440px com scroll), além de 1440×900 sem regressão no layout lado a lado.
- As animações de colapso/expansão foram verificadas com Playwright em 390×844,
  700×800 e 1440×900: alturas intermediárias durante ~380ms (ex.: painel de arquivos
  recolhendo de 301px → 50px no desktop e 230/380px → 50px no mobile), sem saltos,
  *Ajustes avançados* (0 → ~154px → 0) e fechamento animado da *Análise inteligente*.
- O hero do job (contadores à esquerda + checklist vertical à direita) foi validado com
  Playwright em 1440×900, 1280×800, 1024×768, 900×800, 700×800, 560×800, 390×844 e
  320×700: duas colunas a partir de 384px de card, empilhado abaixo disso, sem overflow
  horizontal, sem texto cortado e sem erros de console.
- CI em `.github/workflows/tests.yml`: matriz Ubuntu/Windows/macOS com uv + Node, build do
  frontend, pytest e lint crítico. O teste de detecção do modelo rembg simula `HOME` e
  `USERPROFILE` para funcionar também no Windows.

---

## 📁 Estrutura do projeto

```text
remove-bg/
├── app/                      # backend Python
│   ├── config.py             # AppPaths, limites, porta padrão 8010
│   ├── fs.py                 # inbox, arquivamento por data, dedupe de nomes
│   ├── processor.py          # rembg/cor, análise, compressão, avatar (sem prints)
│   ├── vectorizer.py         # outline (vtracer 0.6/1.0) + centerline (skeleton)
│   ├── worker.py             # processo trabalhador + etapas/eventos
│   ├── scheduler.py          # pool de processos, filas, pause/cancel/resume/retry, watchdog
│   ├── db.py                 # SQLite (jobs, itens, eventos, settings)
│   ├── events.py             # broker SSE em memória + persistência
│   ├── migrations.py         # migração idempotente de avatares legados compressed/→avatars/
│   ├── presenters.py         # resumo, progresso, ETA, URLs de preview
│   ├── server.py             # FastAPI (API, SSE, uploads, arquivos, static)
│   ├── cli.py                # `remove-bg serve`
│   ├── main.py               # comandos legados (rmbg, cmpss, anlz-cmpss, fmt-avt, img2svg)
│   └── images|originals|no-bg|compressed|avatars|vectorized/   # runtime (gitignored)
├── web/                      # frontend React + Vite + Tailwind v4 + shadcn
│   ├── index.html / vite.config.ts / tsconfig.json / components.json
│   ├── public/favicon.svg
│   └── src/
│       ├── index.css         # ÚNICO CSS (Tailwind v4 + TweakCN Claude + tokens)
│       ├── lib/              # api, format, themes (TweakCN), utils
│       ├── hooks/useJobDetail.ts
│       ├── components/ui/    # shadcn/ui (button, card, tabs, dialog, select, ...)
│       ├── components/CollapsibleContent.tsx  # colapso animado (altura + fade + escala)
│       ├── components/JobTracker.tsx          # hero, checklist, arquivos, registro, animações
│       └── features/         # StudioView, JobsView, GalleryView, SettingsView, AnalyzePanel
├── docs/screenshots/         # capturas reais da UI geradas com Playwright
├── tests/                    # pytest (conftest, processor, vectorizer, fs, api, scheduler)
├── data/remove_bg.db         # SQLite local (gitignored)
├── run.sh / Executar_remove_bg.bat
├── .github/workflows/tests.yml
├── pyproject.toml / uv.lock  # backend (hatchling + uv)
└── README.md
```

---

## 🛠️ Stack

- **Backend**: Python 3.12+, FastAPI, Uvicorn, Pydantic, SQLite (stdlib), multiprocessing,
  Pillow, NumPy, rembg + onnxruntime, vtracer, scikit-image, scipy, svgwrite.
- **Frontend**: React 19, TypeScript, Vite 8, Tailwind CSS v4 (`@tailwindcss/vite`),
  shadcn/ui (Radix UI), TweakCN (6 temas), lucide-react, sonner, motion, tw-animate-css.
- **Gerenciamento**: uv + hatchling (backend); npm + package-lock (frontend). A migração
  de Poetry para uv manteve o `pyproject.toml` em PEP 621 e todos os console scripts.
- **Testes/CI**: pytest, httpx/TestClient, ruff, Playwright (dev), GitHub Actions.

---

## ⚠️ Limitações conhecidas

- O gráfico de fundo do modo `auto` só detecta fundo quase-branco (não qualquer cor
  sólida); para fundos escuros/coloridos use `--type color` na UI/CLI.
- Remoção por cor é global por pixel (sem flood-fill) e não suaviza bordas.
- IA roda em CPU com o modelo padrão do rembg e baixa o modelo na primeira execução.
- `fmt-avt --keep-format` com PNG pode não atingir o limite de tamanho (qualidade não se
  aplica a PNG).
- Formatos de entrada limitados a PNG/JPG/JPEG/WebP (sem GIF animado, HEIC, AVIF, TIFF).
- Sem autenticação e pensado para uso local em uma máquina; não exponha à internet.
- O banco é local e não versionado; para backup/histórico copie `data/` se desejar.

---

## 📄 Licença

MIT License — uso pessoal e comercial livre.
