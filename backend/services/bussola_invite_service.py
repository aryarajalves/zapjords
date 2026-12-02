# -*- coding: utf-8 -*-
"""
Serviço de Integração com a API do App Bússola Astrológica.
Responsável por autenticar e gerar links de convites/cadastro automáticos via API REST (/admin/invites).
"""

import os
from typing import Any, Dict, Optional
import httpx
from core.logger import logger
from config_loader import get_setting

VALID_ROLES = ("client", "admin")
VALID_VALIDITY_TYPES = ("never", "24h", "48h", "72h")
VALID_REQUEST_LIMIT_MODES = ("strict", "quota_then_daily")


def _coerce_positive_int(value: Any) -> Optional[int]:
    """Converte um valor opcional para inteiro >= 1, retornando None se vazio/inválido."""
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        parsed = int(value)
        return parsed if parsed >= 1 else None
    except (TypeError, ValueError):
        return None


def resolve_docker_host_url(url: str) -> str:
    """
    Se o backend estiver rodando no Docker e o usuário informar localhost ou 127.0.0.1,
    redireciona internamente para host.docker.internal para conseguir conectar ao host.
    """
    clean = (url or "").strip().rstrip("/")
    if "://127.0.0.1" in clean:
        return clean.replace("://127.0.0.1", "://host.docker.internal")
    if "://localhost" in clean:
        return clean.replace("://localhost", "://host.docker.internal")
    return clean


