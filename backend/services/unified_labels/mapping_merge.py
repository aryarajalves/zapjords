"""
Junção dos dois campos de etiqueta do gatilho de Integração Webhook.

Antes o mapeamento tinha "Etiquetas na conversa" (`chatwoot_label`, lista JSON) e
"Etiquetas internas" (`internal_tags`, texto 'a, b'). Agora é um campo só
(`chatwoot_label`). Esta rotina copia as internas para a lista unificada, sem
repetir nomes (ignora maiúsculas/acentos), guarda o valor anterior em
`label_unification_backups` e limpa `internal_tags`. É idempotente: só toca
mapeamentos que ainda têm `internal_tags` preenchido.
"""
import json

from core.logger import logger
from .helpers import merge_mapping_labels

BACKUP_ENTITY = "webhook_mapping"


def merge_webhook_mapping_labels(db) -> int:
    """Junta `internal_tags` em `chatwoot_label` em todos os mapeamentos pendentes. Retorna quantos mudaram."""
    import models

    pending = (
        db.query(models.WebhookEventMapping, models.WebhookIntegration.client_id)
        .join(models.WebhookIntegration, models.WebhookEventMapping.integration_id == models.WebhookIntegration.id)
        .filter(models.WebhookEventMapping.internal_tags.isnot(None), models.WebhookEventMapping.internal_tags != "")
        .all()
    )
    changed = 0
    for mapping, client_id in pending:
        try:
            original = {"chatwoot_label": mapping.chatwoot_label, "internal_tags": mapping.internal_tags}
            db.add(models.LabelUnificationBackup(
                client_id=client_id, entity_type=BACKUP_ENTITY, entity_id=mapping.id,
                original_value=json.dumps(original, ensure_ascii=False, default=str),
            ))
            mapping.chatwoot_label = merge_mapping_labels(mapping.chatwoot_label, mapping.internal_tags)
            mapping.internal_tags = None
            changed += 1
        except Exception as e:
            logger.error(f"❌ [ETIQUETAS] Falha ao juntar etiquetas do mapeamento #{mapping.id} (cliente {client_id}): {e}")
    if changed:
        db.commit()
        logger.info(f"🏷️ [ETIQUETAS] Etiquetas internas juntadas ao campo único em {changed} gatilho(s) de webhook.")
    return changed


def run_webhook_mapping_label_merge() -> int:
    """Versão com sessão própria, segura para o startup (nunca derruba o boot)."""
    from database import SessionLocal

    db = SessionLocal()
    try:
        return merge_webhook_mapping_labels(db)
    except Exception as e:
        db.rollback()
        logger.error(f"❌ [ETIQUETAS] Erro na junção das etiquetas dos gatilhos de webhook: {e}", exc_info=True)
        return 0
    finally:
        db.close()
