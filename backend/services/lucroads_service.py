# Grupo 1: Bibliotecas padrão do Python
import asyncio
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

# Grupo 2: Bibliotecas externas
import httpx
from sqlalchemy.orm.attributes import flag_modified

# Grupo 3: Módulos locais
import models
from core.encryption import decrypt_token
from core.logger import logger
from database import SessionLocal

DEFAULT_TIMEOUT_SECONDS = 10.0
DEFAULT_MAX_RETRIES = 3
DEFAULT_RETRY_BASE_DELAY = 1.0
MAX_BATCH_SIZE = 100
DEFAULT_BATCH_SIZE = 50
LUCROADS_INGEST_PATH = "/api/webhooks/zapjords"


def normalize_lucroads_webhook_url(raw_url: str) -> str:
    """
    Aceita tanto a Base URL do cliente (ex.: https://lucroads.cliente.com.br)
    quanto a URL completa (.../api/webhooks/zapjords) e retorna o endpoint final.
    """
    clean = (raw_url or "").strip().rstrip("/")
    if not clean:
        return ""
    if clean.lower().endswith(LUCROADS_INGEST_PATH):
        return clean
    return f"{clean}{LUCROADS_INGEST_PATH}"


def get_lucroads_config(client_id: Optional[int] = None, db=None) -> tuple[str, str]:
    """
    Retorna (endpoint_url, secret) para o LucroAds.
    Prioriza as configurações salvas por cliente (AppConfig) e usa o .env apenas como fallback.
    """
    db_url = ""
    db_secret = ""

    if client_id is not None:
        own_session = db is None
        session = db or SessionLocal()
        try:
            rows = session.query(models.AppConfig).filter(
                models.AppConfig.client_id == client_id,
                models.AppConfig.key.in_(["LUCROADS_WEBHOOK_URL", "LUCROADS_WEBHOOK_SECRET"]),
            ).all()
            cfg_map = {r.key: (r.value or "").strip() for r in rows}
            db_url = cfg_map.get("LUCROADS_WEBHOOK_URL", "")
            raw_secret = cfg_map.get("LUCROADS_WEBHOOK_SECRET", "")
            if raw_secret:
                db_secret = (decrypt_token(raw_secret) or "").strip()
        except Exception as exc:
            logger.error(f"❌ [LUCROADS] Erro ao carregar configurações do cliente {client_id}: {exc}")
        finally:
            if own_session:
                session.close()

    url = normalize_lucroads_webhook_url(db_url or os.getenv("LUCROADS_WEBHOOK_URL", ""))
    secret = db_secret or os.getenv("LUCROADS_WEBHOOK_SECRET", "").strip()
    return url, secret


def _is_valid_http_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)
    except Exception:
        return False


def _extract_transaction_id(raw_payload: Dict[str, Any]) -> Optional[str]:
    if not isinstance(raw_payload, dict):
        return None
    data = raw_payload.get("data")
    if isinstance(data, dict):
        purchase = data.get("purchase")
        if isinstance(purchase, dict) and purchase.get("transaction"):
            return str(purchase["transaction"])
    if raw_payload.get("transaction"):
        return str(raw_payload["transaction"])
    return None


def _update_history_lucroads_sync(
    history_id: Optional[int],
    sync_info: Dict[str, Any],
) -> None:
    """Registra o resultado do encaminhamento em WebhookHistory.processed_data."""
    if not history_id:
        return
    db = SessionLocal()
    try:
        history = db.query(models.WebhookHistory).filter(
            models.WebhookHistory.id == history_id
        ).first()
        if not history:
            return
        processed = dict(history.processed_data or {})
        processed["lucroads_sync"] = sync_info
        history.processed_data = processed
        flag_modified(history, "processed_data")
        db.commit()
    except Exception as exc:
        db.rollback()
        logger.error(
            f"❌ [LUCROADS] Erro ao registrar status de envio no histórico #{history_id}: {exc}"
        )
    finally:
        db.close()


