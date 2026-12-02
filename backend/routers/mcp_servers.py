from datetime import datetime, timezone
import math
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.deps import get_current_user, get_db, get_validated_client_id
from core.encryption import decrypt_token, encrypt_token
from core.logger import setup_logger
import models
from services.mcp_client_service import mcp_call_tool, mcp_list_tools, validate_mcp_url

logger = setup_logger("mcp_servers_router")
router = APIRouter(prefix="/mcp-servers", tags=["MCP Servers"])


class McpServerCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    url: str = Field(..., min_length=1, max_length=500)
    auth_type: Literal["none", "api_key", "bearer"] = "api_key"
    auth_header: Optional[str] = Field("X-API-Key", max_length=100)
    auth_token: Optional[str] = Field(None, max_length=2000)
    timeout_seconds: int = Field(15, ge=3, le=60)
    is_active: bool = True


class McpServerUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    url: Optional[str] = Field(None, min_length=1, max_length=500)
    auth_type: Optional[Literal["none", "api_key", "bearer"]] = None
    auth_header: Optional[str] = Field(None, max_length=100)
    auth_token: Optional[str] = Field(None, max_length=2000)
    clear_auth_token: bool = False
    timeout_seconds: Optional[int] = Field(None, ge=3, le=60)
    is_active: Optional[bool] = None


class McpToolCallRequest(BaseModel):
    tool_name: str = Field(..., min_length=1, max_length=120)
    arguments: Dict[str, Any] = Field(default_factory=dict)


def _mask_token_preview(encrypted: Optional[str]) -> Optional[str]:
    if not encrypted:
        return None
    raw = decrypt_token(encrypted) or ""
    if not raw:
        return None
    if len(raw) <= 4:
        return "****"
    return f"****{raw[-4:]}"


def _serialize_server(srv: models.McpServer) -> Dict[str, Any]:
    return {
        "id": srv.id,
        "client_id": srv.client_id,
        "name": srv.name,
        "url": srv.url,
        "auth_type": srv.auth_type,
        "auth_header": srv.auth_header,
        "has_auth_token": bool(srv.auth_token_encrypted),
        "token_preview": _mask_token_preview(srv.auth_token_encrypted),
        "timeout_seconds": srv.timeout_seconds,
        "is_active": srv.is_active,
        "cached_tools": srv.cached_tools or [],
        "last_synced_at": srv.last_synced_at.isoformat() if srv.last_synced_at else None,
        "last_error": srv.last_error,
        "created_at": srv.created_at.isoformat() if srv.created_at else None,
        "updated_at": srv.updated_at.isoformat() if srv.updated_at else None,
    }


