"""
Nós "Criar conta na Comunidade" e "Criar conta no App da Bússola".

Criam a conta do lead via servidor MCP externo já cadastrado (tools/call direto,
sem LLM), com senha gerada pelo ZapVoice, checagem idempotente de conta existente,
retentativa em falhas transitórias e variáveis salvas no `processed_data` do disparo
para uso nas mensagens seguintes ({{comunidade.senha}}, {{bussola.link}}...).
"""
import asyncio
import re
from typing import Any, Dict, Optional

import httpx
from sqlalchemy.orm.attributes import flag_modified

from core.logger import setup_logger
from models.mcp_server import McpServer
from services.mcp_client_service import McpExecutionError, _generate_shared_password, mcp_call_tool
from ..logging import log_node_execution

logger = setup_logger("FunnelEngine.Nodes.McpAccount")

MAX_ATTEMPTS = 3
RETRY_BASE_SECONDS = 2
SHARED_PASSWORD_KEY = "senha_gerada"
EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DUPLICATE_HINTS = ("já existe", "ja existe", "already", "duplicate", "duplicad", "já cadastrad", "ja cadastrad", "em uso", "http 409", "status_code\": 409")
NOT_FOUND_HINTS = ("não encontrado", "nao encontrado", "not found", "404")

PLATFORMS: Dict[str, Dict[str, Any]] = {
    "comunidade": {
        "label": "Comunidade",
        "create_tool": "create_student",
        "lookup_tool": "search_students",
        "reset_tool": "generate_password_reset_link",
        "phone_key": "phone",
        "default_prefix": "comunidade",
    },
    "bussola": {
        "label": "App da Bússola",
        "create_tool": "criar_usuario",
        "lookup_tool": "obter_usuario",
        "reset_tool": "gerar_link_redefinicao_senha",
        "phone_key": "whatsapp",
        "default_prefix": "bussola",
    },
}

NODE_TYPE_PLATFORM = {
    "communityAccountNode": "comunidade",
    "community_account": "comunidade",
    "bussolaAccountNode": "bussola",
    "bussola_account": "bussola",
}


def _is_transient(exc: Exception) -> bool:
    """Falhas de rede, timeout ou HTTP 5xx podem ser repetidas; erros de validação não."""
    if isinstance(exc, (httpx.TimeoutException, httpx.TransportError)):
        return True
    return isinstance(exc, McpExecutionError) and "retornou HTTP 5" in str(exc)


def _matches(exc: Exception, hints) -> bool:
    msg = str(exc).lower()
    return any(h in msg for h in hints)


async def _call_with_retry(server: McpServer, tool: str, args: Dict[str, Any], sleep=asyncio.sleep) -> Dict[str, Any]:
    last_exc: Optional[Exception] = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return await mcp_call_tool(server, tool, args)
        except Exception as exc:
            last_exc = exc
            if not _is_transient(exc) or attempt == MAX_ATTEMPTS:
                raise
            wait = RETRY_BASE_SECONDS * attempt
            logger.warning(f"⚠️ [MCP_ACCOUNT] '{tool}' em '{server.name}' falhou (tentativa {attempt}/{MAX_ATTEMPTS}): {exc}. Nova tentativa em {wait}s.")
            await sleep(wait)
    raise last_exc  # pragma: no cover


def _pick(result: Dict[str, Any], *keys: str) -> Optional[str]:
    """Busca a primeira chave presente no retorno (inclusive dentro de 'user'/'student'/'data')."""
    scopes = [result] + [result.get(k) for k in ("user", "student", "data", "result") if isinstance(result.get(k), dict)]
    for scope in scopes:
        for key in keys:
            val = scope.get(key)
            if val not in (None, ""):
                return str(val)
    return None


