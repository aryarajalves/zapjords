import os
import sys
import unittest
from unittest.mock import MagicMock

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.modules.setdefault('rabbitmq_client', MagicMock())
sys.path.append(os.path.join(os.path.dirname(__file__), ".."))

import models
from routers.triggers.details import get_trigger_messages, strip_retry_suffix

ERR_A = "(#131000) Algo deu errado"
ERR_B = "(#131016) Serviço indisponível"


def test_strip_retry_suffix_remove_agendamento():
    assert strip_retry_suffix(f"{ERR_A} (Tentativa 1/3 agendada em 3 min)") == ERR_A
    assert strip_retry_suffix(f"{ERR_A} (Tentativa 2/3 agendada em 3 min)") == ERR_A
    assert strip_retry_suffix(ERR_B) == ERR_B
    assert strip_retry_suffix(None) == ""


class TestRetryingErrorFilter(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        engine = create_engine("sqlite:///:memory:")
        models.Base.metadata.create_all(engine)
        self.db = sessionmaker(bind=engine)()
        self.db.add(models.ScheduledTrigger(id=1, client_id=1, is_bulk=False, status="processing"))
        rows = [
            ("5511900000001", "retrying", f"{ERR_A} (Tentativa 1/3 agendada em 3 min)"),
            ("5511900000002", "retrying", f"{ERR_A} (Tentativa 2/3 agendada em 3 min)"),
            ("5511900000003", "retrying", f"{ERR_B} (Tentativa 1/3 agendada em 3 min)"),
            ("5511900000004", "failed", "Outro erro definitivo"),
        ]
        for i, (phone, status, reason) in enumerate(rows, start=1):
            self.db.add(models.MessageStatus(id=i, trigger_id=1, phone_number=phone, status=status, failure_reason=reason))
        self.db.commit()

    def tearDown(self):
        self.db.close()

    async def _call(self, **kwargs):
        return await get_trigger_messages(
            trigger_id=1, status_filter="retrying", message_type=None, search_phone=None,
            filter_ddi=None, filter_ddd=None, limit=20, skip=0, client_id=1,
            db=self.db, current_user=MagicMock(), **kwargs
        )

    async def test_lista_tipos_de_erro_agrupados_com_contagem(self):
        data = await self._call(failure_reason=None)
        self.assertEqual(data["failure_reasons"], sorted([ERR_A, ERR_B]))
        self.assertEqual(data["failure_reason_counts"], {ERR_A: 2, ERR_B: 1})
        self.assertEqual(data["total"], 3)

    async def test_filtra_pelo_tipo_de_erro(self):
        data = await self._call(failure_reason=ERR_A)
        self.assertEqual(data["total"], 2)
        phones = sorted(i["phone_number"] for i in data["items"])
        self.assertEqual(phones, ["5511900000001", "5511900000002"])
        # Opções do dropdown continuam completas mesmo com filtro aplicado
        self.assertEqual(data["failure_reason_counts"], {ERR_A: 2, ERR_B: 1})
