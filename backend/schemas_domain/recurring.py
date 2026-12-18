from pydantic import BaseModel, Field, field_validator
from typing import List, Optional, Any, Dict
from datetime import datetime


class RecurringTriggerBase(BaseModel):
    frequency: str = Field(..., description="'weekly' or 'monthly'", example="weekly")
    days_of_week: Optional[List[dict]] = Field(None, description="e.g. [{'day': 0, 'time': '09:00'}]")
    day_of_month: Optional[List[Any]] = Field(None, description="e.g. [1, 15] ou [{'day': 1, 'time': '10:00'}]")
    scheduled_time: Optional[str] = Field(None, description="HH:mm em UTC (fallback)", example="09:00")

    funnel_id: Optional[int] = None
    template_name: Optional[str] = None
    template_language: str = "pt_BR"
    template_components: Optional[List[dict]] = None

    contacts_list: Optional[List[Any]] = None
    tag: Optional[str] = None
    exclusion_list: Optional[List[str]] = None
    exclusion_tags: Optional[List[str]] = None
    exclusion_tag_mode: Optional[str] = "OR"

    delay_seconds: int = 5
    concurrency_limit: int = 1

    private_message: Optional[str] = None
    private_message_delay: int = 5
    private_message_concurrency: int = 1

    direct_message: Optional[str] = None
    direct_message_params: Optional[List[dict]] = None

    is_active: bool = True
    button_actions: Optional[Dict[str, Any]] = None
    contact_labels: Optional[List[str]] = None
    interaction_filter_days: Optional[int] = None
    created_filter_days: Optional[int] = None
    ab_test_config: Optional[Dict[str, Any]] = None
    abort_on_utility_to_marketing: Optional[bool] = True
    followups: Optional[List[Dict[str, Any]]] = None
    invite_role: Optional[str] = "aluno"
    invite_duration_hours: Optional[int] = 0
    invite_course_access: Optional[List[Dict[str, Any]]] = None
    bussola_invite_role: Optional[str] = "client"
    bussola_validity_type: Optional[str] = "never"
    bussola_access_days: Optional[int] = None
    bussola_request_limit_mode: Optional[str] = "strict"
    bussola_max_total_requests: Optional[int] = None
    bussola_daily_request_limit: Optional[int] = None
    bussola_allow_multiple_profiles: Optional[bool] = False
    bussola_max_extra_profiles: Optional[int] = None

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

    @field_validator('button_actions', mode='before')
    @classmethod
    def parse_button_actions(cls, v):
        if v is None:
            return None
        if isinstance(v, dict):
            return v
        if isinstance(v, list):
            if not v:
                return {}
            return {}
        if isinstance(v, str):
            v_trimmed = v.strip()
            if not v_trimmed:
                return {}
            try:
                import json
                parsed = json.loads(v_trimmed)
                if isinstance(parsed, dict):
                    return parsed
            except:
                pass
            return {}
        return {}


class RecurringTriggerUpdate(BaseModel):
    frequency: Optional[str] = None
    days_of_week: Optional[List[dict]] = None
    day_of_month: Optional[List[Any]] = None
    scheduled_time: Optional[str] = None
    is_active: Optional[bool] = None
    direct_message: Optional[str] = None
    direct_message_params: Optional[List[dict]] = None

    template_name: Optional[str] = None
    template_language: Optional[str] = None
    template_components: Optional[List[dict]] = None
    funnel_id: Optional[int] = None
    exclusion_list: Optional[List[str]] = None
    exclusion_tags: Optional[List[str]] = None
    exclusion_tag_mode: Optional[str] = None
    button_actions: Optional[Dict[str, Any]] = None
    contact_labels: Optional[List[str]] = None
    interaction_filter_days: Optional[int] = None
    created_filter_days: Optional[int] = None
    ab_test_config: Optional[Dict[str, Any]] = None
    abort_on_utility_to_marketing: Optional[bool] = True
    followups: Optional[List[Dict[str, Any]]] = None
    invite_role: Optional[str] = "aluno"
    invite_duration_hours: Optional[int] = 0
    invite_course_access: Optional[List[Dict[str, Any]]] = None
    bussola_invite_role: Optional[str] = "client"
    bussola_validity_type: Optional[str] = "never"
    bussola_access_days: Optional[int] = None
    bussola_request_limit_mode: Optional[str] = "strict"
    bussola_max_total_requests: Optional[int] = None
    bussola_daily_request_limit: Optional[int] = None
    bussola_allow_multiple_profiles: Optional[bool] = False
    bussola_max_extra_profiles: Optional[int] = None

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


class RecurringTriggerCreate(RecurringTriggerBase):
    pass


class RecurringTrigger(RecurringTriggerBase):
    id: int
    client_id: int
    last_run_at: Optional[datetime] = None
    next_run_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class RecurringEventListResponse(BaseModel):
    items: List[RecurringTrigger]
    total: int
