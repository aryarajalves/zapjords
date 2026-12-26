"""Regressão: mcp_fallback_button_actions com lista vazia [] vinda de migração antiga."""

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from schemas_domain.webhooks import WebhookEventMappingBase


class TestMcpFallbackButtonActionsRegression:
    """Garante que valores legados em mcp_fallback_button_actions não causem 500."""

    def test_lista_vazia_legada_vira_dict_vazio(self):
        mapping = WebhookEventMappingBase(
            event_type="PURCHASE_APPROVED",
            mcp_fallback_button_actions=[],
        )
        assert mapping.mcp_fallback_button_actions == {}

    def test_none_permanece_none(self):
        mapping = WebhookEventMappingBase(
            event_type="PURCHASE_APPROVED",
            mcp_fallback_button_actions=None,
        )
        assert mapping.mcp_fallback_button_actions is None

    def test_dict_valido_e_preservado(self):
        acoes = {"Confirmar": {"action": "funnel", "funnel_id": 42}}
        mapping = WebhookEventMappingBase(
            event_type="PURCHASE_APPROVED",
            mcp_fallback_button_actions=acoes,
        )
        assert mapping.mcp_fallback_button_actions == acoes

    def test_string_json_dict_e_convertida(self):
        acoes = {"btn_1": 10}
        mapping = WebhookEventMappingBase(
            event_type="PURCHASE_APPROVED",
            mcp_fallback_button_actions=json.dumps(acoes),
        )
        assert mapping.mcp_fallback_button_actions == acoes

    def test_string_json_array_vira_dict_vazio(self):
        mapping = WebhookEventMappingBase(
            event_type="PURCHASE_APPROVED",
            mcp_fallback_button_actions="[]",
        )
        assert mapping.mcp_fallback_button_actions == {}

    def test_string_invalida_vira_dict_vazio(self):
        mapping = WebhookEventMappingBase(
            event_type="PURCHASE_APPROVED",
            mcp_fallback_button_actions="{json-invalido",
        )
        assert mapping.mcp_fallback_button_actions == {}

    def test_button_actions_com_string_json_array_vira_dict_vazio(self):
        mapping = WebhookEventMappingBase(
            event_type="PURCHASE_APPROVED",
            button_actions="[]",
        )
        assert mapping.button_actions == {}