@router.get("")
def list_mcp_servers(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Lista servidores MCP externos do cliente com paginação real no banco."""
    query = db.query(models.McpServer).filter(models.McpServer.client_id == client_id)
    total = query.count()
    total_pages = max(1, math.ceil(total / limit)) if total > 0 else 1
    rows = (
        query.order_by(models.McpServer.created_at.desc(), models.McpServer.id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )
    return {
        "items": [_serialize_server(r) for r in rows],
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages,
    }


@router.post("", status_code=201)
def create_mcp_server(
    payload: McpServerCreate,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Cadastra um novo servidor MCP externo (Streamable HTTP) para o cliente."""
    try:
        validated_url = validate_mcp_url(payload.url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    encrypted = encrypt_token(payload.auth_token.strip()) if payload.auth_token and payload.auth_token.strip() else None

    srv = models.McpServer(
        client_id=client_id,
        name=payload.name.strip(),
        url=validated_url,
        auth_type=payload.auth_type,
        auth_header=(payload.auth_header or "X-API-Key").strip(),
        auth_token_encrypted=encrypted,
        timeout_seconds=payload.timeout_seconds,
        is_active=payload.is_active,
    )
    db.add(srv)
    db.commit()
    db.refresh(srv)
    logger.info(f"🔌 [MCP_SERVER] Servidor '{srv.name}' (#{srv.id}) criado para cliente {client_id}")
    return _serialize_server(srv)


@router.put("/{server_id}")
def update_mcp_server(
    server_id: int,
    payload: McpServerUpdate,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Atualiza configurações de um servidor MCP externo."""
    srv = db.query(models.McpServer).filter(
        models.McpServer.id == server_id,
        models.McpServer.client_id == client_id,
    ).first()
    if not srv:
        raise HTTPException(status_code=404, detail="Servidor MCP não encontrado.")

    if payload.url is not None:
        try:
            srv.url = validate_mcp_url(payload.url)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    if payload.name is not None:
        srv.name = payload.name.strip()
    if payload.auth_type is not None:
        srv.auth_type = payload.auth_type
    if payload.auth_header is not None:
        srv.auth_header = payload.auth_header.strip() or "X-API-Key"
    if payload.clear_auth_token:
        srv.auth_token_encrypted = None
    elif payload.auth_token is not None and payload.auth_token.strip():
        srv.auth_token_encrypted = encrypt_token(payload.auth_token.strip())
    if payload.timeout_seconds is not None:
        srv.timeout_seconds = payload.timeout_seconds
    if payload.is_active is not None:
        srv.is_active = payload.is_active

    db.commit()
    db.refresh(srv)
    logger.info(f"✏️ [MCP_SERVER] Servidor '{srv.name}' (#{srv.id}) atualizado para cliente {client_id}")
    return _serialize_server(srv)


@router.delete("/{server_id}")
def delete_mcp_server(
    server_id: int,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Remove um servidor MCP externo do cliente."""
    srv = db.query(models.McpServer).filter(
        models.McpServer.id == server_id,
        models.McpServer.client_id == client_id,
    ).first()
    if not srv:
        raise HTTPException(status_code=404, detail="Servidor MCP não encontrado.")

    db.delete(srv)
    db.commit()
    logger.info(f"🗑️ [MCP_SERVER] Servidor #{server_id} removido do cliente {client_id}")
    return {"status": "success", "message": "Servidor MCP removido com sucesso."}


@router.post("/{server_id}/sync")
async def sync_mcp_server_tools(
    server_id: int,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Conecta ao servidor MCP (Streamable HTTP) e sincroniza as tools disponíveis."""
    srv = db.query(models.McpServer).filter(
        models.McpServer.id == server_id,
        models.McpServer.client_id == client_id,
    ).first()
    if not srv:
        raise HTTPException(status_code=404, detail="Servidor MCP não encontrado.")

    try:
        tools = await mcp_list_tools(srv)
        srv.cached_tools = tools
        srv.last_synced_at = datetime.now(timezone.utc)
        srv.last_error = None
        db.commit()
        db.refresh(srv)
        logger.info(f"🔄 [MCP_SYNC] {len(tools)} ferramenta(s) sincronizada(s) em '{srv.name}' (#{srv.id})")
        return {"server": _serialize_server(srv), "tools": tools}
    except Exception as exc:
        srv.last_error = str(exc)
        db.commit()
        logger.error(f"❌ [MCP_SYNC] Falha ao sincronizar '{srv.name}' (#{srv.id}): {exc}")
        raise HTTPException(status_code=502, detail=f"Falha ao conectar no servidor MCP: {exc}")


@router.post("/{server_id}/call-tool")
async def call_mcp_server_tool(
    server_id: int,
    payload: McpToolCallRequest,
    client_id: int = Depends(get_validated_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Executa uma ferramenta MCP sob demanda (ex.: listar cursos para preencher dropdown na UI)."""
    srv = db.query(models.McpServer).filter(
        models.McpServer.id == server_id,
        models.McpServer.client_id == client_id,
        models.McpServer.is_active == True,
    ).first()
    if not srv:
        raise HTTPException(status_code=404, detail="Servidor MCP não encontrado ou inativo.")

    try:
        result = await mcp_call_tool(srv, payload.tool_name, payload.arguments)
        return {"success": True, "result": result}
    except Exception as exc:
        logger.error(f"❌ [MCP_CALL_TOOL] Falha ao chamar '{payload.tool_name}' em '{srv.name}': {exc}")
        raise HTTPException(status_code=502, detail=f"Falha ao executar ferramenta MCP: {exc}")
