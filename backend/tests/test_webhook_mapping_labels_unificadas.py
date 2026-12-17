"""Campo único de etiquetas no gatilho de Integração Webhook (internal_tags + chatwoot_label)."""
import json
from types import SimpleNamespace

from schemas_domain.webhooks import WebhookEventMappingBase
from services.unified_labels.helpers import mapping_labels, merge_mapping_labels


def test_merge_junta_sem_repetir_ignorando_maiusculas_e_acentos():
    assert merge_mapping_labels(["Comprador", "VIP"], "vip, Aluno, Comprádor") == ["Comprador", "VIP", "Aluno"]


def test_merge_aceita_dado_legado_em_qualquer_formato():
    assert merge_mapping_labels('["A", "B"]', None) == ["A", "B"]
    assert merge_mapping_labels(json.dumps(json.dumps(["A"])), "C") == ["A", "C"]
    assert merge_mapping_labels(None, "") == []
    assert merge_mapping_labels(None, None) == []
    assert merge_mapping_labels(123, ["X"]) == ["X"]


def test_mapping_labels_le_os_dois_campos():
    m = SimpleNamespace(chatwoot_label=["Comprador"], internal_tags="Aluno")
    assert mapping_labels(m) == ["Comprador", "Aluno"]
    assert mapping_labels(None) == []
    assert mapping_labels(SimpleNamespace()) == []


def test_schema_nao_quebra_com_internal_tags_legado_em_lista():
    m = WebhookEventMappingBase(event_type="compra_aprovada", internal_tags=["A", "B"], chatwoot_label="X, Y")
    assert m.internal_tags == "A, B"
    assert m.chatwoot_label == ["X", "Y"]
    assert WebhookEventMappingBase(event_type="x", internal_tags="  ").internal_tags is None


def test_migracao_junta_internal_tags_e_guarda_backup():
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    import models
    from services.unified_labels.mapping_merge import merge_webhook_mapping_labels

    engine = create_engine("sqlite://")
    models.Client.metadata.create_all(engine)  # metadata real dos models (outros testes trocam database.Base)
    db = sessionmaker(bind=engine)()
    try:
        client = models.Client(name="Cliente Teste")
        db.add(client)
        db.flush()
        integ = models.WebhookIntegration(client_id=client.id, name="Hotmart", platform="hotmart")
        db.add(integ)
        db.flush()
        m1 = models.WebhookEventMapping(integration_id=integ.id, event_type="compra_aprovada", chatwoot_label=["Comprador"], internal_tags="comprador, Aluno")
        m2 = models.WebhookEventMapping(integration_id=integ.id, event_type="pix_gerado", chatwoot_label=["Pix"], internal_tags=None)
        db.add_all([m1, m2])
        db.commit()

        assert merge_webhook_mapping_labels(db) == 1
        db.refresh(m1)
        db.refresh(m2)
        assert m1.chatwoot_label == ["Comprador", "Aluno"]
        assert m1.internal_tags is None
        assert m2.chatwoot_label == ["Pix"]
        backup = db.query(models.LabelUnificationBackup).filter_by(entity_type="webhook_mapping", entity_id=m1.id).one()
        assert json.loads(backup.original_value)["internal_tags"] == "comprador, Aluno"

        assert merge_webhook_mapping_labels(db) == 0  # idempotente
    finally:
        db.close()
