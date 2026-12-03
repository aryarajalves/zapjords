from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator


MAX_TAG_LENGTH = 25


def _clean_string_list(items: List[str]) -> List[str]:
    result: List[str] = []
    seen = set()
    for item in items or []:
        if not isinstance(item, str):
            continue
        clean = item.strip()
        if not clean:
            continue
        if clean.lower() not in seen:
            seen.add(clean.lower())
            result.append(clean)
    return result


class ChatAutoTagRuleCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    keywords: List[str] = Field(..., min_length=1, max_length=30)
    match_type: Literal["contains", "exact", "starts_with"] = "contains"
    trigger_scope: Literal["any_message", "first_message"] = "any_message"
    conversation_labels: List[str] = Field(default_factory=list, max_length=15)
    contact_tags: List[str] = Field(default_factory=list, max_length=15)
    assign_user_id: Optional[int] = Field(default=None, ge=1)
    assign_only_if_unassigned: bool = True
    is_active: bool = True

    @field_validator("name")
    @classmethod
    def check_name(cls, v: str) -> str:
        clean = v.strip()
        if not clean:
            raise ValueError("Nome da regra é obrigatório.")
        return clean

    @field_validator("keywords")
    @classmethod
    def check_keywords(cls, v: List[str]) -> List[str]:
        return _clean_string_list(v)

    @field_validator("conversation_labels", "contact_tags")
    @classmethod
    def check_tags_length(cls, v: List[str]) -> List[str]:
        return _clean_string_list(v)


class ChatAutoTagRuleUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    keywords: Optional[List[str]] = Field(default=None, min_length=1, max_length=30)
    match_type: Optional[Literal["contains", "exact", "starts_with"]] = None
    trigger_scope: Optional[Literal["any_message", "first_message"]] = None
    conversation_labels: Optional[List[str]] = Field(default=None, max_length=15)
    contact_tags: Optional[List[str]] = Field(default=None, max_length=15)
    assign_user_id: Optional[int] = Field(default=None, ge=1)
    clear_assign_user: bool = False
    assign_only_if_unassigned: Optional[bool] = None
    is_active: Optional[bool] = None

    @field_validator("name")
    @classmethod
    def check_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        clean = v.strip()
        if not clean:
            raise ValueError("Nome da regra não pode ficar vazio.")
        return clean

    @field_validator("keywords")
    @classmethod
    def check_keywords(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is None:
            return None
        return _clean_string_list(v)

    @field_validator("conversation_labels", "contact_tags")
    @classmethod
    def check_tags_length(cls, v: Optional[List[str]]) -> Optional[List[str]]:
        if v is None:
            return None
        return _clean_string_list(v)
