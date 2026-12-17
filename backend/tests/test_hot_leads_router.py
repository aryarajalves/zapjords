import sys
import os
import unittest
from unittest.mock import MagicMock, patch
from datetime import datetime

# Configure SQLite DB for tests
os.environ["DATABASE_URL"] = "sqlite:////tmp/test_hot_leads_router.db"
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Mock RabbitMQ
sys.modules['rabbitmq_client'] = MagicMock()
import rabbitmq_client
rabbitmq_client.rabbitmq = MagicMock()

import models
import schemas
from database import SessionLocal, engine
from models.trigger import HotLead
from models.auth import User

# Recreate tables to ensure schema matches
models.Base.metadata.create_all(bind=engine)

class TestHotLeadsRouter(unittest.TestCase):
    def setUp(self):
        self.db = SessionLocal()
        self.client_id = 777
        
        # Clean up existing test data
        self.db.query(HotLead).filter(HotLead.client_id == self.client_id).delete()
        self.db.query(User).filter(User.client_id == self.client_id).delete()
        self.db.commit()

        # Create test users
        self.seller_1 = User(
            client_id=self.client_id,
            email="seller1@test.com",
            full_name="Seller One",
            role="vendedor",
            is_active=True
        )
        self.seller_2 = User(
            client_id=self.client_id,
            email="seller2@test.com",
            full_name="Seller Two",
            role="vendedor",
            is_active=True
        )
        self.admin_user = User(
            client_id=self.client_id,
            email="admin@test.com",
            full_name="Admin User",
            role="admin",
            is_active=True
        )
        
        self.db.add_all([self.seller_1, self.seller_2, self.admin_user])
        self.db.commit()
        self.db.refresh(self.seller_1)
        self.db.refresh(self.seller_2)
        self.db.refresh(self.admin_user)

        # Create hot leads:
        # 1. Assigned to Seller 1
        self.lead_assigned_to_1 = HotLead(
            client_id=self.client_id,
            contact_name="Lead 1",
            contact_phone="5585911111111",
            alert_name="Alert A",
            priority="Alta",
            assigned_user_id=self.seller_1.id
        )
        # 2. Assigned to Seller 2
        self.lead_assigned_to_2 = HotLead(
            client_id=self.client_id,
            contact_name="Lead 2",
            contact_phone="5585922222222",
            alert_name="Alert B",
            priority="Média",
            assigned_user_id=self.seller_2.id
        )
        # 3. Unassigned
        self.lead_unassigned = HotLead(
            client_id=self.client_id,
            contact_name="Lead 3",
            contact_phone="5585933333333",
            alert_name="Alert C",
            priority="Baixa",
            assigned_user_id=None
        )

        self.db.add_all([self.lead_assigned_to_1, self.lead_assigned_to_2, self.lead_unassigned])
        self.db.commit()

    def tearDown(self):
        self.db.query(HotLead).filter(HotLead.client_id == self.client_id).delete()
        self.db.query(User).filter(User.client_id == self.client_id).delete()
        self.db.commit()
        self.db.close()

    def test_list_hot_leads_as_admin(self):
        """Valida que administradores enxergam todos os leads do cliente"""
        from routers.hot_leads import list_hot_leads
        
        res = list_hot_leads(
            x_client_id=self.client_id,
            db=self.db,
            current_user=self.admin_user
        )
        
        self.assertEqual(res.total, 3)
        names = [item.contact_name for item in res.items]
        self.assertIn("Lead 1", names)
        self.assertIn("Lead 2", names)
        self.assertIn("Lead 3", names)

    def test_list_hot_leads_as_seller(self):
        """Valida que vendedores só enxergam seus próprios leads ou leads não atribuídos"""
        from routers.hot_leads import list_hot_leads
        
        res = list_hot_leads(
            x_client_id=self.client_id,
            db=self.db,
            current_user=self.seller_1
        )
        
        # Deve retornar 2 leads: o atribuído ao Seller 1 e o não atribuído
        self.assertEqual(res.total, 2)
        names = [item.contact_name for item in res.items]
        self.assertIn("Lead 1", names)
        self.assertNotIn("Lead 2", names) # Atribuído ao Seller 2
        self.assertIn("Lead 3", names) # Não atribuído

    # ---- Marcação manual pelo menu da conversa (Atendimento) ----
    def _mark(self, user, phone, priority="Alta", name="Contato Manual"):
        from fastapi import BackgroundTasks
        from routers.hot_leads import mark_hot_lead_manually
        bg = BackgroundTasks()
        res = mark_hot_lead_manually(
            data=schemas.HotLeadManualMark(contact_phone=phone, contact_name=name, priority=priority),
            background_tasks=bg,
            x_client_id=self.client_id,
            db=self.db,
            current_user=user,
        )
        return res, bg

    def test_manual_mark_creates_lead_and_publishes_event(self):
        res, bg = self._mark(self.admin_user, "+55 (85) 94444-4444", "Alta")
        self.assertTrue(res["created"])
        self.assertEqual(res["lead"]["priority"], "Alta")
        self.assertEqual(res["lead"]["contact_phone"], "5585944444444")
        self.assertEqual(res["lead"]["alert_name"], "Marcado no Atendimento")
        self.assertEqual(bg.tasks[0].args[0], "new_hot_lead")
        self.assertEqual(bg.tasks[0].args[1]["client_id"], self.client_id)

    def test_manual_mark_existing_phone_updates_priority_without_duplicate(self):
        res, bg = self._mark(self.admin_user, "+55 85 93333-3333", "Alta")
        self.assertFalse(res["created"])
        self.assertEqual(res["lead"]["id"], self.lead_unassigned.id)
        self.assertEqual(res["lead"]["priority"], "Alta")
        self.assertEqual(bg.tasks[0].args[0], "hot_lead_updated")
        total = self.db.query(HotLead).filter(HotLead.client_id == self.client_id).count()
        self.assertEqual(total, 3)

    def test_manual_mark_by_seller_assigns_to_self(self):
        res, _ = self._mark(self.seller_1, "5585955555555", "Baixa")
        self.assertEqual(res["lead"]["assigned_user_id"], self.seller_1.id)

    def test_manual_mark_seller_cannot_change_other_sellers_lead(self):
        from fastapi import HTTPException
        with self.assertRaises(HTTPException) as ctx:
            self._mark(self.seller_1, "5585922222222", "Baixa")
        self.assertEqual(ctx.exception.status_code, 403)

    def test_manual_mark_rejects_invalid_priority(self):
        with self.assertRaises(Exception):
            schemas.HotLeadManualMark(contact_phone="5585955555555", priority="Urgente")

    def test_get_by_phone(self):
        from routers.hot_leads import get_hot_lead_by_phone
        found = get_hot_lead_by_phone(phone="85 91111-1111", x_client_id=self.client_id, db=self.db, current_user=self.admin_user)
        self.assertIsNone(found["lead"])  # sem DDI não casa com 5585...
        found = get_hot_lead_by_phone(phone="+55 85 91111-1111", x_client_id=self.client_id, db=self.db, current_user=self.admin_user)
        self.assertEqual(found["lead"]["id"], self.lead_assigned_to_1.id)
        other = get_hot_lead_by_phone(phone="5585911111111", x_client_id=999999, db=self.db, current_user=self.admin_user)
        self.assertIsNone(other["lead"])

    def test_phone_map_respects_seller_visibility(self):
        from routers.hot_leads import get_hot_lead_phone_map
        admin_map = {i["phone"]: i["priority"] for i in get_hot_lead_phone_map(x_client_id=self.client_id, db=self.db, current_user=self.admin_user)["items"]}
        self.assertEqual(admin_map, {"5585911111111": "Alta", "5585922222222": "Média", "5585933333333": "Baixa"})
        seller_map = {i["phone"] for i in get_hot_lead_phone_map(x_client_id=self.client_id, db=self.db, current_user=self.seller_1)["items"]}
        self.assertEqual(seller_map, {"5585911111111", "5585933333333"})

if __name__ == "__main__":
    unittest.main()
