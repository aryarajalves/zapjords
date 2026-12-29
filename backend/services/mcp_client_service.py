import ipaddress
import json
import os
import secrets
import socket
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import httpx

from core.encryption import decrypt_token
from core.logger import setup_logger
from models.mcp_server import McpServer
from services.webhooks_utils import replace_variables_in_string

logger = setup_logger("mcp_client")

MAX_MCP_RESPONSE_BYTES = 2 * 1024 * 1024  # 2 MB
MCP_PROTOCOL_VERSION = "2025-03-26"
SENSITIVE_KEY_TOKENS = ("password", "senha", "token", "secret", "api_key", "authorization")


class McpExecutionError(Exception):
    """Erro lançado quando uma chamada MCP (Streamable HTTP) falha."""


def mask_sensitive_data(data: Any) -> Any:
    """Mascara recursivamente chaves sensíveis para uso seguro em logs."""
    if isinstance(data, dict):
        masked = {}
        for k, v in data.items():
            key_lower = str(k).lower()
            if any(tok in key_lower for tok in SENSITIVE_KEY_TOKENS):
                masked[k] = "******"
            else:
                masked[k] = mask_sensitive_data(v)
        return masked
    if isinstance(data, list):
        return [mask_sensitive_data(item) for item in data]
    return data


