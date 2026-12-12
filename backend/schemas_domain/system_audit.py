from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class UiAuditErrorItem(BaseModel):
    type: Literal["api", "console", "runtime", "blank_screen"] = "runtime"
    message: str = Field(..., min_length=1, max_length=1000)
    url: Optional[str] = Field(default=None, max_length=500)
    status_code: Optional[int] = Field(default=None, ge=0, le=999)


class UiAuditScreenItem(BaseModel):
    id: str = Field(..., min_length=1, max_length=120)
    label: str = Field(..., min_length=1, max_length=160)
    status: Literal["ok", "error"] = "ok"
    buttons_tested: int = Field(default=0, ge=0, le=500)
    duration_ms: int = Field(default=0, ge=0, le=600000)
    errors: List[UiAuditErrorItem] = Field(default_factory=list, max_length=50)
    entity_id: Optional[str] = Field(default=None, max_length=80)
    entity_title: Optional[str] = Field(default=None, max_length=160)


class UiAuditReportPayload(BaseModel):
    duration_ms: int = Field(default=0, ge=0, le=600000)
    total_screens: int = Field(default=0, ge=0, le=500)
    total_buttons_tested: int = Field(default=0, ge=0, le=5000)
    screens: List[UiAuditScreenItem] = Field(default_factory=list, max_length=200)
