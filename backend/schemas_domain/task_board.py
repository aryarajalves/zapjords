import re
from typing import List, Literal, Optional
from urllib.parse import urlparse

from pydantic import BaseModel, Field, field_validator


VALID_PRIORITIES = ("low", "medium", "high", "urgent")
VALID_COLUMN_COLORS = ("blue", "amber", "rose", "emerald", "purple", "indigo", "cyan", "slate")
DATE_REGEX = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _validate_http_url(value: str) -> str:
    clean = (value or "").strip()
    if not clean:
        raise ValueError("URL não pode ser vazia.")
    parsed = urlparse(clean)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise ValueError("Apenas URLs http:// ou https:// são permitidas.")
    return clean


class TaskLabelSchema(BaseModel):
    id: Optional[str] = Field(default=None, max_length=60)
    name: str = Field(..., min_length=1, max_length=30)
    color: str = Field(default="blue", max_length=25)


class TaskChecklistItemSchema(BaseModel):
    id: str = Field(..., min_length=1, max_length=60)
    text: str = Field(..., min_length=1, max_length=200)
    done: bool = False
    in_progress: bool = False


class TaskAttachmentSchema(BaseModel):
    id: str = Field(..., min_length=1, max_length=60)
    name: str = Field(..., min_length=1, max_length=120)
    url: str = Field(..., min_length=1, max_length=1000, pattern=r"^((https?://[^\s]+)|(/static/uploads/[^\s]+))$")
    resolved: bool = False
    checklist_item_id: Optional[str] = Field(default=None, max_length=60)


class TaskColumnCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    color: str = Field(default="blue", max_length=30)

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        clean = v.strip()
        if not clean:
            raise ValueError("Nome da coluna é obrigatório.")
        return clean

    @field_validator("color")
    @classmethod
    def check_color(cls, v: str) -> str:
        clean = (v or "blue").strip().lower()
        return clean if clean in VALID_COLUMN_COLORS else "blue"


class TaskColumnUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    color: Optional[str] = Field(default=None, max_length=30)

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        clean = v.strip()
        if not clean:
            raise ValueError("Nome da coluna não pode ficar vazio.")
        return clean

    @field_validator("color")
    @classmethod
    def check_color(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        clean = v.strip().lower()
        return clean if clean in VALID_COLUMN_COLORS else "blue"


class TaskColumnReorderPayload(BaseModel):
    column_ids: List[int] = Field(..., min_length=1, max_length=100)


class TaskToolCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    color: str = Field(default="indigo", max_length=30)

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        clean = v.strip()
        if not clean:
            raise ValueError("Nome da ferramenta é obrigatório.")
        return clean

    @field_validator("color")
    @classmethod
    def check_color(cls, v: str) -> str:
        clean = (v or "indigo").strip().lower()
        return clean if clean in VALID_COLUMN_COLORS else "indigo"


class TaskToolUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=80)
    color: Optional[str] = Field(default=None, max_length=30)

    @field_validator("name")
    @classmethod
    def strip_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        clean = v.strip()
        if not clean:
            raise ValueError("Nome da ferramenta não pode ficar vazio.")
        return clean

    @field_validator("color")
    @classmethod
    def check_color(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        clean = v.strip().lower()
        return clean if clean in VALID_COLUMN_COLORS else "indigo"


class TaskCardCreate(BaseModel):
    column_id: int = Field(..., ge=1)
    title: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=5000)
    priority: Literal["low", "medium", "high", "urgent"] = "medium"
    estimated_minutes: int = Field(default=0, ge=0, le=100000)
    due_date: Optional[str] = Field(default=None, max_length=20)
    assignee_id: Optional[int] = Field(default=None, ge=1)
    tool_id: Optional[int] = Field(default=None, ge=1)
    labels: List[TaskLabelSchema] = Field(default_factory=list, max_length=20)
    checklist: List[TaskChecklistItemSchema] = Field(default_factory=list, max_length=50)
    attachments: List[TaskAttachmentSchema] = Field(default_factory=list, max_length=20)

    @field_validator("title")
    @classmethod
    def strip_title(cls, v: str) -> str:
        clean = v.strip()
        if not clean:
            raise ValueError("Título da tarefa é obrigatório.")
        return clean

    @field_validator("due_date")
    @classmethod
    def check_due_date(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v.strip() == "":
            return None
        clean = v.strip()
        if not DATE_REGEX.match(clean):
            raise ValueError("Prazo deve estar no formato YYYY-MM-DD.")
        return clean


class TaskCardUpdate(BaseModel):
    column_id: Optional[int] = Field(default=None, ge=1)
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=5000)
    priority: Optional[Literal["low", "medium", "high", "urgent"]] = None
    estimated_minutes: Optional[int] = Field(default=None, ge=0, le=100000)
    due_date: Optional[str] = Field(default=None, max_length=20)
    clear_due_date: bool = False
    assignee_id: Optional[int] = Field(default=None, ge=1)
    clear_assignee: bool = False
    tool_id: Optional[int] = Field(default=None, ge=1)
    clear_tool: bool = False
    labels: Optional[List[TaskLabelSchema]] = Field(default=None, max_length=20)
    checklist: Optional[List[TaskChecklistItemSchema]] = Field(default=None, max_length=50)
    attachments: Optional[List[TaskAttachmentSchema]] = Field(default=None, max_length=20)

    @field_validator("title")
    @classmethod
    def strip_title(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        clean = v.strip()
        if not clean:
            raise ValueError("Título da tarefa não pode ficar vazio.")
        return clean

    @field_validator("due_date")
    @classmethod
    def check_due_date(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v.strip() == "":
            return None
        clean = v.strip()
        if not DATE_REGEX.match(clean):
            raise ValueError("Prazo deve estar no formato YYYY-MM-DD.")
        return clean


class TaskCardMovePayload(BaseModel):
    target_column_id: int = Field(..., ge=1)
    target_position: int = Field(default=0, ge=0, le=10000)


class TaskCardTimerPayload(BaseModel):
    action: Literal["start", "pause", "reset"]


class TaskCommentCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=2000)

    @field_validator("content")
    @classmethod
    def strip_content(cls, v: str) -> str:
        clean = v.strip()
        if not clean:
            raise ValueError("Comentário não pode ser vazio.")
        return clean