def _is_ip_restricted(ip_obj: ipaddress._BaseAddress) -> bool:
    return (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def validate_mcp_url(url: str) -> str:
    """
    Valida a URL do servidor MCP contra esquemas inválidos e SSRF.
    Bloqueia IPs privados, loopback, link-local (169.254.169.254) e localhost,
    salvo quando MCP_ALLOW_PRIVATE_URLS=true.
    """
    clean_url = (url or "").strip()
    parsed = urlparse(clean_url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("URL MCP inválida. Utilize http:// ou https:// com domínio válido.")

    allow_private = os.getenv("MCP_ALLOW_PRIVATE_URLS", "false").lower() == "true"
    hostname = parsed.hostname.strip().lower()

    if not allow_private:
        if hostname in ("localhost", "127.0.0.1", "::1", "0.0.0.0", "169.254.169.254"):
            raise ValueError("URL MCP bloqueada por segurança (endereço local ou metadados).")

        try:
            ip_literal = ipaddress.ip_address(hostname)
            if _is_ip_restricted(ip_literal):
                raise ValueError("URL MCP bloqueada por segurança (IP privado ou restrito).")
        except ValueError as ip_err:
            if "bloqueada" in str(ip_err):
                raise
            try:
                addr_infos = socket.getaddrinfo(hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
                for info in addr_infos:
                    ip_str = info[4][0]
                    ip_obj = ipaddress.ip_address(ip_str)
                    if _is_ip_restricted(ip_obj):
                        raise ValueError("URL MCP bloqueada por segurança (domínio resolve para IP privado/restrito).")
            except socket.gaierror:
                # Se não resolveu no ambiente atual (ex.: offline/teste), permite seguir com validação sintática
                pass

    return clean_url


def _build_auth_headers(server: McpServer) -> Dict[str, str]:
    headers: Dict[str, str] = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    auth_type = (server.auth_type or "none").lower()
    raw_token = decrypt_token(server.auth_token_encrypted) if server.auth_token_encrypted else ""
    if auth_type == "api_key" and raw_token:
        header_name = (server.auth_header or "X-API-Key").strip() or "X-API-Key"
        headers[header_name] = raw_token
    elif auth_type == "bearer" and raw_token:
        headers["Authorization"] = f"Bearer {raw_token}"
    return headers


def _parse_mcp_http_response(response: httpx.Response) -> Dict[str, Any]:
    if response.status_code >= 400:
        raise McpExecutionError(f"Servidor MCP retornou HTTP {response.status_code}: {response.text[:300]}")

    raw_bytes = response.content or b""
    if len(raw_bytes) > MAX_MCP_RESPONSE_BYTES:
        raise McpExecutionError("Resposta do servidor MCP excedeu o limite máximo de 2 MB.")

    content_type = (response.headers.get("content-type") or "").lower()
    payload_obj: Optional[Dict[str, Any]] = None

    if "text/event-stream" in content_type:
        text_body = raw_bytes.decode("utf-8", errors="replace")
        for line in text_body.splitlines():
            stripped = line.strip()
            if not stripped.startswith("data:"):
                continue
            data_str = stripped[5:].strip()
            if not data_str or data_str == "[DONE]":
                continue
            try:
                parsed = json.loads(data_str)
                if isinstance(parsed, dict):
                    payload_obj = parsed
            except json.JSONDecodeError:
                continue
        if payload_obj is None:
            raise McpExecutionError("Stream SSE do servidor MCP não retornou evento JSON-RPC válido.")
    else:
        try:
            payload_obj = response.json()
        except Exception as exc:
            raise McpExecutionError(f"Resposta inválida (não-JSON) do servidor MCP: {exc}") from exc

    if not isinstance(payload_obj, dict):
        raise McpExecutionError("Formato de resposta JSON-RPC inválido do servidor MCP.")

    if "error" in payload_obj and payload_obj["error"]:
        err = payload_obj["error"]
        msg = err.get("message", str(err)) if isinstance(err, dict) else str(err)
        raise McpExecutionError(f"Erro JSON-RPC MCP: {msg}")

    return payload_obj.get("result") if isinstance(payload_obj.get("result"), dict) else {}


async def _send_jsonrpc(
    client: httpx.AsyncClient,
    url: str,
    headers: Dict[str, str],
    method: str,
    params: Dict[str, Any],
    req_id: int,
    session_id: Optional[str] = None,
) -> Tuple[Dict[str, Any], Optional[str]]:
    req_headers = dict(headers)
    if session_id:
        req_headers["Mcp-Session-Id"] = session_id

    body = {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params}
    response = await client.post(url, json=body, headers=req_headers)
    result = _parse_mcp_http_response(response)
    next_session = response.headers.get("mcp-session-id") or response.headers.get("Mcp-Session-Id") or session_id
    return result, next_session


async def _initialize_session(
    client: httpx.AsyncClient, url: str, headers: Dict[str, str]
) -> Optional[str]:
    _, session_id = await _send_jsonrpc(
        client=client,
        url=url,
        headers=headers,
        method="initialize",
        params={
            "protocolVersion": MCP_PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "ZapJords", "version": "1.0.0"},
        },
        req_id=1,
    )
    return session_id


async def mcp_list_tools(server: McpServer) -> List[Dict[str, Any]]:
    """Conecta ao servidor MCP (Streamable HTTP) e retorna a lista de tools disponíveis."""
    url = validate_mcp_url(server.url)
    headers = _build_auth_headers(server)
    timeout = max(3, min(int(server.timeout_seconds or 15), 60))

    async with httpx.AsyncClient(timeout=float(timeout), follow_redirects=False) as client:
        session_id = await _initialize_session(client, url, headers)
        result, _ = await _send_jsonrpc(
            client=client,
            url=url,
            headers=headers,
            method="tools/list",
            params={},
            req_id=2,
            session_id=session_id,
        )

    raw_tools = result.get("tools") or []
    normalized: List[Dict[str, Any]] = []
    for tool in raw_tools:
        if not isinstance(tool, dict) or not tool.get("name"):
            continue
        normalized.append({
            "name": tool["name"],
            "description": tool.get("description") or "",
            "inputSchema": tool.get("inputSchema") or {"type": "object", "properties": {}},
        })
    return normalized


async def mcp_call_tool(server: McpServer, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    """Executa uma tool específica no servidor MCP (Streamable HTTP) e retorna um dict estruturado."""
    url = validate_mcp_url(server.url)
    headers = _build_auth_headers(server)
    timeout = max(3, min(int(server.timeout_seconds or 15), 60))

    async with httpx.AsyncClient(timeout=float(timeout), follow_redirects=False) as client:
        session_id = await _initialize_session(client, url, headers)
        result, _ = await _send_jsonrpc(
            client=client,
            url=url,
            headers=headers,
            method="tools/call",
            params={"name": tool_name, "arguments": arguments},
            req_id=2,
            session_id=session_id,
        )

    if result.get("isError"):
        err_texts = [
            str(item.get("text", ""))
            for item in (result.get("content") or [])
            if isinstance(item, dict) and item.get("text")
        ]
        err_msg = " ".join(err_texts).strip() or f"Falha na execução da ferramenta '{tool_name}'."
        raise McpExecutionError(err_msg)

    structured = result.get("structuredContent")
    if isinstance(structured, dict):
        return structured

    content_items = result.get("content") or []
    text_parts: List[str] = []
    for item in content_items:
        if isinstance(item, dict) and item.get("type") == "text" and item.get("text") is not None:
            text_parts.append(str(item["text"]))

    if text_parts:
        first_text = text_parts[0].strip()
        if first_text.startswith("{") and first_text.endswith("}"):
            try:
                parsed = json.loads(first_text)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                pass
        return {"result": "\n".join(text_parts)}

    return {}


def _extract_schema_type(prop_schema: Any) -> Tuple[str, Optional[str]]:
    """Extrai o tipo principal e o tipo dos itens (para arrays), suportando anyOf do Pydantic v2."""
    if not isinstance(prop_schema, dict):
        return "string", None

    main_type = prop_schema.get("type")
    items_schema = prop_schema.get("items")
    if not main_type and isinstance(prop_schema.get("anyOf"), list):
        for option in prop_schema["anyOf"]:
            if isinstance(option, dict) and option.get("type") and option.get("type") != "null":
                main_type = option["type"]
                if not items_schema:
                    items_schema = option.get("items")
                break

    items_type = items_schema.get("type") if isinstance(items_schema, dict) else None
    return str(main_type or "string").lower(), (str(items_type).lower() if items_type else None)


def coerce_mcp_arguments(
    raw_args: Dict[str, Any],
    input_schema: Optional[Dict[str, Any]],
    variables: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Resolve variáveis {{...}}, omite campos opcionais vazios e converte tipos
    (boolean, integer, number, array, object) conforme o inputSchema da tool MCP.
    """
    if not isinstance(raw_args, dict):
        return {}

    schema_props = (input_schema or {}).get("properties") or {}
    required_set = set((input_schema or {}).get("required") or [])
    resolved: Dict[str, Any] = {}

    for arg_key, raw_val in raw_args.items():
        if raw_val is None:
            continue

        if isinstance(raw_val, str):
            trimmed = raw_val.strip()
            if trimmed == "":
                continue
            val_str = replace_variables_in_string(trimmed, {}, variables).strip()
            if val_str == "" and arg_key not in required_set:
                continue
        else:
            val_str = None

        prop_schema = schema_props.get(arg_key, {})
        main_type, items_type = _extract_schema_type(prop_schema)

        if val_str is None:
            resolved[arg_key] = raw_val
            continue

        if main_type == "boolean":
            low = val_str.lower()
            if low in ("true", "1", "sim", "yes"):
                resolved[arg_key] = True
            elif low in ("false", "0", "nao", "não", "no"):
                resolved[arg_key] = False
            else:
                resolved[arg_key] = val_str
        elif main_type == "integer":
            try:
                resolved[arg_key] = int(val_str)
            except ValueError:
                resolved[arg_key] = val_str
        elif main_type == "number":
            try:
                resolved[arg_key] = float(val_str)
            except ValueError:
                resolved[arg_key] = val_str
        elif main_type == "array":
            if val_str.startswith("["):
                try:
                    parsed_arr = json.loads(val_str)
                    if isinstance(parsed_arr, list):
                        resolved[arg_key] = parsed_arr
                        continue
                except json.JSONDecodeError:
                    pass
            parts = [p.strip() for p in val_str.split(",") if p.strip()]
            if items_type == "integer":
                converted = []
                for p in parts:
                    try:
                        converted.append(int(p))
                    except ValueError:
                        converted.append(p)
                resolved[arg_key] = converted
            else:
                resolved[arg_key] = parts
        elif main_type == "object":
            if val_str.startswith("{"):
                try:
                    parsed_obj = json.loads(val_str)
                    if isinstance(parsed_obj, dict):
                        resolved[arg_key] = parsed_obj
                        continue
                except json.JSONDecodeError:
                    pass
            resolved[arg_key] = val_str
        else:
            resolved[arg_key] = val_str

    return resolved


def _generate_shared_password(length: int = 12) -> str:
    """Gera uma senha aleatória segura (>= 12 chars, maiúscula, minúscula, número e especial)."""
    eff_len = max(12, length)
    upper = "ABCDEFGHJKLMNPQRSTUVWXYZ"
    lower = "abcdefghijkmnopqrstuvwxyz"
    digits = "23456789"
    special = "_"
    all_chars = upper + lower + digits
    chars = [
        secrets.choice(upper),
        secrets.choice(lower),
        secrets.choice(digits),
        special,
    ] + [secrets.choice(all_chars) for _ in range(eff_len - 4)]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


_TOOL_FRIENDLY_LABELS = {
    "criar_usuario": "Criar Usuário",
    "create_user": "Criar Usuário",
    "create_student": "Criar Aluno",
    "grant_course_access": "Liberar Acesso a Curso",
    "revoke_course_access": "Revogar Acesso a Curso",
    "list_courses": "Listar Cursos",
}

_ALREADY_EXISTS_PATTERNS = (
    "já existe",
    "ja existe",
    "já está cadastrad",
    "ja esta cadastrad",
    "já cadastrad",
    "ja cadastrad",
    "conta cadastrada",
    "e-mail já",
    "email já",
    "e-mail ja",
    "email ja",
    "usuário já",
    "usuario ja",
    "aluno já",
    "aluno ja",
    "already exists",
    "already registered",
    "already in use",
    "duplicate",
    "http 409",
    "(409)",
)


DEFAULT_EXISTING_ACCOUNT_PASSWORD_HINT = (
    "Use a senha que você já cadastrou (ou clique em Esqueci minha senha)"
)


def is_account_already_exists_error(raw_error: str) -> bool:
    """Identifica se o erro retornado pelo MCP indica conta/e-mail já existente."""
    text_low = str(raw_error or "").strip().lower()
    if not text_low:
        return False
    return any(pattern in text_low for pattern in _ALREADY_EXISTS_PATTERNS)


def resolve_mcp_fallback_template(
    db,
    mapping,
    variables: Dict[str, Any],
    template_name: Optional[str],
    template_id: Optional[Any],
    variables_mapping: Any,
) -> Tuple[Optional[str], Optional[Any], Any, bool]:
    """
    Se alguma ação MCP caiu no fallback de conta já existente e o mapeamento
    possui um template alternativo configurado, retorna (nome, id, vars, True).
    Caso contrário, mantém os valores originais e retorna False.
    """
    if not variables or not variables.get("_mcp_fallback_used"):
        return template_name, template_id, variables_mapping, False

    fb_tid = getattr(mapping, "mcp_fallback_template_id", None)
    fb_tname = getattr(mapping, "mcp_fallback_template_name", None)
    if not fb_tid and not fb_tname:
        return template_name, template_id, variables_mapping, False

    resolved_name = fb_tname
    if fb_tid:
        try:
            import models
            tpl_cache = db.query(models.WhatsAppTemplateCache).filter(
                models.WhatsAppTemplateCache.id == int(fb_tid)
            ).first()
            if tpl_cache:
                resolved_name = tpl_cache.name
        except Exception as exc:
            logger.warning(f"⚠️ [MCP_FALLBACK] Falha ao buscar template alternativo #{fb_tid} no cache: {exc}")

    if not resolved_name:
        return template_name, template_id, variables_mapping, False

    fb_vars = getattr(mapping, "mcp_fallback_variables_mapping", None)
    if fb_vars is None:
        fb_vars = []
    return resolved_name, fb_tid, fb_vars, True


def resolve_mcp_fallback_email(
    db,
    client_id: int,
    mapping,
    variables: Dict[str, Any],
    email_template_id: Optional[int],
    email_subject: Optional[str] = None,
) -> Tuple[Optional[int], Optional[str], bool]:
    """
    Se alguma ação MCP caiu no fallback de conta já existente e o mapeamento possui
    um template alternativo de E-mail Marketing configurado (ativo e do mesmo client_id),
    retorna (fallback_email_template_id, fallback_email_subject_or_none, True).
    Caso contrário, mantém os valores originais e retorna False.
    """
    if not variables or not variables.get("_mcp_fallback_used"):
        return email_template_id, email_subject, False

    fb_email_tid = getattr(mapping, "mcp_fallback_email_template_id", None)
    if not fb_email_tid:
        return email_template_id, email_subject, False

    try:
        import models
        tpl = db.query(models.EmailTemplate).filter(
            models.EmailTemplate.id == int(fb_email_tid),
            models.EmailTemplate.client_id == client_id,
            models.EmailTemplate.is_active == True,
        ).first()
        if not tpl:
            logger.warning(
                f"⚠️ [MCP_FALLBACK_EMAIL] Template de e-mail alternativo #{fb_email_tid} não encontrado/inativo "
                f"para client_id={client_id}. Mantendo template principal."
            )
            return email_template_id, email_subject, False
    except Exception as exc:
        logger.warning(f"⚠️ [MCP_FALLBACK_EMAIL] Falha ao consultar template de e-mail alternativo #{fb_email_tid}: {exc}")
        return email_template_id, email_subject, False

    raw_fb_subject = getattr(mapping, "mcp_fallback_email_subject", None)
    clean_fb_subject = raw_fb_subject.strip() if isinstance(raw_fb_subject, str) and raw_fb_subject.strip() else None
    return int(fb_email_tid), clean_fb_subject, True


def _format_mcp_action_error(raw_error: str, server_name: str, tool_name: str, action_number: int) -> str:
    """Formata erro MCP com o servidor, ferramenta amigável e mensagem extraída (sem JSON cru)."""
    tool_label = _TOOL_FRIENDLY_LABELS.get(str(tool_name or "").strip(), tool_name or "Ferramenta")
    clean_msg = str(raw_error or "Erro desconhecido").strip()

    if clean_msg.startswith("{"):
        try:
            parsed = json.loads(clean_msg)
            if isinstance(parsed, dict):
                msg = parsed.get("error") or parsed.get("detail") or parsed.get("message")
                code = parsed.get("status_code")
                if msg:
                    clean_msg = f"{msg} (HTTP {code})" if code else str(msg)
        except Exception:
            pass

    return f"Erro na Ação MCP #{action_number} ({server_name} — {tool_label}): {clean_msg}"


async def execute_mapping_mcp_actions(
    db,
    client_id: int,
    mapping,
    variables: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Executa em ordem todas as ações MCP ativas do mapeamento de webhook,
    injetando os campos retornados em `variables` (com prefixo configurado).
    Se uma ação falhar por conta/e-mail já existente e possuir fallback configurado
    (`on_already_exists`), executa a ferramenta alternativa automaticamente e marca
    `_mcp_fallback_used=True` nas variáveis.
    Em caso de falha sem fallback (ou falha no fallback), propaga `McpExecutionError`.
    """
    actions = getattr(mapping, "mcp_actions", None) or []
    if not isinstance(actions, list) or not actions:
        return {}

    if "senha_compartilhada" not in variables or not variables.get("senha_compartilhada"):
        variables["senha_compartilhada"] = _generate_shared_password()

    summary: Dict[str, Any] = {}
    for idx, action in enumerate(actions):
        if not isinstance(action, dict) or action.get("enabled") is False:
            continue

        server_id = action.get("server_id")
        tool_name = (action.get("tool_name") or "").strip()
        output_prefix = (action.get("output_prefix") or tool_name or f"mcp_{idx + 1}").strip()

        if not server_id or not tool_name:
            raise McpExecutionError(f"Ação MCP #{idx + 1} mal configurada (servidor ou ferramenta ausente).")

        server = db.query(McpServer).filter(
            McpServer.id == int(server_id),
            McpServer.client_id == client_id,
            McpServer.is_active == True,
        ).first()
        if not server:
            raise McpExecutionError(
                f"Servidor MCP #{server_id} não encontrado ou inativo para o cliente {client_id}."
            )

        raw_args = action.get("arguments") or {}
        tool_schema = None
        for cached_tool in (server.cached_tools or []):
            if isinstance(cached_tool, dict) and cached_tool.get("name") == tool_name:
                tool_schema = cached_tool.get("inputSchema")
                break
        resolved_args = coerce_mcp_arguments(raw_args, tool_schema, variables)

        logger.info(
            f"🔌 [MCP_ACTION] Executando '{tool_name}' no servidor '{server.name}' (#{server.id}) "
            f"| prefix={output_prefix} | args={mask_sensitive_data(resolved_args)}"
        )

        used_fallback = False
        executed_tool_name = tool_name
        active_fallback_cfg: Optional[Dict[str, Any]] = None
        active_fallback_args: Dict[str, Any] = {}
        try:
            tool_result = await mcp_call_tool(server, tool_name, resolved_args)
        except Exception as exc:
            fallback_cfg = action.get("on_already_exists") if isinstance(action.get("on_already_exists"), dict) else None
            fallback_tool = (fallback_cfg.get("tool_name") or "").strip() if fallback_cfg else ""
            can_fallback = bool(
                fallback_cfg
                and fallback_cfg.get("enabled") is True
                and fallback_tool
                and is_account_already_exists_error(str(exc))
            )

            if not can_fallback:
                friendly_msg = _format_mcp_action_error(str(exc), server.name, tool_name, idx + 1)
                logger.error(f"❌ [MCP_ACTION] {friendly_msg}")
                raise McpExecutionError(friendly_msg) from exc

            fallback_schema = None
            for cached_tool in (server.cached_tools or []):
                if isinstance(cached_tool, dict) and cached_tool.get("name") == fallback_tool:
                    fallback_schema = cached_tool.get("inputSchema")
                    break
            fallback_raw_args = fallback_cfg.get("arguments") or {}
            fallback_resolved_args = coerce_mcp_arguments(fallback_raw_args, fallback_schema, variables)

            logger.info(
                f"🔄 [MCP_FALLBACK] Conta já existente na Ação MCP #{idx + 1} ('{server.name}' — '{tool_name}'). "
                f"Executando fallback '{fallback_tool}' | args={mask_sensitive_data(fallback_resolved_args)}"
            )
            try:
                tool_result = await mcp_call_tool(server, fallback_tool, fallback_resolved_args)
            except Exception as fb_exc:
                friendly_fb_msg = _format_mcp_action_error(str(fb_exc), server.name, fallback_tool, idx + 1)
                logger.error(f"❌ [MCP_FALLBACK] Falha na ação alternativa: {friendly_fb_msg}")
                raise McpExecutionError(friendly_fb_msg) from fb_exc

            used_fallback = True
            executed_tool_name = fallback_tool
            active_fallback_cfg = fallback_cfg
            active_fallback_args = fallback_resolved_args if isinstance(fallback_resolved_args, dict) else {}
            variables["_mcp_fallback_used"] = True
            variables[f"{output_prefix}.account_already_existed"] = "true"
            variables[f"{output_prefix}_account_already_existed"] = "true"
            details_list = variables.get("_mcp_fallback_details")
            if not isinstance(details_list, list):
                details_list = []
                variables["_mcp_fallback_details"] = details_list
            details_list.append({
                "action_number": idx + 1,
                "server_name": server.name,
                "original_tool": tool_name,
                "original_tool_label": _TOOL_FRIENDLY_LABELS.get(tool_name, tool_name),
                "fallback_tool": fallback_tool,
                "fallback_tool_label": _TOOL_FRIENDLY_LABELS.get(fallback_tool, fallback_tool),
                "output_prefix": output_prefix,
                "original_error": str(exc)[:300],
            })

        for res_key, res_val in tool_result.items():
            if res_val is None:
                continue
            str_val = json.dumps(res_val, ensure_ascii=False) if isinstance(res_val, (dict, list)) else str(res_val)
            variables[f"{output_prefix}.{res_key}"] = str_val
            variables[f"{output_prefix}_{res_key}"] = str_val
            if isinstance(res_val, dict):
                for sub_k, sub_v in res_val.items():
                    if sub_v is not None:
                        sub_str = json.dumps(sub_v, ensure_ascii=False) if isinstance(sub_v, (dict, list)) else str(sub_v)
                        variables.setdefault(f"{output_prefix}.{sub_k}", sub_str)
                        variables.setdefault(f"{output_prefix}_{sub_k}", sub_str)

        # Normaliza aliases de senha (quando caiu no fallback, NÃO usa a senha gerada do argumento da criação)
        pwd_val = None
        for pwd_alias in ("password", "generated_password", "temp_password", "senha"):
            candidate = variables.get(f"{output_prefix}.{pwd_alias}")
            if candidate:
                pwd_val = candidate
                break
        if not pwd_val and not used_fallback and resolved_args.get("password"):
            pwd_val = str(resolved_args["password"])
        if pwd_val:
            variables[f"{output_prefix}.password"] = str(pwd_val)
            variables[f"{output_prefix}_password"] = str(pwd_val)
            variables["mcp_password"] = str(pwd_val)

        # Variável inteligente password_or_hint: funciona para casos simples e mistos (Comunidade + Bússola)
        if used_fallback:
            raw_hint = (active_fallback_cfg.get("password_hint") or "") if isinstance(active_fallback_cfg, dict) else ""
            effective_hint = str(raw_hint).strip() or DEFAULT_EXISTING_ACCOUNT_PASSWORD_HINT
            variables[f"{output_prefix}.password_or_hint"] = effective_hint
            variables[f"{output_prefix}_password_or_hint"] = effective_hint
            # Garante e-mail de acesso disponível mesmo quando a ferramenta alternativa não retorna email
            if not variables.get(f"{output_prefix}.email"):
                fallback_email = active_fallback_args.get("email") or variables.get("email")
                if fallback_email:
                    variables[f"{output_prefix}.email"] = str(fallback_email)
                    variables[f"{output_prefix}_email"] = str(fallback_email)
        else:
            variables[f"{output_prefix}.account_already_existed"] = "false"
            variables[f"{output_prefix}_account_already_existed"] = "false"
            if pwd_val:
                variables[f"{output_prefix}.password_or_hint"] = str(pwd_val)
                variables[f"{output_prefix}_password_or_hint"] = str(pwd_val)

        # Normaliza aliases de link de acesso
        if not variables.get(f"{output_prefix}.login_url"):
            for url_alias in ("login_url", "access_url", "reset_link", "password_reset_link", "invite_url"):
                candidate_url = variables.get(f"{output_prefix}.{url_alias}")
                if candidate_url:
                    variables[f"{output_prefix}.login_url"] = candidate_url
                    variables[f"{output_prefix}_login_url"] = candidate_url
                    break
        if used_fallback and not variables.get(f"{output_prefix}.login_url") and isinstance(active_fallback_cfg, dict):
            default_login_url = str(active_fallback_cfg.get("default_login_url") or "").strip()
            if default_login_url.lower().startswith(("http://", "https://")):
                variables[f"{output_prefix}.login_url"] = default_login_url
                variables[f"{output_prefix}_login_url"] = default_login_url

        masked_res = mask_sensitive_data(tool_result)
        if used_fallback and isinstance(masked_res, dict):
            masked_res = {**masked_res, "_fallback_used": True, "_fallback_tool": executed_tool_name}
        summary[output_prefix] = masked_res
        logger.info(
            f"✅ [MCP_ACTION] '{executed_tool_name}' concluída em '{server.name}' "
            f"(fallback={used_fallback}) | retorno={masked_res}"
        )

    return summary