async def _find_existing(platform: str, server: McpServer, email: str, sleep=asyncio.sleep) -> Optional[Dict[str, Any]]:
    """Retorna os dados da conta se o e-mail já estiver cadastrado na plataforma."""
    cfg = PLATFORMS[platform]
    if platform == "comunidade":
        res = await _call_with_retry(server, cfg["lookup_tool"], {"search": email, "limit": 5}, sleep)
        for item in res.get("items") or []:
            if isinstance(item, dict) and str(item.get("email", "")).strip().lower() == email.lower():
                return item
        return None
    try:
        res = await _call_with_retry(server, cfg["lookup_tool"], {"email": email}, sleep)
    except McpExecutionError as exc:
        if _matches(exc, NOT_FOUND_HINTS):
            return None
        raise
    found = _pick(res, "email")
    return res if found and found.strip().lower() == email.lower() else None


def _build_course_access(data: Dict[str, Any]) -> list:
    """Prazo por curso (`courseAccess`); nós antigos usam `courseIds` + `accessDuration` único."""
    items = data.get("courseAccess")
    if not isinstance(items, list):
        legacy_duration = (data.get("accessDuration") or "lifetime").strip() or "lifetime"
        items = [{"course_id": cid, "access_duration": legacy_duration} for cid in data.get("courseIds") or []]
    result, seen = [], set()
    for item in items:
        if not isinstance(item, dict):
            continue
        try:
            cid = int(item.get("course_id"))
        except (TypeError, ValueError):
            continue
        if cid in seen:
            continue
        seen.add(cid)
        duration = str(item.get("access_duration") or "lifetime").strip() or "lifetime"
        result.append({"course_id": cid, "access_duration": duration})
    return result


def _build_create_args(platform: str, data: Dict[str, Any], name: str, email: str, phone: str, password: str) -> Dict[str, Any]:
    cfg = PLATFORMS[platform]
    args: Dict[str, Any] = {"name": name, "email": email, "password": password, "generate_reset_link": False}
    if phone:
        args[cfg["phone_key"]] = phone
    if platform == "comunidade":
        course_access = _build_course_access(data)
        if course_access:
            args["course_access"] = course_access
    else:
        args["send_welcome_email"] = False
        try:
            days = int(data.get("accessDays") or 0)
        except (TypeError, ValueError):
            days = 0
        if days > 0:
            args["access_days"] = days
    return args


async def _reset_link(platform: str, server: McpServer, email: str, sleep=asyncio.sleep) -> str:
    cfg = PLATFORMS[platform]
    args = {"student_email": email} if platform == "comunidade" else {"email": email}
    try:
        res = await _call_with_retry(server, cfg["reset_tool"], args, sleep)
    except Exception as exc:
        logger.error(f"❌ [MCP_ACCOUNT] Falha ao gerar link de redefinição em '{server.name}': {exc}")
        return ""
    return _pick(res, "reset_link", "password_reset_link", "link", "url", "reset_url") or ""


def _save_vars(trigger, prefix: str, values: Dict[str, str], extra: Dict[str, Any]) -> None:
    p_data = dict(trigger.processed_data or {}) if isinstance(trigger.processed_data, dict) else {}
    for key, val in values.items():
        p_data[f"{prefix}.{key}"] = val
        p_data[f"{prefix}_{key}"] = val
    p_data.update(extra)
    trigger.processed_data = p_data
    flag_modified(trigger, "processed_data")


