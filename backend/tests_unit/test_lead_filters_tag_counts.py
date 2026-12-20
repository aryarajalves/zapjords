import models
from routers.leads.query_routes import get_lead_filters


def test_get_lead_filters_retorna_tag_counts_e_respeita_only_with_email(db_session):
    client = models.Client(name="Empresa Tag Counts")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    db_session.add_all([
        models.WebhookLead(client_id=client.id, phone="5511999990001", email="a@teste.com", tags="VIP, Compra"),
        models.WebhookLead(client_id=client.id, phone="5511999990002", email="b@teste.com", tags="vip, vip"),
        models.WebhookLead(client_id=client.id, phone="5511999990003", email="", tags="VIP"),
        models.WebhookLead(client_id=client.id, phone="5511999990004", email=None, tags="SemEmail"),
    ])
    db_session.commit()

    fake_user = models.User(email="admin@teste.com", role="admin")

    res_all = get_lead_filters(
        only_leads=True, only_with_email=False, client_id=client.id, db=db_session, current_user=fake_user
    )
    assert res_all["tag_counts"]["VIP"] == 3
    assert res_all["tag_counts"]["Compra"] == 1
    assert res_all["tag_counts"]["SemEmail"] == 1

    res_email = get_lead_filters(
        only_leads=True, only_with_email=True, client_id=client.id, db=db_session, current_user=fake_user
    )
    assert res_email["tag_counts"]["VIP"] == 2
    assert res_email["tag_counts"]["Compra"] == 1
    assert "SemEmail" not in res_email["tag_counts"]
