import pytest
from services.webhooks_utils import parse_webhook_payload

def test_hotmart_order_bump_real_item_with_parent_tx():
    """
    Testa o payload real de um Order Bump na Hotmart ('O timing da Lua'):
    possui is_order_bump=True e parent_purchase_transaction preenchido apontando para outra transação.
    Deve ser classificado como compra_aprovada_ob.
    """
    payload = {
        "id": "7bc3dcdb-ca69-4d05-b634-0eb5ae52ce9c",
        "data": {
            "buyer": {
                "name": "Regiele Holleben",
                "email": "regieleholleben@hotmail.com",
                "checkout_phone": "42988238474"
            },
            "product": {
                "id": 8353538,
                "name": "O timing da Lua"
            },
            "purchase": {
                "status": "APPROVED",
                "transaction": "HP3593871520",
                "price": {
                    "value": 27,
                    "currency_value": "BRL"
                },
                "order_bump": {
                    "is_order_bump": True,
                    "parent_purchase_transaction": "HP3606183485"
                }
            }
        },
        "event": "PURCHASE_APPROVED"
    }

    result = parse_webhook_payload("hotmart", payload)
    assert result["order_bump"] is True
    assert result["event_type"] == "compra_aprovada_ob"
    assert result["parent_purchase_transaction"] == "HP3606183485"
    assert result["name"] == "Regiele Holleben"
    assert result["product_name"] == "O timing da Lua"
    assert result["price"] == "27.00"


def test_hotmart_main_product_with_order_bump_flag_without_parent_tx():
    """
    Testa o payload do produto principal na Hotmart quando o checkout teve Order Bump:
    ele vem com is_order_bump=True, mas SEM parent_purchase_transaction.
    Deve permanecer como compra_aprovada (não é a entrega do Order Bump).
    """
    payload = {
        "id": "997e62be-405e-47a9-bfe0-149dcf5a9499",
        "data": {
            "buyer": {
                "name": "CARLA CIBELLI Corrêa",
                "email": "carlacscdlago@gmail.com",
                "checkout_phone": "48991101603"
            },
            "product": {
                "id": 8349168,
                "name": "Bússola Astrológica"
            },
            "purchase": {
                "status": "APPROVED",
                "transaction": "HP3606183485",
                "price": {
                    "value": 67,
                    "currency_value": "BRL"
                },
                "order_bump": {
                    "is_order_bump": True
                }
            }
        },
        "event": "PURCHASE_APPROVED"
    }

    result = parse_webhook_payload("hotmart", payload)
    assert result["order_bump"] is False
    assert result["event_type"] == "compra_aprovada"
    assert result["name"] == "CARLA CIBELLI Corrêa"
    assert result["product_name"] == "Bússola Astrológica"
    assert result["price"] == "67.00"


def test_hotmart_normal_purchase_not_order_bump():
    """Testa compra aprovada normal sem order bump na Hotmart"""
    payload = {
        "id": "111e62be-405e-47a9-bfe0-149dcf5a9499",
        "data": {
            "buyer": {
                "name": "João Silva",
                "email": "joao@gmail.com",
                "checkout_phone": "11999999999"
            },
            "product": {
                "id": 8349168,
                "name": "Bússola Astrológica"
            },
            "purchase": {
                "status": "APPROVED",
                "price": {
                    "value": 197,
                    "currency_value": "BRL"
                },
                "order_bump": {
                    "is_order_bump": False
                }
            }
        },
        "event": "PURCHASE_APPROVED"
    }

    result = parse_webhook_payload("hotmart", payload)
    assert result["order_bump"] is False
    assert result["event_type"] == "compra_aprovada"
