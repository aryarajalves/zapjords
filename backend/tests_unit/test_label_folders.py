"""Pastas de etiquetas: um nível, etiqueta em várias pastas, isolamento por cliente."""
import models
from core.security import create_access_token, get_password_hash


def _login(db, name, email):
    c = models.Client(name=name, is_active=True)
    db.add(c)
    db.commit()
    db.refresh(c)
    u = models.User(email=email, hashed_password=get_password_hash("x123456"), role="admin", is_active=True, client_id=c.id)
    u.accessible_clients.append(c)
    db.add(u)
    db.commit()
    token = create_access_token(data={"sub": email})
    return c, {"Authorization": f"Bearer {token}", "X-Client-ID": str(c.id)}


def test_pastas_crud_e_etiqueta_em_varias_pastas(client, db_session):
    c, h = _login(db_session, "Pastas A", "pastas_a@zapvoice.com.br")
    l1 = models.ChatLabel(client_id=c.id, name="comprou_astrowake", color="#111111")
    l2 = models.ChatLabel(client_id=c.id, name="bussola_lead", color="#222222")
    db_session.add_all([l1, l2])
    db_session.commit()

    f1 = client.post("/api/chat/label-folders", json={"name": "AstroWake"}, headers=h).json()
    f2 = client.post("/api/chat/label-folders", json={"name": "Compradores"}, headers=h).json()
    assert client.post("/api/chat/label-folders", json={"name": "astrowake"}, headers=h).status_code == 400

    # Mesma etiqueta em duas pastas
    assert client.post(f"/api/chat/label-folders/{f1['id']}/labels", json={"label_ids": [l1.id, l2.id]}, headers=h).json()["added"] == 2
    assert client.post(f"/api/chat/label-folders/{f2['id']}/labels", json={"label_ids": [l1.id]}, headers=h).json()["added"] == 1

    folders = {f["name"]: f for f in client.get("/api/chat/label-folders", headers=h).json()}
    assert folders["AstroWake"]["label_names"] == ["bussola_lead", "comprou_astrowake"]
    assert folders["Compradores"]["label_ids"] == [l1.id]

    # Definir pastas pela etiqueta (menu)
    r = client.put(f"/api/chat/labels/{l1.id}/folders", json={"folder_ids": [f2["id"]]}, headers=h)
    assert r.json()["folder_ids"] == [f2["id"]]
    folders = {f["name"]: f for f in client.get("/api/chat/label-folders", headers=h).json()}
    assert folders["AstroWake"]["label_ids"] == [l2.id]

    # Renomear e reordenar
    assert client.put(f"/api/chat/label-folders/{f1['id']}", json={"name": "Astro"}, headers=h).status_code == 200
    client.put("/api/chat/label-folders/reorder", json={"folder_ids": [f2["id"], f1["id"]]}, headers=h)
    names = [f["name"] for f in client.get("/api/chat/label-folders", headers=h).json()]
    assert names == ["Compradores", "Astro"]

    # Excluir pasta não exclui a etiqueta
    assert client.delete(f"/api/chat/label-folders/{f2['id']}", headers=h).status_code == 200
    assert db_session.query(models.ChatLabel).filter_by(client_id=c.id).count() == 2
    assert db_session.query(models.LabelFolderItem).filter_by(folder_id=f2["id"]).count() == 0


def test_excluir_etiqueta_tira_das_pastas_e_isola_cliente(client, db_session):
    c, h = _login(db_session, "Pastas B", "pastas_b@zapvoice.com.br")
    other, h_other = _login(db_session, "Pastas C", "pastas_c@zapvoice.com.br")
    label = models.ChatLabel(client_id=c.id, name="vip", color="#111111")
    db_session.add(label)
    db_session.commit()
    folder = client.post("/api/chat/label-folders", json={"name": "Clientes"}, headers=h).json()
    client.post(f"/api/chat/label-folders/{folder['id']}/labels", json={"label_ids": [label.id]}, headers=h)

    # Outro cliente não vê nem mexe
    assert client.get("/api/chat/label-folders", headers=h_other).json() == []
    assert client.delete(f"/api/chat/label-folders/{folder['id']}", headers=h_other).status_code == 404
    assert client.post(f"/api/chat/label-folders/{folder['id']}/labels", json={"label_ids": [label.id]}, headers=h_other).status_code == 404

    assert client.delete(f"/api/chat/labels/{label.id}", headers=h).status_code == 200
    assert client.get("/api/chat/label-folders", headers=h).json()[0]["label_ids"] == []


def test_transferir_movendo_leva_a_destino_para_as_pastas(client, db_session):
    c, h = _login(db_session, "Pastas D", "pastas_d@zapvoice.com.br")
    src = models.ChatLabel(client_id=c.id, name="antiga", color="#111111")
    db_session.add(src)
    db_session.commit()
    folder = client.post("/api/chat/label-folders", json={"name": "Lançamento"}, headers=h).json()
    client.post(f"/api/chat/label-folders/{folder['id']}/labels", json={"label_ids": [src.id]}, headers=h)

    r = client.post("/api/chat/labels/transfer", json={"source_label": "antiga", "target_label": "nova", "action": "move"}, headers=h)
    assert r.status_code == 200 and r.json()["source_deleted"] is True
    assert client.get("/api/chat/label-folders", headers=h).json()[0]["label_names"] == ["nova"]