async def forward_event_to_lucroads(
    platform: str,
    raw_payload: Dict[str, Any],
    history_id: Optional[int] = None,
    integration_id: Optional[str] = None,
    client_id: Optional[int] = None,
    max_retries: int = DEFAULT_MAX_RETRIES,
    retry_base_delay: float = DEFAULT_RETRY_BASE_DELAY,
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS,
) -> Dict[str, Any]:
    """
    Encaminha um evento bruto (JSON original) para o endpoint de ingestão do LucroAds.
    Nunca lança exceção para fora: falhas são logadas e registradas no histórico sem
    afetar o processamento principal do ZapJords.
    """
    url, secret = get_lucroads_config(client_id=client_id)
    tx_id = _extract_transaction_id(raw_payload)
    platform_clean = str(platform or "hotmart").strip().lower() or "hotmart"

    if not url or not secret:
        logger.info(
            f"⏭️ [LUCROADS] Encaminhamento ignorado (LUCROADS_WEBHOOK_URL ou LUCROADS_WEBHOOK_SECRET não configurados) "
            f"| integration_id={integration_id} | history_id={history_id} | transaction={tx_id}"
        )
        result = {
            "status": "skipped",
            "reason": "missing_env_config",
            "synced_at": datetime.now(timezone.utc).isoformat(),
        }
        _update_history_lucroads_sync(history_id, result)
        return result

    if not _is_valid_http_url(url):
        logger.error(
            f"❌ [LUCROADS] URL inválida em LUCROADS_WEBHOOK_URL | integration_id={integration_id} | history_id={history_id}"
        )
        result = {
            "status": "failed",
            "error": "URL do LucroAds inválida (esperado http:// ou https://).",
            "synced_at": datetime.now(timezone.utc).isoformat(),
        }
        _update_history_lucroads_sync(history_id, result)
        return result

    attempts = max(1, int(max_retries))
    last_error: Optional[str] = None
    last_status: Optional[int] = None

    for attempt in range(1, attempts + 1):
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                resp = await client.post(
                    url,
                    headers={
                        "Content-Type": "application/json",
                        "X-ZAPJORDS-SECRET": secret,
                    },
                    json={"platform": platform_clean, "payload": raw_payload},
                )
            last_status = resp.status_code

            if 200 <= resp.status_code < 300:
                logger.info(
                    f"✅ [LUCROADS] Evento encaminhado com sucesso | platform={platform_clean} "
                    f"| integration_id={integration_id} | history_id={history_id} | transaction={tx_id} "
                    f"| status={resp.status_code} | tentativa={attempt}/{attempts}"
                )
                result = {
                    "status": "sent",
                    "http_status": resp.status_code,
                    "attempts": attempt,
                    "synced_at": datetime.now(timezone.utc).isoformat(),
                }
                _update_history_lucroads_sync(history_id, result)
                return result

            body_preview = (resp.text or "")[:300]
            last_error = f"HTTP {resp.status_code}: {body_preview}"

            # Erros 4xx (ex.: 401 segredo inválido, 400 payload inválido) não devem repetir
            if 400 <= resp.status_code < 500 and resp.status_code != 429:
                logger.error(
                    f"❌ [LUCROADS] Recusado sem retentativa ({resp.status_code}) | platform={platform_clean} "
                    f"| integration_id={integration_id} | history_id={history_id} | transaction={tx_id} "
                    f"| resposta={body_preview}"
                )
                break

            logger.warning(
                f"⚠️ [LUCROADS] Falha temporária ({resp.status_code}) na tentativa {attempt}/{attempts} "
                f"| integration_id={integration_id} | history_id={history_id} | transaction={tx_id}"
            )
        except Exception as exc:
            last_error = str(exc)
            logger.warning(
                f"⚠️ [LUCROADS] Erro de comunicação na tentativa {attempt}/{attempts} "
                f"| integration_id={integration_id} | history_id={history_id} | transaction={tx_id} | erro={exc}"
            )

        if attempt < attempts and retry_base_delay > 0:
            await asyncio.sleep(retry_base_delay * (2 ** (attempt - 1)))

    logger.error(
        f"❌ [LUCROADS] Falha definitiva ao encaminhar evento | platform={platform_clean} "
        f"| integration_id={integration_id} | history_id={history_id} | transaction={tx_id} | erro={last_error}"
    )
    result = {
        "status": "failed",
        "http_status": last_status,
        "attempts": attempt,
        "error": last_error,
        "synced_at": datetime.now(timezone.utc).isoformat(),
    }
    _update_history_lucroads_sync(history_id, result)
    return result