def build_bussola_invite_payload(
    role: str = "client",
    validity_type: str = "never",
    access_days: Optional[int] = None,
    request_limit_mode: Optional[str] = "strict",
    max_total_requests: Optional[int] = None,
    daily_request_limit: Optional[int] = None,
    allow_multiple_profiles: Optional[bool] = False,
    max_extra_profiles: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Monta o payload JSON para POST /admin/invites do App Bússola Astrológica,
    incluindo limites de uso da IA e permissão de múltiplos perfis.
    """
    safe_role = role if role in VALID_ROLES else "client"
    safe_validity = validity_type if validity_type in VALID_VALIDITY_TYPES else "never"

    payload: Dict[str, Any] = {
        "role": safe_role,
        "validity_type": safe_validity,
    }

    safe_access_days = _coerce_positive_int(access_days)
    if safe_access_days is not None:
        payload["access_days"] = safe_access_days

    if request_limit_mode in VALID_REQUEST_LIMIT_MODES:
        payload["request_limit_mode"] = request_limit_mode

    safe_max_total = _coerce_positive_int(max_total_requests)
    if safe_max_total is not None:
        payload["max_total_requests"] = safe_max_total

    safe_daily_limit = _coerce_positive_int(daily_request_limit)
    if safe_daily_limit is not None:
        payload["daily_request_limit"] = safe_daily_limit

    if allow_multiple_profiles is not None:
        allow_multi = bool(allow_multiple_profiles)
        payload["allow_multiple_profiles"] = allow_multi
        if allow_multi:
            safe_extra_profiles = _coerce_positive_int(max_extra_profiles)
            if safe_extra_profiles is not None:
                payload["max_extra_profiles"] = safe_extra_profiles

    return payload


def extract_bussola_invite_options(source: Any) -> Dict[str, Any]:
    """
    Extrai os argumentos nomeados para generate_bussola_invite a partir de um ORM model ou dict.
    """
    _get = source.get if isinstance(source, dict) else (lambda k, d=None: getattr(source, k, d))
    raw_mode = _get("bussola_request_limit_mode", "strict")
    safe_mode = raw_mode if raw_mode in VALID_REQUEST_LIMIT_MODES else "strict"
    return {
        "role": _get("bussola_invite_role", "client") or "client",
        "validity_type": _get("bussola_validity_type", "never") or "never",
        "custom_api_key": _get("bussola_custom_api_key", None),
        "access_days": _coerce_positive_int(_get("bussola_access_days", None)),
        "request_limit_mode": safe_mode,
        "max_total_requests": _coerce_positive_int(_get("bussola_max_total_requests", None)),
        "daily_request_limit": _coerce_positive_int(_get("bussola_daily_request_limit", None)),
        "allow_multiple_profiles": bool(_get("bussola_allow_multiple_profiles", False)),
        "max_extra_profiles": _coerce_positive_int(_get("bussola_max_extra_profiles", None)),
    }


def extract_bussola_invite_columns(source: Any) -> Dict[str, Any]:
    """
    Extrai os 8 campos de configuração do convite Bússola (papel, validade, limites de IA
    e múltiplos perfis) para persistência em EmailTemplate, ScheduledTrigger e RecurringTrigger.
    """
    _get = source.get if isinstance(source, dict) else (lambda k, d=None: getattr(source, k, d))
    raw_role = _get("bussola_invite_role", "client")
    raw_validity = _get("bussola_validity_type", "never")
    raw_mode = _get("bussola_request_limit_mode", "strict")
    return {
        "bussola_invite_role": raw_role if raw_role in VALID_ROLES else "client",
        "bussola_validity_type": raw_validity if raw_validity in VALID_VALIDITY_TYPES else "never",
        "bussola_access_days": _coerce_positive_int(_get("bussola_access_days", None)),
        "bussola_request_limit_mode": raw_mode if raw_mode in VALID_REQUEST_LIMIT_MODES else "strict",
        "bussola_max_total_requests": _coerce_positive_int(_get("bussola_max_total_requests", None)),
        "bussola_daily_request_limit": _coerce_positive_int(_get("bussola_daily_request_limit", None)),
        "bussola_allow_multiple_profiles": bool(_get("bussola_allow_multiple_profiles", False)),
        "bussola_max_extra_profiles": _coerce_positive_int(_get("bussola_max_extra_profiles", None)),
    }


def extract_bussola_mapping_fields(mapping: Any) -> Dict[str, Any]:
    """
    Extrai todas as colunas bussola_* de um schema de mapeamento para persistência em WebhookEventMapping.
    """
    return {
        "bussola_auto_create_invite": getattr(mapping, "bussola_auto_create_invite", False),
        "bussola_invite_role": getattr(mapping, "bussola_invite_role", "client"),
        "bussola_validity_type": getattr(mapping, "bussola_validity_type", "never"),
        "bussola_custom_api_key": getattr(mapping, "bussola_custom_api_key", None),
        "bussola_access_days": getattr(mapping, "bussola_access_days", None),
        "bussola_request_limit_mode": getattr(mapping, "bussola_request_limit_mode", "strict") or "strict",
        "bussola_max_total_requests": getattr(mapping, "bussola_max_total_requests", None),
        "bussola_daily_request_limit": getattr(mapping, "bussola_daily_request_limit", None),
        "bussola_allow_multiple_profiles": bool(getattr(mapping, "bussola_allow_multiple_profiles", False)),
        "bussola_max_extra_profiles": getattr(mapping, "bussola_max_extra_profiles", None),
    }


async def generate_bussola_invite(
    client_id: int,
    role: str = "client",
    validity_type: str = "never",
    custom_api_key: Optional[str] = None,
    access_days: Optional[int] = None,
    request_limit_mode: Optional[str] = "strict",
    max_total_requests: Optional[int] = None,
    daily_request_limit: Optional[int] = None,
    allow_multiple_profiles: Optional[bool] = False,
    max_extra_profiles: Optional[int] = None,
) -> Optional[Dict[str, Any]]:
    """
    Gera um link de convite na API da Bússola Astrológica através da rota POST /admin/invites.
    
    Retorna o dicionário de resposta da API com o campo 'invite_url' completo montado.
    Em caso de falha ou credenciais ausentes, retorna None e registra o log.
    """
    api_key = (
        custom_api_key
        or get_setting("BUSSOLA_API_KEY", "", client_id=client_id)
        or os.getenv("BUSSOLA_API_KEY", "")
    ).strip()

    base_url = (
        get_setting("BUSSOLA_API_URL", "", client_id=client_id)
        or os.getenv("BUSSOLA_API_URL", "https://api.bussolaastrologica.com.br")
    ).strip().rstrip("/")

    if not api_key:
        logger.warning(
            f"⚠️ [BUSSOLA_INVITE] Chave de API da Bússola não configurada para o cliente #{client_id}. "
            f"URL: {'Presente' if base_url else 'Ausente'} | API Key: Ausente"
        )
        return None

    if not base_url:
        logger.warning(f"⚠️ [BUSSOLA_INVITE] URL da API da Bússola não informada para o cliente #{client_id}.")
        return None

    call_url = resolve_docker_host_url(base_url)
    endpoint = f"{call_url}/admin/invites"
    headers = {
        "Content-Type": "application/json",
        "X-API-Key": api_key
    }

    payload = build_bussola_invite_payload(
        role=role,
        validity_type=validity_type,
        access_days=access_days,
        request_limit_mode=request_limit_mode,
        max_total_requests=max_total_requests,
        daily_request_limit=daily_request_limit,
        allow_multiple_profiles=allow_multiple_profiles,
        max_extra_profiles=max_extra_profiles,
    )

    logger.info(
        f"🔮 [BUSSOLA_INVITE] Solicitando convite em {endpoint} "
        f"(role={payload['role']}, validity={payload['validity_type']}, "
        f"mode={payload.get('request_limit_mode')}, multi={payload.get('allow_multiple_profiles')})..."
    )

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(endpoint, json=payload, headers=headers)
            
            if resp.status_code in (200, 201):
                data = resp.json()
                invite_url = data.get("invite_url")
                
                if invite_url:
                    logger.info(f"✅ [BUSSOLA_INVITE] Link de convite Bússola gerado com sucesso: {invite_url}")
                    return data
                else:
                    logger.warning(f"⚠️ [BUSSOLA_INVITE] Resposta com sucesso mas sem campo 'invite_url': {data}")
                    return data
            else:
                logger.error(
                    f"❌ [BUSSOLA_INVITE] Erro ao gerar convite na Bússola: "
                    f"Status {resp.status_code} - Resposta: {resp.text}"
                )
                return None

    except httpx.TimeoutException:
        logger.error(f"❌ [BUSSOLA_INVITE] Timeout ao tentar conectar com a API da Bússola ({endpoint})")
        return None
    except Exception as exc:
        logger.error(f"❌ [BUSSOLA_INVITE] Falha inesperada ao comunicar com a Bússola: {exc}", exc_info=True)
        return None


async def test_bussola_connection(
    api_url: str,
    api_key: str,
    role: str = "client",
    validity_type: str = "never",
    access_days: Optional[int] = None,
    request_limit_mode: Optional[str] = "strict",
    max_total_requests: Optional[int] = None,
    daily_request_limit: Optional[int] = None,
    allow_multiple_profiles: Optional[bool] = False,
    max_extra_profiles: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Testa a conectividade com a API do App Bússola Astrológica gerando um convite de teste.
    """
    clean_url = (api_url or "").strip().rstrip("/")
    clean_key = (api_key or "").strip()

    if not clean_url:
        return {"success": False, "error": "URL da API não informada."}
    if not clean_key:
        return {"success": False, "error": "Chave de API (X-API-Key) não informada."}

    call_url = resolve_docker_host_url(clean_url)
    endpoint = f"{call_url}/admin/invites"
    headers = {
        "Content-Type": "application/json",
        "X-API-Key": clean_key
    }
    payload = build_bussola_invite_payload(
        role=role,
        validity_type=validity_type,
        access_days=access_days,
        request_limit_mode=request_limit_mode,
        max_total_requests=max_total_requests,
        daily_request_limit=daily_request_limit,
        allow_multiple_profiles=allow_multiple_profiles,
        max_extra_profiles=max_extra_profiles,
    )

    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(endpoint, json=payload, headers=headers)
            if resp.status_code in (200, 201):
                data = resp.json()
                return {
                    "success": True,
                    "message": "Conexão com a API da Bússola estabelecida com sucesso!",
                    "invite_url": data.get("invite_url"),
                    "token": data.get("token")
                }
            else:
                err_detail = resp.text[:300]
                return {
                    "success": False,
                    "status": resp.status_code,
                    "error": f"API da Bússola retornou HTTP {resp.status_code}: {err_detail}"
                }
    except httpx.TimeoutException:
        return {
            "success": False,
            "error": f"Timeout ao tentar conectar na URL da Bússola ({endpoint}). Verifique se o endereço está acessível."
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Falha na conexão: {str(e)}"
        }


async def ensure_trigger_bussola_invite(db, trigger, repaired_components: list) -> tuple:
    """
    Garante que o link_bussola seja gerado para triggers agendados/com delay caso não tenha sido gerado antes.
    """
    import copy
    import models
    from uuid import UUID

    comps = copy.deepcopy(repaired_components or [])
    priv_msg = trigger.private_message
    proc_data = copy.deepcopy(trigger.processed_data or {})

    if not getattr(trigger, "integration_id", None):
        return comps, priv_msg, proc_data

    try:
        try:
            integ_uuid = UUID(str(trigger.integration_id))
        except (ValueError, TypeError):
            integ_uuid = trigger.integration_id

        mapping = db.query(models.WebhookEventMapping).filter(
            models.WebhookEventMapping.integration_id == integ_uuid,
            models.WebhookEventMapping.event_type == trigger.event_type,
            models.WebhookEventMapping.is_active == True
        ).first()

        if not mapping or not getattr(mapping, "bussola_auto_create_invite", False):
            return comps, priv_msg, proc_data

        existing_link = proc_data.get("link_bussola")
        invite_link = existing_link

        needs_new_invite = not existing_link
        if not needs_new_invite:
            for c in comps:
                if c.get("type") == "body":
                    for p in c.get("parameters", []):
                        if p.get("text") == "-":
                            needs_new_invite = True
                            break

        if needs_new_invite:
            invite_res = await generate_bussola_invite(
                client_id=trigger.client_id,
                **extract_bussola_invite_options(mapping)
            )
            if invite_res and invite_res.get("invite_url"):
                invite_link = invite_res["invite_url"]
                proc_data["link_bussola"] = invite_link
                if "link_cadastro" not in proc_data:
                    proc_data["link_cadastro"] = invite_link

        if invite_link:
            for c in comps:
                if c.get("type") == "body":
                    for p in c.get("parameters", []):
                        if p.get("text") == "-":
                            p["text"] = invite_link

            if priv_msg:
                priv_msg = priv_msg.replace("\n\n-\n\n", f"\n\n{invite_link}\n\n").replace("\n-\n", f"\n{invite_link}\n")

    except Exception as e:
        logger.error(f"❌ [BUSSOLA_INVITE] Erro ao garantir convite em trigger: {e}")

    return comps, priv_msg, proc_data
