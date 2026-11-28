import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.pipeline.chart import ChartSpec
from app.sql.serialize import JsonScalar


class ColumnMeta(BaseModel):
    name: str
    type: str


class AnswerError(BaseModel):
    code: str
    message: str


class AnswerMeta(BaseModel):
    provider: str
    model: str
    attempts: int
    latency_ms: int
    tables_used: list[str]
    prompt_version: str


class UserMessageOut(BaseModel):
    id: uuid.UUID
    role: Literal["user"] = "user"
    content: str
    created_at: datetime


class AnswerMessageOut(BaseModel):
    id: uuid.UUID
    role: Literal["assistant"] = "assistant"
    created_at: datetime
    status: Literal["ok", "error"]
    question: str
    sql: str | None = None
    explanation: str | None = None
    assumptions: list[str] = Field(default_factory=list)
    columns: list[ColumnMeta] = Field(default_factory=list)
    rows: list[list[JsonScalar]] = Field(default_factory=list)
    row_count: int = 0
    truncated: bool = False
    chart_spec: ChartSpec = Field(default_factory=lambda: ChartSpec(type="table"))
    error: AnswerError | None = None
    meta: AnswerMeta


class ColumnDetailOut(BaseModel):
    name: str
    type: str
    description: str | None = None


class TableDetailOut(BaseModel):
    name: str
    description: str | None = None
    row_count: int
    columns: list[ColumnDetailOut] = Field(default_factory=list)


class DatasourceOut(BaseModel):
    id: uuid.UUID
    name: str
    kind: Literal["builtin", "csv"]
    status: Literal["processing", "ready", "failed"]
    error: str | None = None
    created_at: datetime
    tables: list[TableDetailOut] | None = None


class CreateConversationRequest(BaseModel):
    datasource_id: uuid.UUID
    title: str | None = Field(default=None, max_length=200)


class UpdateConversationRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class ConversationOut(BaseModel):
    id: uuid.UUID
    title: str
    datasource_id: uuid.UUID
    created_at: datetime
    updated_at: datetime
    messages: list[UserMessageOut | AnswerMessageOut] | None = None


class QueryRunRequest(BaseModel):
    datasource_id: uuid.UUID
    sql: str = Field(min_length=1, max_length=20000)
    conversation_id: uuid.UUID | None = None


class QueryExplainRequest(BaseModel):
    datasource_id: uuid.UUID
    sql: str = Field(min_length=1, max_length=20000)


class QueryExplainResponse(BaseModel):
    explanation: str


class QueryDownloadRequest(BaseModel):
    datasource_id: uuid.UUID
    sql: str = Field(min_length=1, max_length=20000)


class CreateSavedQueryRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    question: str = Field(min_length=1, max_length=2000)
    sql: str = Field(min_length=1, max_length=20000)
    datasource_id: uuid.UUID


class SavedQueryOut(BaseModel):
    id: uuid.UUID
    title: str
    question: str
    sql: str
    datasource_id: uuid.UUID
    created_at: datetime

    model_config = {"from_attributes": True}