async def forward_batch_to_lucroads(
    events: List[Dict[str, Any]],
    client_id: Optional[int] = None,
    batch_size: int = DEFAULT_BATCH_SIZE,
    timeout_seconds: float = 20.0,
) -> Dict[str, Any]:
    """
    Encaminha eventos em lote para o LucroAds (Opção B do guia).
    Divide automaticamente em lotes de 1 a 100 eventos; falha em 1 lote não interrompe os demais.
    """
    url, secret = get_lucroads_config(client_id=client_id)
    if not url or not secret:
        return {
            "status": "skipped",
            "total": len(events),
            "batches": 0,
            "processed": 0,
            "failed": 0,
            "errors": ["LUCROADS_WEBHOOK_URL ou LUCROADS_WEBHOOK_SECRET não configurados."],
        }

    if not _is_valid_http_url(url):
        return {
            "status": "failed",
            "total": len(events),
            "batches": 0,
            "processed": 0,
            "failed": len(events),
            "errors": ["URL do LucroAds inválida (esperado http:// ou https://)."],
        }

    if not events:
        return {
            "status": "received",
            "total": 0,
            "batches": 0,
            "processed": 0,
            "failed": 0,
            "errors": [],
        }

    safe_batch_size = max(1, min(int(batch_size or DEFAULT_BATCH_SIZE), MAX_BATCH_SIZE))
    total_processed = 0
    total_failed = 0
    all_errors: List[Any] = []
    batches_sent = 0

    async with httpx.AsyncClient(timeout=timeout_seconds) as client:
        for start in range(0, len(events), safe_batch_size):
            chunk = events[start:start + safe_batch_size]
            batches_sent += 1
            try:
                resp = await client.post(
                    url,
                    headers={
                        "Content-Type": "application/json",
                        "X-ZAPJORDS-SECRET": secret,
                    },
                    json={"events": chunk},
                )
                if 200 <= resp.status_code < 300:
                    try:
                        data = resp.json()
                    except Exception:
                        data = {}
                    total_processed += int(data.get("processed", len(chunk)))
                    total_failed += int(data.get("failed", 0))
                    if isinstance(data.get("errors"), list):
                        all_errors.extend(data["errors"])
                else:
                    total_failed += len(chunk)
                    err_msg = f"Lote #{batches_sent} recusado (HTTP {resp.status_code}): {(resp.text or '')[:200]}"
                    logger.error(f"❌ [LUCROADS_BATCH] {err_msg}")
                    all_errors.append(err_msg)
            except Exception as exc:
                total_failed += len(chunk)
                err_msg = f"Erro de rede no lote #{batches_sent}: {exc}"
                logger.error(f"❌ [LUCROADS_BATCH] {err_msg}")
                all_errors.append(err_msg)

    status = "received" if total_failed == 0 else ("partial" if total_processed > 0 else "failed")
    logger.info(
        f"📦 [LUCROADS_BATCH] Sincronização concluída | total={len(events)} | lotes={batches_sent} "
        f"| processados={total_processed} | falhas={total_failed}"
    )
    return {
        "status": status,
        "total": len(events),
        "batches": batches_sent,
        "processed": total_processed,
        "failed": total_failed,
        "errors": all_errors,
    }