async def handle_mcp_account_node(db, trigger, node, apply_vars_func, sleep=asyncio.sleep) -> str:
    """Executa o nó de criação de conta. Retorna 'success', 'exists' (conta já existia) ou 'fail'."""
    node_id = node.get("id")
    data = node.get("data", {}) or {}
    platform = data.get("platform") or NODE_TYPE_PLATFORM.get(node.get("type"), "comunidade")
    cfg = PLATFORMS.get(platform)
    if not cfg:
        log_node_execution(db, trigger, node_id, "failed", f"Plataforma de conta desconhecida: {platform}")
        return "fail"

    label = cfg["label"]
    prefix = (data.get("variablePrefix") or cfg["default_prefix"]).strip() or cfg["default_prefix"]
    done_key = f"_mcp_account_done:{node_id}"
    if isinstance(trigger.processed_data, dict) and trigger.processed_data.get(done_key):
        log_node_execution(db, trigger, node_id, "completed", f"Conta na {label} já processada neste disparo. Seguindo.")
        return "exists" if trigger.processed_data.get(f"{prefix}.ja_existia") == "sim" else "success"

    log_node_execution(db, trigger, node_id, "processing", f"👤 Criando conta na {label}...")

    server = None
    if data.get("serverId"):
        try:
            server = db.query(McpServer).filter(
                McpServer.id == int(data["serverId"]),
                McpServer.client_id == trigger.client_id,
                McpServer.is_active == True,  # noqa: E712
            ).first()
        except (TypeError, ValueError):
            server = None
    if not server:
        log_node_execution(db, trigger, node_id, "failed", f"Servidor MCP da {label} não configurado ou inativo.")
        return "fail"

    # Dados sempre vindos do contato: nome → name, e-mail → email, telefone → phone/whatsapp
    name = apply_vars_func("{{nome}}").strip()
    email = apply_vars_func("{{email}}").strip().lower()
    phone = apply_vars_func("{{telefone}}").strip()
    if "{{" in phone:
        phone = ""
    if not EMAIL_REGEX.match(email):
        log_node_execution(db, trigger, node_id, "failed", f"E-mail do contato ausente ou inválido para criar conta na {label}.")
        return "fail"
    if len(name) < 2 or "{{" in name:
        name = email.split("@")[0]

    access_url = apply_vars_func(data.get("accessUrl") or "").strip()
    p_data = trigger.processed_data if isinstance(trigger.processed_data, dict) else {}
    password = p_data.get(SHARED_PASSWORD_KEY) or _generate_shared_password()

    logger.info(f"🔌 [MCP_ACCOUNT] Trigger {trigger.id} | nó {node_id} | {label} via '{server.name}' (#{server.id})")
    try:
        existing = await _find_existing(platform, server, email, sleep)
        already = existing is not None
        account = existing or {}
        if not already:
            args = _build_create_args(platform, data, name, email, phone, password)
            try:
                account = await _call_with_retry(server, cfg["create_tool"], args, sleep)
            except Exception as exc:
                if _matches(exc, DUPLICATE_HINTS):
                    # A plataforma confirmou que o e-mail já tem conta (ex.: conta admin, que a busca
                    # de alunos não lista). Segue por "Já existe" mesmo sem conseguir consultá-la.
                    logger.info(f"🔁 [MCP_ACCOUNT] {label} informou conta já existente para o e-mail do trigger {trigger.id}.")
                    already = True
                    try:
                        account = await _find_existing(platform, server, email, sleep) or {}
                    except Exception as lookup_exc:
                        logger.warning(f"⚠️ [MCP_ACCOUNT] Conta existente não consultável na {label}: {lookup_exc}")
                        account = {}
                elif _is_transient(exc):
                    # Timeout após criar: confirma se a conta nasceu antes de falhar
                    existing = await _find_existing(platform, server, email, sleep)
                    if not existing:
                        raise
                    account = existing
                else:
                    raise
    except Exception as exc:
        logger.error(f"❌ [MCP_ACCOUNT] Falha ao criar conta na {label} | trigger={trigger.id} nó={node_id}: {exc}")
        log_node_execution(db, trigger, node_id, "failed", f"Falha ao criar conta na {label}: {str(exc)[:300]}")
        return "fail"

    reset_link = await _reset_link(platform, server, email, sleep) if already else ""
    link = access_url or _pick(account, "login_url", "access_url") or reset_link
    values = {
        "email": email,
        "senha": "" if already else password,
        "password": "" if already else password,
        "link": link,
        "link_redefinicao": reset_link,
        "ja_existia": "sim" if already else "nao",
        "id": _pick(account, "id", "user_id", "student_id") or "",
    }
    extra = {done_key: True}
    if not already:
        extra[SHARED_PASSWORD_KEY] = password
    _save_vars(trigger, prefix, values, extra)
    db.commit()

    status_msg = "Conta já existia (enviando link de redefinição)" if already else "Conta criada"
    log_node_execution(
        db, trigger, node_id, "completed",
        f"✅ {status_msg} na {label} para {email}.",
        extra_data={"platform": platform, "email": email, "ja_existia": already, "variable_prefix": prefix},
    )
    logger.info(f"✅ [MCP_ACCOUNT] {status_msg} na {label} | trigger={trigger.id} | ja_existia={already}")
    return "exists" if already else "success"
