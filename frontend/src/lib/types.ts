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
