from typing import Optional, List
from pydantic import BaseModel, Field, field_validator


class EmailConfigSchema(BaseModel):
    provider: str = Field(default="brevo", description="brevo, ses, resend, smtp, direct")
    brevo_api_key: Optional[str] = None
    aws_access_key_id: Optional[str] = None
    aws_secret_access_key: Optional[str] = None
    aws_region: Optional[str] = "us-east-1"
    resend_api_key: Optional[str] = None
    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = 587
    smtp_user: Optional[str] = None
    smtp_password: Optional[str] = None
    smtp_encryption: Optional[str] = "tls"
    from_email: str
    from_name: Optional[str] = "ZapVoice"


class TestEmailPayload(BaseModel):
    to_email: str


class EmailTemplateSchema(BaseModel):
    name: str
    subject: str
    body_html: str
    auto_create_invite: Optional[bool] = True
    bussola_auto_create_invite: Optional[bool] = True
    invite_role: Optional[str] = "aluno"
    invite_duration_hours: Optional[int] = 0
    invite_course_access: Optional[List[dict]] = None
    bussola_invite_role: Optional[str] = "client"
    bussola_validity_type: Optional[str] = "never"
    bussola_custom_api_key: Optional[str] = None
    bussola_access_days: Optional[int] = None
    bussola_request_limit_mode: Optional[str] = "strict"
    bussola_max_total_requests: Optional[int] = None
    bussola_daily_request_limit: Optional[int] = None
    bussola_allow_multiple_profiles: Optional[bool] = False
    bussola_max_extra_profiles: Optional[int] = None

    @field_validator("auto_create_invite", "bussola_auto_create_invite", mode="before")
    @classmethod
    def validate_auto_create_toggles(cls, v):
        if v is None:
            return True
        if isinstance(v, bool):
            return v
        if isinstance(v, str):
            return v.strip().lower() in ["true", "1", "yes", "sim"]
        if isinstance(v, (int, float)):
            return bool(v)
        return True

    @field_validator("bussola_allow_multiple_profiles", mode="before")
    @classmethod
    def validate_bussola_allow_multiple_profiles(cls, v):
        if isinstance(v, bool):
            return v
        if isinstance(v, str):
            return v.strip().lower() in ["true", "1", "yes", "sim"]
        if isinstance(v, (int, float)):
            return bool(v)
        return False

    @field_validator(
        "bussola_access_days",
        "bussola_max_total_requests",
        "bussola_daily_request_limit",
        "bussola_max_extra_profiles",
        mode="before",
    )
    @classmethod
    def validate_bussola_optional_positive_ints(cls, v):
        if v is None or v == "" or str(v).strip().lower() in ["none", "null", "undefined"]:
            return None
        try:
            parsed = int(v)
            return parsed if parsed >= 1 else None
        except (TypeError, ValueError):
            return None

    @field_validator("bussola_request_limit_mode", mode="before")
    @classmethod
    def validate_bussola_request_limit_mode(cls, v):
        if isinstance(v, str) and v.strip() in ("strict", "quota_then_daily"):
            return v.strip()
        return "strict"


class EmailBulkSendPayload(BaseModel):
    template_id: int
    title: str
    audience_type: Optional[str] = "tag"  # "tag", "kanban", "manual"
    tag_name: Optional[str] = None
    pipeline_id: Optional[int] = None
    stage_id: Optional[int] = None
    manual_recipients: Optional[List[dict]] = None  # [{"email": "...", "name": "..."}]
    scheduled_at: Optional[str] = None  # ISO 8601 datetime string; se fornecido, agenda o disparo


class ReplyEmailPayload(BaseModel):
    subject: str
    body_html: str


class UnsubscribeConfirmPayload(BaseModel):
    token: str
