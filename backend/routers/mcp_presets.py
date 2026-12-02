from datetime import datetime, timezone
import math
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.deps import get_current_user, get_db, get_validated_client_id
from core.logger import setup_logger
import models
from routers.chat.message_template_routes import send_chat_template
from services.mcp_client_service import McpExecutionError, execute_mapping_mcp_actions
from services.webhooks_utils import replace_variables_in_string

logger = setup_logger("mcp_presets_router")
router = APIRouter(prefix="/mcp-presets", tags=["MCP Presets"])


class McpActionItemSchema(BaseModel):
    enabled: bool = True
    server_id: int = Field(..., ge=1)
    tool_name: str = Field(..., min_length=1, max_length=120)
    output_prefix: Optional[str] = Field(None, max_length=80)
    arguments: Dict[str, Any] = Field(default_factory=dict)


class McpPresetCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    description: Optional[str] = Field(None, max_length=300)
    mcp_actions: List[McpActionItemSchema] = Field(..., min_length=1)
    default_delivery_mode: Literal["template", "free_message", "note_only"] = "template"
    template_name: Optional[str] = Field(None, max_length=150)
    template_language: Optional[str] = Field("pt_BR", max_length=20)
    template_variables: Optional[List[str]] = None
    free_message_template: Optional[str] = Field(None, max_length=4000)
    save_private_note: bool = True
    is_active: bool = True


class McpPresetUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=120)
    description: Optional[str] = Field(None, max_length=300)
    mcp_actions: Optional[List[McpActionItemSchema]] = None
    default_delivery_mode: Optional[Literal["template", "free_message", "note_only"]] = None
    template_name: Optional[str] = Field(None, max_length=150)
    template_language: Optional[str] = Field(None, max_length=20)
    template_variables: Optional[List[str]] = None
    free_message_template: Optional[str] = Field(None, max_length=4000)
    save_private_note: Optional[bool] = None
    is_active: Optional[bool] = None


class McpChatExecuteRequest(BaseModel):
    preset_id: Optional[int] = Field(None, ge=1)
    mcp_actions: Optional[List[McpActionItemSchema]] = None
    contact_name: str = Field(..., min_length=1, max_length=150)
    contact_email: str = Field(..., min_length=3, max_length=255)
    contact_phone: Optional[str] = Field(None, max_length=40)
    delivery_mode: Literal["template", "free_message", "note_only"] = "template"
    template_name: Optional[str] = Field(None, max_length=150)
    template_language: str = Field("pt_BR", max_length=20)
    template_variables: List[str] = Field(default_factory=list)
    free_message_text: Optional[str] = Field(None, max_length=4000)
    save_private_note: bool = True


def _require_admin(current_user: models.User) -> None:
    if getattr(current_user, "role", None) not in ("admin", "super_admin"):
        raise HTTPException(
            status_code=403,
            detail="Apenas administradores podem gerenciar presets de combos MCP.",
        )


def _serialize_preset(preset: models.McpPreset) -> Dict[str, Any]:
    return {
        "id": preset.id,
        "client_id": preset.client_id,
        "name": preset.name,
        "description": preset.description,
        "mcp_actions": preset.mcp_actions or [],
        "default_delivery_mode": preset.default_delivery_mode,
        "template_name": preset.template_name,
        "template_language": preset.template_language,
        "template_variables": preset.template_variables or [],
        "free_message_template": preset.free_message_template,
        "save_private_note": preset.save_private_note,
        "is_active": preset.is_active,
        "created_by_user_id": preset.created_by_user_id,
        "created_at": preset.created_at.isoformat() if preset.created_at else None,
        "updated_at": preset.updated_at.isoformat() if preset.updated_at else None,
    }


