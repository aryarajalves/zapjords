"""
Backfill (17/12/2026): copia as etiquetas do contato para as conversas que foram
criadas sem herdá-las. Só adiciona, nunca remove; idempotente; guarda o valor
anterior em label_unification_backups (entity_type=conversation).

Uso:
  docker exec -w /app zapvoice_app python scripts/backfill_conversation_labels_from_contacts.py --dry-run
  docker exec -w /app zapvoice_app python scripts/backfill_conversation_labels_from_contacts.py
  (opcional) --client-id 1
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from services.unified_labels.backfill import backfill_all_conversation_labels  # noqa: E402

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Copia etiquetas do contato para as conversas")
    parser.add_argument("--dry-run", action="store_true", help="Só conta, não grava")
    parser.add_argument("--client-id", type=int, default=None, help="Só este cliente")
    args = parser.parse_args()
    results = backfill_all_conversation_labels(dry_run=args.dry_run, client_id=args.client_id)
    total = sum(r["conversations_updated"] for r in results)
    for r in results:
        if r["conversations_updated"]:
            print(f"Cliente {r['client_id']}: {r['conversations_updated']} conversa(s)")
    print(f"{'[DRY-RUN] ' if args.dry_run else ''}Total de conversas atualizadas: {total}")
