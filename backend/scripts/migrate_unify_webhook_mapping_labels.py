"""
Migração de dados (17/12/2026): junta "Etiquetas internas" (internal_tags) dos
gatilhos de Integração Webhook no campo único "Etiquetas" (chatwoot_label).
Idempotente; também roda sozinha no startup do backend.

Uso: docker exec zapvoice_app python scripts/migrate_unify_webhook_mapping_labels.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.unified_labels.mapping_merge import run_webhook_mapping_label_merge  # noqa: E402

if __name__ == "__main__":
    total = run_webhook_mapping_label_merge()
    print(f"Gatilhos de webhook atualizados: {total}")