async def test_lucroads_connection(
    client_id: int,
    raw_url: Optional[str] = None,
    raw_secret: Optional[str] = None,
    db=None,
) -> Dict[str, Any]:
    """
    Testa conectividade e autenticação (X-ZAPJORDS-SECRET) contra o endpoint do LucroAds
    enviando um lote vazio (`{"events": []}`), que valida o segredo sem criar venda fake.
    """
    saved_url, saved_secret = get_lucroads_config(client_id=client_id, db=db)
    endpoint = normalize_lucroads_webhook_url(raw_url) if (raw_url and raw_url.strip()) else saved_url
    secret = (raw_secret or "").strip() if (raw_secret and "****" not in raw_secret) else saved_secret

    if not endpoint:
        return {"success": False, "error": "Informe a URL Base do LucroAds."}
    if not _is_valid_http_url(endpoint):
        return {"success": False, "error": "URL inválida. Use http:// ou https://."}

    host = (urlparse(endpoint).hostname or "").lower()
    if host == "169.254.169.254":
        return {"success": False, "error": "Endereço de destino não permitido."}
    if not secret:
        return {"success": False, "error": "Informe o Segredo Compartilhado (X-ZAPJORDS-SECRET)."}

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                endpoint,
                headers={
                    "Content-Type": "application/json",
                    "X-ZAPJORDS-SECRET": secret,
                },
                json={"events": []},
            )
        if 200 <= resp.status_code < 300:
            return {
                "success": True,
                "status": resp.status_code,
                "endpoint": endpoint,
                "message": f"Conexão e segredo validados com sucesso (HTTP {resp.status_code}).",
            }
        if resp.status_code == 401:
            logger.warning(f"⚠️ [LUCROADS_TEST] HTTP 401 (segredo inválido) para client_id={client_id} | endpoint={endpoint}")
            return {
                "success": False,
                "status": 401,
                "endpoint": endpoint,
                "error": "Segredo inválido (HTTP 401). Verifique se o X-ZAPJORDS-SECRET é idêntico ao do LucroAds.",
            }
        redirect_hint = ""
        if resp.status_code in (301, 302, 307, 308):
            loc = resp.headers.get("location") or ""
            redirect_hint = f" (Verifique se deve usar https://; destino: {loc})" if loc else " (Verifique se deve usar https:// em vez de http://)"
        logger.warning(
            f"⚠️ [LUCROADS_TEST] HTTP {resp.status_code} para client_id={client_id} "
            f"| endpoint={endpoint}{redirect_hint}"
        )
        return {
            "success": False,
            "status": resp.status_code,
            "endpoint": endpoint,
            "error": f"LucroAds retornou HTTP {resp.status_code}: {(resp.text or '')[:200]}{redirect_hint}",
        }
    except Exception as exc:
        logger.error(f"❌ [LUCROADS_TEST] Erro ao testar conexão para client_id={client_id}: {exc}")
        return {
            "success": False,
            "endpoint": endpoint,
            "error": f"Não foi possível conectar ao LucroAds: {exc}",
        }


# Estado em memória dos jobs de sincronização em lote por integração (evita concorrência dupla)
LUCROADS_SYNC_JOBS: Dict[str, Dict[str, Any]] = {}


def is_valid_lucroads_payload(platform: str, payload: Any) -> bool:
    """Verifica se o payload do histórico é um evento válido para envio ao LucroAds."""
    if not isinstance(payload, dict) or not payload:
        return False
    if payload.get("test") is True or payload.get("test_mode") is True:
        return False
    if str(platform or "").strip().lower() == "hotmart":
        data_obj = payload.get("data") if isinstance(payload.get("data"), dict) else {}
        purchase_obj = data_obj.get("purchase") if isinstance(data_obj.get("purchase"), dict) else {}
        if not purchase_obj.get("transaction"):
            return False
        ev_name = str(payload.get("event") or "").upper()
        if ev_name and not ev_name.startswith("PURCHASE_"):
            return False
    return True


def should_forward_webhook_to_lucroads(db, integration, mapping, payload: Any) -> bool:
    """
    Define se um webhook recebido em tempo real deve ser encaminhado ao LucroAds:
    1. Se o gatilho casado (`mapping`) tiver `lucroads_active=True`, sempre encaminha.
    2. Se o payload for um evento válido de venda (ex.: Hotmart `PURCHASE_*` com `transaction`,
       como Order Bumps C2/C3/C4, Upsells, Reembolsos, Chargebacks ou Boletos/Pix sem gatilho
       próprio) E a integração tiver ao menos 1 gatilho ativo com `lucroads_active=True`,
       também encaminha — evitando perder C2/C3/C4 ou estornos em tempo real.
    """
    if mapping is not None and getattr(mapping, "lucroads_active", False) is True:
        return True

    if not integration or not is_valid_lucroads_payload(getattr(integration, "platform", ""), payload):
        return False

    try:
        active_lucroads_mapping = (
            db.query(models.WebhookEventMapping)
            .filter(
                models.WebhookEventMapping.integration_id == integration.id,
                models.WebhookEventMapping.is_active == True,
                models.WebhookEventMapping.lucroads_active == True,
            )
            .first()
        )
        return bool(
            active_lucroads_mapping
            and getattr(active_lucroads_mapping, "lucroads_active", False) is True
        )
    except Exception as exc:
        logger.warning(f"⚠️ [LUCROADS] Erro ao verificar opt-in da integração {getattr(integration, 'id', None)}: {exc}")
        return False


def get_lucroads_sync_status(integration_id: str, client_id: int) -> Optional[Dict[str, Any]]:
    job = LUCROADS_SYNC_JOBS.get(str(integration_id))
    if not job or job.get("client_id") != client_id:
        return None
    return dict(job)


