"""Onde cada etiqueta é usada (configurações ativas) e renomear também nas configurações."""
import models
from services.unified_labels import apply_label_in_configs, collect_label_usages, rename_label_in_configs, replace_label_everywhere


def _setup(db):
    c = models.Client(name="UL uso", is_active=True)
    db.add(c)
    db.commit()
    db.refresh(c)
    db.add_all([
        models.RecurringTrigger(client_id=c.id, template_name="promo", tag="Cliente VIP", is_active=True, frequency="weekly"),
        models.RecurringTrigger(client_id=c.id, template_name="velho", tag="Cliente VIP", is_active=False, frequency="weekly"),
        models.ChatAutoTagRule(client_id=c.id, name="Regra VIP", keywords=["vip"],
                               conversation_labels=["cliente vip"], contact_tags=[], is_active=True),
        models.Funnel(client_id=c.id, name="Funil VIP", steps={"nodes": [
            {"id": "1", "type": "conditionNode", "data": {"tags": ["Cliente VIP", "Outra"]}},
            {"id": "2", "type": "messageNode", "data": {"label": "Cliente VIP"}},  # não é etiqueta
        ], "edges": []}),
        models.AppConfig(client_id=c.id, key="WA_HUMAN_LABEL", value="Cliente VIP"),
    ])
    db.commit()
    return c


def test_lista_onde_a_etiqueta_e_usada_so_em_configuracoes_ativas(db_session):
    c = _setup(db_session)
    usages = collect_label_usages(db_session, c.id)["cliente vip"]
    places = sorted(u["place"] for u in usages)
    assert places == sorted([
        "Disparo recorrente", "Regra automática do Chat", "Funil", "Configurações do WhatsApp"
    ])
    funnel_use = next(u for u in usages if u["place"] == "Funil")
    assert funnel_use["title"] == "Funil VIP" and funnel_use["view"] == "funnels"


def test_renomear_atualiza_as_configuracoes(db_session):
    c = _setup(db_session)
    changed = rename_label_in_configs(db_session, c.id, "Cliente VIP", "VIP Ouro")
    db_session.commit()
    assert changed == 4

    rec = db_session.query(models.RecurringTrigger).filter_by(client_id=c.id, is_active=True).one()
    assert rec.tag == "VIP Ouro"
    old = db_session.query(models.RecurringTrigger).filter_by(client_id=c.id, is_active=False).one()
    assert old.tag == "Cliente VIP"  # inativo não é tocado
    rule = db_session.query(models.ChatAutoTagRule).filter_by(client_id=c.id).one()
    assert rule.conversation_labels == ["VIP Ouro"]
    funnel = db_session.query(models.Funnel).filter_by(client_id=c.id).one()
    nodes = funnel.steps["nodes"]
    assert nodes[0]["data"]["tags"] == ["VIP Ouro", "Outra"]
    assert nodes[1]["data"]["label"] == "Cliente VIP"
    cfg = db_session.query(models.AppConfig).filter_by(client_id=c.id, key="WA_HUMAN_LABEL").one()
    assert cfg.value == "VIP Ouro"
    assert "vip ouro" in collect_label_usages(db_session, c.id)


def test_integracao_webhook_aparece_e_e_renomeada(db_session):
    import uuid
    c = models.Client(name="UL webhook", is_active=True)
    db_session.add(c)
    db_session.commit()
    integ = models.WebhookIntegration(id=uuid.uuid4(), client_id=c.id, name="Hotmart", platform="hotmart")
    db_session.add(integ)
    db_session.commit()
    db_session.add(models.WebhookEventMapping(
        integration_id=integ.id, event_type="compra_aprovada",
        chatwoot_label=["Compra Aprovada"], internal_tags="compra aprovada, outra", is_active=True,
    ))
    db_session.commit()

    uses = collect_label_usages(db_session, c.id)["compra aprovada"]
    assert {u["field"] for u in uses} == {"Etiquetas na conversa", "Etiquetas internas"}
    assert uses[0]["title"] == "Hotmart → compra_aprovada"

    assert rename_label_in_configs(db_session, c.id, "Compra Aprovada", "Comprou") == 2
    db_session.commit()
    m = db_session.query(models.WebhookEventMapping).one()
    assert m.chatwoot_label == ["Comprou"]
    assert m.internal_tags == "Comprou, outra"


def test_lista_salva_como_texto_json():
    from services.unified_labels.usage import _names, _renamed
    assert _names('["compra-aprovada", "robo"]') == ["compra-aprovada", "robo"]
    assert _renamed('["compra-aprovada", "robo"]', "robo", "humano") == '["compra-aprovada", "humano"]'


def test_copiar_adiciona_so_onde_cabem_varias_etiquetas(db_session):
    c = _setup(db_session)
    changed = apply_label_in_configs(db_session, c.id, "Cliente VIP", "VIP Ouro", "copy")
    db_session.commit()
    assert changed == 2  # regra automática (lista) e nó de condição (lista)

    rule = db_session.query(models.ChatAutoTagRule).filter_by(client_id=c.id).one()
    assert rule.conversation_labels == ["cliente vip", "VIP Ouro"]
    funnel = db_session.query(models.Funnel).filter_by(client_id=c.id).one()
    assert funnel.steps["nodes"][0]["data"]["tags"] == ["Cliente VIP", "Outra", "VIP Ouro"]
    # campos de uma etiqueta só ficam como estavam
    rec = db_session.query(models.RecurringTrigger).filter_by(client_id=c.id, is_active=True).one()
    assert rec.tag == "Cliente VIP"
    cfg = db_session.query(models.AppConfig).filter_by(client_id=c.id, key="WA_HUMAN_LABEL").one()
    assert cfg.value == "Cliente VIP"


def test_transferir_inclui_contatos_sem_conversa(db_session):
    c = models.Client(name="UL transfer", is_active=True)
    db_session.add(c)
    db_session.commit()
    db_session.add_all([
        models.WebhookLead(client_id=c.id, phone="5511999990001", name="Sem conversa", tags="Origem, outra"),
        models.WebhookLead(client_id=c.id, phone="5511999990002", name="Outro", tags="outra"),
    ])
    db_session.commit()

    moved = replace_label_everywhere(db_session, c.id, "Origem", "Destino")
    db_session.commit()
    assert moved["leads"] == 1
    lead = db_session.query(models.WebhookLead).filter_by(phone="5511999990001").one()
    assert lead.tags == "outra, Destino"

    copied = replace_label_everywhere(db_session, c.id, "Destino", "Extra", keep_old=True)
    db_session.commit()
    assert copied["leads"] == 1
    db_session.refresh(lead)
    assert lead.tags == "outra, Destino, Extra"
