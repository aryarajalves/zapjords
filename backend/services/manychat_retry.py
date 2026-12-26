"""Execução controlada em lote de re-tentativas do ManyChat com progresso via WebSocket."""

import asyncio
from typing import Any, Dict, List

from core.logger import logger


async def _publish_retry_progress(
    client_id: int,
    integration_id_str: str,
    status: str,
    total: int,
    processed: int,
    success: int,
    failed: int,
) -> None:
    """Publica o progresso do lote no WebSocket (best-effort, nunca interrompe o lote)."""
    try:
        from rabbitmq_client import rabbitmq

        await rabbitmq.publish_event(
            "manychat_retry_progress",
            {
                "client_id": int(client_id) if client_id is not None else None,
                "integration_id": str(integration_id_str),
                "status": status,
                "total": total,
                "processed": processed,
                "remaining": max(0, total - processed),
                "success": success,
                "failed": failed,
            },
        )
    except Exception as ws_err:
        logger.warning(f"MANYCHAT-RETRY | Erro ao emitir progresso WS: {ws_err}")


async def run_manychat_retry_batch(
    tasks_payload: List[Dict[str, Any]],
    integration_id_str: str,
) -> Dict[str, int]:
    """Executa re-tentativas do ManyChat em fila controlada e reporta progresso em tempo real."""
    from services.manychat import sync_to_manychat_and_update_history

    total = len(tasks_payload)
    client_id = tasks_payload[0]["client_id"] if tasks_payload else None

    logger.info(
        f"🔁 [MANYCHAT-RETRY] Iniciando lote de {total} contato(s) "
        f"para integração {integration_id_str}."
    )

    if total > 0:
        await _publish_retry_progress(
            client_id=client_id,
            integration_id_str=integration_id_str,
            status="running",
            total=total,
            processed=0,
            success=0,
            failed=0,
        )

    success_count = 0
    failed_count = 0
    processed_count = 0

    for idx, item in enumerate(tasks_payload):
        try:
            res = await sync_to_manychat_and_update_history(
                client_id=item["client_id"],
                name=item["name"],
                phone=item["phone"],
                tag=item["tag"],
                email=item["email"],
                history_id=item["history_id"],
                custom_field_name=item["custom_field_name"],
            )
            if isinstance(res, dict) and res.get("status") == "success":
                success_count += 1
            elif res is None:
                # Compatibilidade caso um mock/chamador não retorne dict
                success_count += 1
            else:
                failed_count += 1
        except Exception as exc:
            failed_count += 1
            logger.error(
                f"❌ [MANYCHAT-RETRY] Erro ao re-tentar histórico #{item['history_id']} "
                f"(integração {integration_id_str}): {exc}"
            )

        processed_count += 1
        is_last = idx == total - 1
        await _publish_retry_progress(
            client_id=item["client_id"],
            integration_id_str=integration_id_str,
            status="completed" if is_last else "running",
            total=total,
            processed=processed_count,
            success=success_count,
            failed=failed_count,
        )

        if not is_last:
            await asyncio.sleep(0.15)

    logger.info(
        f"✅ [MANYCHAT-RETRY] Lote finalizado para integração {integration_id_str}: "
        f"{processed_count}/{total} processado(s) ({success_count} sucesso, {failed_count} falha)."
    )
    return {
        "total": total,
        "processed": processed_count,
        "success": success_count,
        "failed": failed_count,
    }
