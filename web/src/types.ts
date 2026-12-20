export type Tool = "remove_bg" | "compress" | "avatar" | "vectorize";

export type JobStatus =
  | "queued"
  | "running"
  | "paused"
  | "cancelling"
  | "completed"
  | "partial"
  | "failed"
  | "cancelled";

export type ItemStatus =
  | "pending"
  | "running"
  | "succeeded"
  | "failed"
  | "cancelled";

export interface JobSummary {
  id: number;
  tool: Tool;
  params: Record<string, unknown>;
  keep_in_inbox: boolean;
  status: JobStatus;
  cancel_requested: boolean;
  total_items: number;
  succeeded: number;
  failed: number;
  cancelled: number;
  pending: number;
  running: number;
  percent: number;
  eta_seconds: number | null;
  elapsed_seconds: number | null;
  current_step: string | null;
  current_item: string | null;
  error: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  updated_at: string;
}

export interface OutputFileRef {
  category: string;
  date: string;
  name: string;
}

export interface JobItem {
  id: number;
  job_id: number;
  position: number;
  tool: Tool;
  input_name: string;
  input_path: string;
  original_path: string | null;
  output_path: string | null;
  status: ItemStatus;
  step: string | null;
  step_index: number;
  step_total: number;
  steps: string[];
  progress: number | null;
  attempts: number;
  worker_pid: number | null;
  metrics: Record<string, unknown> | null;
  error: string | null;
  duration_ms: number | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  updated_at: string;
  input_url: string | null;
  output_url: string | null;
  output_file: OutputFileRef | null;
}

export interface JobLog {
  ts: string;
  level: string;
  message: string;
  item_id?: number | null;
}

export interface JobDetail extends JobSummary {
  items: JobItem[];
  logs: JobLog[];
  /** Último seq de evento incluído neste snapshot (para conectar SSE sem replay antigo). */
  last_event_seq?: number;
}

export interface InboxFile {
  name: string;
  size: number;
  size_kb: number;
  width: number | null;
  height: number | null;
  modified_at: number;
  error: string | null;
  url: string;
}

export interface UploadResponse {
  uploaded: Array<{
    name: string;
    size: number;
    width: number;
    height: number;
    url: string;
  }>;
  errors: Array<{ name: string; error: string }>;
}

export interface AnalyzeResult {
  name: string;
  transparency?: boolean;
  complexity?: string;
  suggested_format?: string;
  suggested_quality?: string | number;
  reason?: string;
  expected_reduction?: string;
  trade_offs?: string[];
  size_kb?: number;
  skip_suggested?: boolean;
  error?: string;
}

export interface GalleryFile {
  name: string;
  category: string;
  date: string;
  size: number;
  size_kb: number;
  width: number | null;
  height: number | null;
  modified_at: number;
  url: string;
  download_url: string;
  job_id?: number | null;
  item_id?: number | null;
  tool?: string | null;
}

export interface GalleryFocus {
  category: string;
  date: string;
  name: string;
  token: number;
}

export interface GalleryResponse {
  category: string;
  dates: string[];
  date: string | null;
  files: GalleryFile[];
}

export interface Settings {
  theme: string;
  color_mode: "dark" | "light";
  keep_in_inbox: boolean;
}

export interface HealthInfo {
  name: string;
  version: string;
  python: string;
  os: string;
  host_default: string;
  port_default: number;
  paths: {
    base: string;
    data_dir: string;
    db_path: string;
    web_dir: string;
    web_built: boolean;
  };
  rembg: {
    available: boolean;
    model_downloaded: boolean;
    model_path: string;
    model_name?: string | null;
    models_found?: string[];
  };
  scheduler: {
    running: boolean;
    max_workers: number;
    alive_workers: number;
    pending_tasks: number;
    running_tasks: number;
    active_jobs: number;
    tool_concurrency: Record<string, number>;
    steps: Record<string, string[]>;
  };
  active_job_id: number | null;
  tools: Tool[];
  max_upload_mb: number;
}
