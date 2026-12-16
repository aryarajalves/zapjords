from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import models
from database import Base
from services.webhook_automation.ab_test import prepare_mapping_ab_config
from services.webhook_automation.ab_variables import (
    build_ab_components_by_variant,
    get_template_header_format,
    get_variant_variables_mapping,
)


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(bind=engine)()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


MAIN_MAP = [
    {"key": "1", "value": "name", "type": "body"},
    {"key": "2", "value": "product_name", "type": "body"},
]
B_MAP = [
    {"key": "1", "value": "email", "type": "body"},
    {"key": "header", "value": "custom", "custom_value": "https://cdn.test/capa.png", "type": "header"},
]


def _mapping(variants):
    return SimpleNamespace(
        variables_mapping=MAIN_MAP,
        ab_test_config={"enabled": True, "variants": variants},
    )


def test_variant_a_uses_main_mapping_and_b_uses_its_own():
    m = _mapping([
        {"key": "A", "template_name": "tpl_a", "variables_mapping": B_MAP},
        {"key": "B", "template_name": "tpl_b", "variables_mapping": B_MAP},
    ])
    assert get_variant_variables_mapping(m, None) == MAIN_MAP
    assert get_variant_variables_mapping(m, m.ab_test_config["variants"][0]) == MAIN_MAP
    assert get_variant_variables_mapping(m, m.ab_test_config["variants"][1]) == B_MAP


def test_variant_without_own_mapping_inherits_main_mapping():
    m = _mapping([{"key": "A", "template_name": "tpl_a"}, {"key": "B", "template_name": "tpl_b"}])
    assert get_variant_variables_mapping(m, m.ab_test_config["variants"][1]) == MAIN_MAP


def test_prepare_mapping_ab_config_keeps_variables_mapping_of_b_only():
    cfg = prepare_mapping_ab_config({
        "enabled": True,
        "variants": [
            {"key": "A", "template_name": "tpl_a", "weight": 50, "variables_mapping": B_MAP},
            {"key": "B", "template_name": "tpl_b", "weight": 50, "variables_mapping": B_MAP},
        ],
    })
    by_key = {v["key"]: v for v in cfg["variants"]}
    assert "variables_mapping" not in by_key["A"]
    assert by_key["B"]["variables_mapping"] == B_MAP


def test_build_components_per_variant_uses_each_template_header(db_session):
    db_session.add_all([
        models.WhatsAppTemplateCache(
            id=1, client_id=7, name="tpl_a", language="pt_BR",
            components=[{"type": "BODY", "text": "Oi {{1}}, {{2}}"}],
        ),
        models.WhatsAppTemplateCache(
            id=2, client_id=7, name="tpl_b", language="pt_BR",
            components=[{"type": "HEADER", "format": "IMAGE"}, {"type": "BODY", "text": "E-mail {{1}}"}],
        ),
    ])
    db_session.commit()

    assert get_template_header_format(db_session, 7, "tpl_a") == "NONE"
    assert get_template_header_format(db_session, 7, "tpl_b") == "IMAGE"
    assert get_template_header_format(db_session, 99, "tpl_b") is None

    m = _mapping([
        {"key": "A", "template_name": "tpl_a"},
        {"key": "B", "template_name": "tpl_b", "variables_mapping": B_MAP},
    ])
    variables = {"name": "Ana", "product_name": "Curso", "email": "ana@teste.com"}
    comps = build_ab_components_by_variant(db_session, 7, m, {}, variables)

    body_a = next(c for c in comps["A"] if c["type"] == "body")
    assert [p["text"] for p in body_a["parameters"]] == ["Ana", "Curso"]

    body_b = next(c for c in comps["B"] if c["type"] == "body")
    assert [p["text"] for p in body_b["parameters"]] == ["ana@teste.com"]
    header_b = next(c for c in comps["B"] if c["type"] == "header")
    assert header_b["parameters"][0]["image"]["link"] == "https://cdn.test/capa.png"


def test_build_components_returns_empty_when_ab_disabled(db_session):
    m = SimpleNamespace(variables_mapping=MAIN_MAP, ab_test_config=None)
    assert build_ab_components_by_variant(db_session, 7, m, {}, {}) == {}
