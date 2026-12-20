import models
from routers.email_marketing.config_templates import list_email_templates


def _seed_templates(db_session, total=8):
    client = models.Client(name="Empresa Paginação Email")
    db_session.add(client)
    db_session.commit()
    db_session.refresh(client)

    for i in range(1, total + 1):
        db_session.add(
            models.EmailTemplate(
                client_id=client.id,
                name=f"Template {i:02d}",
                subject=f"Assunto {i:02d}",
                body_html="<p>Corpo</p>",
                is_active=True,
            )
        )
    db_session.commit()
    return client


def test_list_email_templates_paginado_e_retrocompativel(db_session):
    client = _seed_templates(db_session, total=8)
    fake_user = models.User(email="admin@teste.com", role="admin")

    # Sem page/limit -> retorna lista direta (retrocompatível)
    todos = list_email_templates(
        page=None, limit=None, search=None, client_id=client.id, db=db_session, current_user=fake_user
    )
    assert isinstance(todos, list)
    assert len(todos) == 8

    # Página 1 com limite 6
    p1 = list_email_templates(
        page=1, limit=6, search=None, client_id=client.id, db=db_session, current_user=fake_user
    )
    assert p1["total"] == 8
    assert p1["page"] == 1
    assert p1["limit"] == 6
    assert p1["total_pages"] == 2
    assert len(p1["items"]) == 6

    # Página 2 com limite 6 (sobra 2)
    p2 = list_email_templates(
        page=2, limit=6, search=None, client_id=client.id, db=db_session, current_user=fake_user
    )
    assert len(p2["items"]) == 2
    ids_p1 = {t.id for t in p1["items"]}
    ids_p2 = {t.id for t in p2["items"]}
    assert ids_p1.isdisjoint(ids_p2)


def test_list_email_templates_filtro_search_no_where(db_session):
    client = _seed_templates(db_session, total=5)
    fake_user = models.User(email="admin@teste.com", role="admin")

    res = list_email_templates(
        page=1, limit=6, search="Template 03", client_id=client.id, db=db_session, current_user=fake_user
    )
    assert res["total"] == 1
    assert res["items"][0].name == "Template 03"