async def run_lucroads_history_sync_job(
    *,
    integration_id: str,
    client_id: int,
    platform: str,
    total_candidates: int,
    history_ids: Optional[List[int]] = None,
    filters: Optional[Dict[str, Any]] = None,
    batch_size: int = DEFAULT_BATCH_SIZE,
    page_size: int = 200,
) -> Dict[str, Any]:
    """
    Processa TODOS os registros do histórico em background paginando por cursor (id > last_id),
    enviando em lotes de 50 eventos para o LucroAds sem limite de 500 e sem timeout HTTP.
    """
    import uuid
    from services.webhook_history_filters import apply_webhook_history_filters

    key = str(integration_id)
    platform_clean = str(platform or "hotmart").strip().lower() or "hotmart"
    safe_batch = max(1, min(int(batch_size or DEFAULT_BATCH_SIZE), MAX_BATCH_SIZE))
    safe_page = max(safe_batch, min(int(page_size or 200), 500))

    state: Dict[str, Any] = {
        "integration_id": key,
        "client_id": client_id,
        "status": "running",
        "total": int(total_candidates),
        "scanned": 0,
        "sent": 0,
        "failed": 0,
        "skipped": 0,
        "batches": 0,
        "last_error": None,
        "started_at": datetime.now(timezone.utc).isoformat(),
        "finished_at": None,
    }
    LUCROADS_SYNC_JOBS[key] = state

    db = SessionLocal()
    try:
        uuid_obj = uuid.UUID(key)
        last_id = 0
        pending_events: List[Dict[str, Any]] = []

        async def _flush_pending() -> None:
            nonlocal pending_events
            if not pending_events:
                return
            chunk_to_send = pending_events
            pending_events = []
            res = await forward_batch_to_lucroads(
                chunk_to_send,
                client_id=client_id,
                batch_size=safe_batch,
            )
            state["sent"] += int(res.get("processed", 0))
            state["failed"] += int(res.get("failed", 0))
            state["batches"] += int(res.get("batches", 0))
            errs = res.get("errors") or []
            if errs:
                first = errs[0]
                state["last_error"] = (
                    first if isinstance(first, str)
                    else (first.get("error") or first.get("detail") or str(first)) if isinstance(first, dict)
                    else str(first)
                )

        while True:
            query = db.query(models.WebhookHistory).filter(
                models.WebhookHistory.integration_id == uuid_obj,
                models.WebhookHistory.id > last_id,
            )
            if history_ids:
                query = query.filter(models.WebhookHistory.id.in_(history_ids))
            elif filters:
                query = apply_webhook_history_filters(
                    query,
                    status=filters.get("status"),
                    search=filters.get("search"),
                    mapping=filters.get("mapping"),
                    manychat_status=filters.get("manychat_status"),
                    date_from=filters.get("date_from"),
                    date_to=filters.get("date_to"),
                    stress_test=filters.get("stress_test") or "exclude",
                )

            rows = (
                query.order_by(models.WebhookHistory.id.asc())
                .limit(safe_page)
                .all()
            )
            if not rows:
                break

            for row in rows:
                last_id = row.id
                state["scanned"] += 1
                if is_valid_lucroads_payload(platform_clean, row.payload):
                    pending_events.append({"platform": platform_clean, "payload": row.payload})
                    if len(pending_events) >= safe_batch:
                        await _flush_pending()
                else:
                    state["skipped"] += 1

            # Garante que total nunca fique menor que scanned se entraram novos registros
            if state["scanned"] > state["total"]:
                state["total"] = state["scanned"]

        await _flush_pending()

        state["status"] = "completed"
        state["finished_at"] = datetime.now(timezone.utc).isoformat()
        logger.info(
            f"✅ [LUCROADS_SYNC_JOB] Concluído | integration_id={key} | scanned={state['scanned']} "
            f"| sent={state['sent']} | failed={state['failed']} | skipped={state['skipped']} | batches={state['batches']}"
        )
        return dict(state)
    except Exception as exc:
        state["status"] = "failed"
        state["last_error"] = str(exc)
        state["finished_at"] = datetime.now(timezone.utc).isoformat()
        logger.error(
            f"❌ [LUCROADS_SYNC_JOB] Falha inesperada | integration_id={key} | client_id={client_id} | erro={exc}"
        )
        return dict(state)
    finally:
        db.close()