@router.get("")
def list_mcp_presets(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Lista presets de combos MCP do cliente com paginação real no banco."""
    query = db.query(models.McpPreset).filter(models.McpPreset.client_id == client_id)
    total = query.count()
    total_pages = max(1, math.ceil(total / limit)) if total > 0 else 1
    rows = (
        query.order_by(models.McpPreset.name.asc(), models.McpPreset.id.asc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )
    return {
        "items": [_serialize_preset(r) for r in rows],
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
    }


@router.post("", status_code=201)
def create_mcp_preset(
    payload: McpPresetCreate,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Cria um novo preset de combo MCP (exclusivo para Admin/Super Admin)."""
    _require_admin(current_user)
    preset = models.McpPreset(
        client_id=client_id,
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
        mcp_actions=[act.model_dump() for act in payload.mcp_actions],
        default_delivery_mode=payload.default_delivery_mode,
        template_name=payload.template_name.strip() if payload.template_name else None,
        template_language=payload.template_language or "pt_BR",
        template_variables=payload.template_variables or [],
        free_message_template=payload.free_message_template,
        save_private_note=payload.save_private_note,
        is_active=payload.is_active,
        created_by_user_id=current_user.id,
    )
    db.add(preset)
    db.commit()
    db.refresh(preset)
    logger.info(f"📦 [MCP_PRESET] Preset '{preset.name}' (#{preset.id}) criado por user={current_user.id} (client={client_id})")
    return _serialize_preset(preset)


@router.put("/{preset_id}")
def update_mcp_preset(
    preset_id: int,
    payload: McpPresetUpdate,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Atualiza um preset de combo MCP (exclusivo para Admin/Super Admin)."""
    _require_admin(current_user)
    preset = db.query(models.McpPreset).filter(
        models.McpPreset.id == preset_id,
        models.McpPreset.client_id == client_id,
    ).first()
    if not preset:
        raise HTTPException(status_code=404, detail="Preset MCP não encontrado.")

    data = payload.model_dump(exclude_unset=True)
    if "mcp_actions" in data and payload.mcp_actions is not None:
        data["mcp_actions"] = [act.model_dump() for act in payload.mcp_actions]
    if "name" in data and data["name"]:
        data["name"] = data["name"].strip()
    if "description" in data and data["description"] is not None:
        data["description"] = data["description"].strip() or None
    if "template_name" in data and data["template_name"] is not None:
        data["template_name"] = data["template_name"].strip() or None

    for key, val in data.items():
        setattr(preset, key, val)

    db.commit()
    db.refresh(preset)
    logger.info(f"✏️ [MCP_PRESET] Preset '{preset.name}' (#{preset.id}) atualizado por user={current_user.id}")
    return _serialize_preset(preset)


@router.delete("/{preset_id}")
def delete_mcp_preset(
    preset_id: int,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Remove um preset de combo MCP (exclusivo para Admin/Super Admin)."""
    _require_admin(current_user)
    preset = db.query(models.McpPreset).filter(
        models.McpPreset.id == preset_id,
        models.McpPreset.client_id == client_id,
    ).first()
    if not preset:
        raise HTTPException(status_code=404, detail="Preset MCP não encontrado.")

    db.delete(preset)
    db.commit()
    logger.info(f"🗑️ [MCP_PRESET] Preset #{preset_id} removido por user={current_user.id} (client={client_id})")
    return {"status": "success", "message": "Preset MCP removido com sucesso."}


@router.post("/execute-chat/{conversation_id}")
async def execute_mcp_in_chat(
    conversation_id: int,
    payload: McpChatExecuteRequest,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Executa ações MCP diretamente a partir de uma conversa no Chat,
    com entrega opcional via Template Oficial, Mensagem Livre ou Nota Privada.
    """
    convo = db.query(models.ChatConversation).filter(
        models.ChatConversation.id == conversation_id,
        models.ChatConversation.client_id == client_id,
    ).first()
    if not convo:
        raise HTTPException(status_code=404, detail="Conversa não encontrada.")

    preset = None
    actions_to_run: List[Dict[str, Any]] = []
    if payload.preset_id:
        preset = db.query(models.McpPreset).filter(
            models.McpPreset.id == payload.preset_id,
            models.McpPreset.client_id == client_id,
        ).first()
        if not preset:
            raise HTTPException(status_code=404, detail="Preset MCP não encontrado.")
        actions_to_run = list(preset.mcp_actions or [])
    elif payload.mcp_actions:
        actions_to_run = [act.model_dump() for act in payload.mcp_actions]

    active_actions = [a for a in actions_to_run if a.get("enabled", True)]
    if not active_actions:
        raise HTTPException(status_code=400, detail="Selecione ao menos uma ação MCP ativa para executar.")

    if payload.delivery_mode == "template" and not (payload.template_name or (preset and preset.template_name)):
        raise HTTPException(status_code=400, detail="Selecione o template do WhatsApp para disparar.")

    clean_name = payload.contact_name.strip()
    clean_email = payload.contact_email.strip()
    clean_phone = (payload.contact_phone or convo.phone or "").strip()
    variables: Dict[str, Any] = {
        "name": clean_name,
        "first_name": clean_name.split()[0] if clean_name else "",
        "email": clean_email,
        "phone": clean_phone,
    }

    logger.info(
        f"⚡ [MCP_CHAT] Executando {len(active_actions)} ação(ões) MCP na conversa #{convo.id} "
        f"(client={client_id}, user={current_user.id}, mode={payload.delivery_mode})"
    )

    try:
        await execute_mapping_mcp_actions(db, client_id, active_actions, variables)
    except McpExecutionError as exc:
        logger.error(f"❌ [MCP_CHAT] Falha ao executar MCP na conversa #{convo.id}: {exc}")
        raise HTTPException(status_code=502, detail=str(exc))

    created_password = str(variables.get("mcp_password") or variables.get("senha_compartilhada") or "")
    login_url = next(
        (str(v) for k, v in variables.items() if k.endswith(".login_url") and v),
        "",
    )

    delivery_status = "created_only"
    rendered_message = None

    if payload.delivery_mode == "template":
        tpl_name = payload.template_name or (preset.template_name if preset else None)
        tpl_lang = payload.template_language or (preset.template_language if preset else "pt_BR") or "pt_BR"
        raw_vars = payload.template_variables or (preset.template_variables if preset else []) or []
        resolved_params = [
            {"type": "text", "text": replace_variables_in_string(str(v or ""), {}, variables) or "-"}
            for v in raw_vars
        ]
        components = [{"type": "body", "parameters": resolved_params}] if resolved_params else []
        await send_chat_template(
            conversation_id=convo.id,
            payload={
                "template_name": tpl_name,
                "language": tpl_lang,
                "components": components,
            },
            client_id=client_id,
            current_user=current_user,
            db=db,
        )
        delivery_status = "template_sent"
    elif payload.delivery_mode == "free_message":
        raw_text = (
            payload.free_message_text
            or (preset.free_message_template if preset else None)
            or (
                f"Olá {variables['first_name']}! Seu acesso foi liberado com sucesso:\n"
                f"E-mail: {clean_email}\n"
                f"Senha: {created_password}"
            )
        )
        rendered_message = replace_variables_in_string(raw_text, {}, variables)
        delivery_status = "message_prepared"

    private_note_saved = False
    if payload.save_private_note:
        author = getattr(current_user, "full_name", None) or getattr(current_user, "email", "Operador")
        origin_label = f"Preset '{preset.name}'" if preset else "Execução manual"
        note_body = (
            f"Acessos liberados via MCP ({origin_label}) por {author} | "
            f"E-mail: {clean_email}"
            + (f" | Senha: {created_password}" if created_password else "")
        )
        convo.private_note = note_body
        note_msg = models.ChatMessage(
            conversation_id=convo.id,
            sender_type="system",
            user_id=current_user.id,
            message_type="text",
            content=f"🔒 Anotação Privada: {note_body}",
        )
        db.add(note_msg)
        convo.last_message_content = f"🔒 Nota: {note_body}"
        convo.last_message_at = datetime.now(timezone.utc)
        db.commit()
        private_note_saved = True

    return {
        "success": True,
        "created_credentials": {
            "email": clean_email,
            "password": created_password,
            "login_url": login_url,
        },
        "delivery_mode": payload.delivery_mode,
        "delivery_status": delivery_status,
        "rendered_message": rendered_message,
        "private_note_saved": private_note_saved,
    }
