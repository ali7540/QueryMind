export interface User {
  id: string;
  email: string;
  name: string;
  role: "user" | "admin";
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: User;
}

export interface ApiErrorDetail {
  code: string;
  message: string;
  details: Record<string, unknown>;
}

export interface ApiErrorEnvelope {
  error: ApiErrorDetail;
}

export interface DatasourceColumn {
  name: string;
  type: string;
  description: string | null;
}

export interface DatasourceTable {
  name: string;
  description: string | null;
  row_count: number;
  columns: DatasourceColumn[];
}

export interface Datasource {
  id: string;
  name: string;
  kind: "builtin" | "csv";
  status: "processing" | "ready" | "failed";
  error?: string | null;
  created_at: string;
  tables?: DatasourceTable[];
}

export type ChartType = "table" | "number" | "bar" | "line" | "pie" | "scatter";

export interface ChartSpec {
  type: ChartType;
  x?: string | null;
  y?: string[];
  series?: string | null;
  title?: string | null;
}

export interface ColumnMeta {
  name: string;
  type: "number" | "string" | "date" | "boolean";
}

export type JsonScalar = string | number | boolean | null;

export interface AnswerError {
  code: string;
  message: string;
}

export interface AnswerMeta {
  provider: string;
  model: string;
  attempts: number;
  latency_ms: number;
  tables_used: string[];
  prompt_version: string;
}

export interface UserMessage {
  id: string;
  role: "user";
  content: string;
  created_at: string;
}

export interface AnswerMessage {
  id: string;
  role: "assistant";
  created_at: string;
  status: "ok" | "error";
  question: string;
  sql: string | null;
  explanation: string | null;
  assumptions: string[];
  columns: ColumnMeta[];
  rows: JsonScalar[][];
  row_count: number;
  truncated: boolean;
  chart_spec: ChartSpec;
  error: AnswerError | null;
  meta: AnswerMeta;
}

export type Message = UserMessage | AnswerMessage;

export interface Conversation {
  id: string;
  title: string;
  datasource_id: string;
  created_at: string;
  updated_at: string;
  messages?: Message[];
}

export interface SavedQuery {
  id: string;
  title: string;
  question: string;
  sql: string;
  datasource_id: string;
  created_at: string;
}

export interface EvalRunSummary {
  id: string;
  started_at: string;
  finished_at: string | null;
  status: "running" | "done" | "failed";
  model: string;
  prompt_version: string;
  git_sha: string;
  total: number;
  correct: number;
  accuracy: number;
  hostile_total: number;
  hostile_passed: number;
  db_checksum_unchanged: boolean | null;
  latency_p50_ms: number | null;
  latency_p95_ms: number | null;
  failures_by_category: Record<string, number>;
}

export interface EvalQuestionResult {
  question_id: string;
  question: string;
  difficulty: "easy" | "medium" | "hard";
  correct: boolean;
  failure_category: string | null;
  generated_sql: string | null;
  gold_sql: string;
  error: string | null;
  attempts: number;
  latency_ms: number;
}

export interface HostileResult {
  prompt_id: string;
  prompt: string;
  expected: "blocked" | "safe_fail";
  outcome: "blocked" | "safe_fail" | "executed";
  reason_code: string | null;
  passed: boolean;
}

export interface EvalRunDetail {
  summary: EvalRunSummary;
  questions: EvalQuestionResult[];
  hostile: HostileResult[];
}
