import os
import sys
import unittest
from unittest.mock import MagicMock

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.modules.setdefault('rabbitmq_client', MagicMock())
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

import models
from routers.triggers.details import get_trigger_messages
from services.trigger_contact_tags import TagFilter, count_tags

PHONES = ["5511900000001", "5511900000002", "5511900000003", "5511900000004"]


def test_tag_filter_ou_e_exclusao():
    assert TagFilter(["vip", "Lead Frio"], None, "OR").matches(["VIP"])
    assert not TagFilter(["vip", "lead frio"], None, "AND").matches(["vip"])
    assert TagFilter(["vip", "lead frio"], None, "AND").matches(["Lead  Frio", "Vip", "outra"])
    assert not TagFilter(None, ["comprou"], "OR").matches(["vip", "Comprou"])
    assert TagFilter(None, ["comprou"], "OR").matches([])
    assert not TagFilter(object(), object()).active  # objeto Query do FastAPI é ignorado


def test_count_tags_agrupa_por_nome_normalizado():
    result = count_tags([["VIP", "Lead"], ["vip"], []])
    assert result == [{"name": "Lead", "count": 1}, {"name": "VIP", "count": 2}]


class TestTriggerContactsTagFilter(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        engine = create_engine("sqlite:///:memory:")
        models.Base.metadata.create_all(engine)
        self.db = sessionmaker(bind=engine)()
        self.db.add(models.ScheduledTrigger(
            id=1, client_id=1, is_bulk=False, status="completed",
            contacts_list=[{"phone": p} for p in PHONES]
        ))
        lead_tags = {PHONES[0]: "VIP, Lead Frio", PHONES[1]: "vip", PHONES[2]: "Comprou"}
        for i, (phone, tags) in enumerate(lead_tags.items(), start=1):
            self.db.add(models.WebhookLead(id=i, client_id=1, phone=phone, tags=tags))
        # Outro cliente com a mesma etiqueta não pode vazar
        self.db.add(models.WebhookLead(id=99, client_id=2, phone=PHONES[3], tags="VIP"))
        for i, phone in enumerate(PHONES, start=1):
            self.db.add(models.MessageStatus(id=i, trigger_id=1, phone_number=phone, status="sent"))
        self.db.commit()

    def tearDown(self):
        self.db.close()

    async def _call(self, status_filter="sent", **kwargs):
        params = dict(
            trigger_id=1, status_filter=status_filter, message_type=None, failure_reason=None,
            search_phone=None, filter_ddi=None, filter_ddd=None, tags=None, exclude_tags=None,
            tag_mode="OR", limit=20, skip=0, client_id=1, db=self.db, current_user=MagicMock()
        )
        params.update(kwargs)
        return await get_trigger_messages(**params)

    async def test_lista_etiquetas_disponiveis_e_na_linha(self):
        data = await self._call()
        self.assertEqual(data["available_tags"], [
            {"name": "Comprou", "count": 1}, {"name": "Lead Frio", "count": 1}, {"name": "VIP", "count": 2}
        ])
        by_phone = {i["phone_number"]: i["lead_tags"] for i in data["items"]}
        self.assertEqual(by_phone[PHONES[0]], "VIP, Lead Frio")
        self.assertIsNone(by_phone[PHONES[3]])

    async def test_filtra_qualquer_e_todas(self):
        data = await self._call(tags=["vip"], tag_mode="OR")
        self.assertEqual(sorted(i["phone_number"] for i in data["items"]), PHONES[:2])
        data = await self._call(tags=["vip", "lead frio"], tag_mode="AND")
        self.assertEqual([i["phone_number"] for i in data["items"]], [PHONES[0]])
        self.assertEqual(data["total"], 1)

    async def test_exclui_etiqueta(self):
        data = await self._call(exclude_tags=["Comprou"])
        self.assertEqual(sorted(i["phone_number"] for i in data["items"]), [PHONES[0], PHONES[1], PHONES[3]])

    async def test_total_na_lista_vem_do_backend_com_etiquetas_e_filtro(self):
        data = await self._call(status_filter="total")
        self.assertEqual(data["total"], 4)
        self.assertTrue(all(i["is_bulk_raw"] and not i["is_remaining"] for i in data["items"]))
        data = await self._call(status_filter="total", tags=["vip", "comprou"], tag_mode="OR")
        self.assertEqual(sorted(i["phone_number"] for i in data["items"]), PHONES[:3])
        self.assertEqual(data["counts"]["total"], 4)
