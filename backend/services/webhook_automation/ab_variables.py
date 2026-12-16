"""
Mapeamento de variáveis por variante no Teste A/B dos gatilhos de Webhook.

Regra: a Variante A usa o `variables_mapping` principal do gatilho (o template
do gatilho é sempre o da Variante A). As Variantes B, C e D usam o
`variables_mapping` salvo dentro da própria variante em `ab_test_config`; se
ainda não tiverem um (gatilhos antigos), herdam o mapeamento principal.
"""
from typing import Any, Dict, List, Optional, Union

from sqlalchemy.orm import Session

import models
from core.logger import logger
from services.webhooks_parsing.variable_mapper import extract_mapped_variables


def get_variant_variables_mapping(mapping: Any, variant: Optional[Dict[str, Any]]) -> Union[list, dict]:
    """Retorna o mapeamento de variáveis a usar para a variante escolhida."""
    main_mapping = getattr(mapping, "variables_mapping", None) or []
    if not variant or str(variant.get("key") or "").upper() == "A":
        return main_mapping
    own = variant.get("variables_mapping")
    if isinstance(own, list) and len(own) > 0:
        return own
    return main_mapping


def get_template_header_format(db: Session, client_id: int, template_name: Optional[str]) -> Optional[str]:
    """Formato do HEADER do template (IMAGE/VIDEO/DOCUMENT/TEXT), 'NONE' sem header, None se não achar."""
    if not template_name:
        return None
    try:
        tpl = (
            db.query(models.WhatsAppTemplateCache)
            .filter(
                models.WhatsAppTemplateCache.client_id == client_id,
                models.WhatsAppTemplateCache.name == template_name,
            )
            .first()
        )
    except Exception as e:
        logger.error(f"[WEBHOOK_AB_VARS] Erro ao buscar header do template '{template_name}' (cliente {client_id}): {e}")
        return None
    if not tpl or not isinstance(tpl.components, list) or not tpl.components:
        return None
    header = next((c for c in tpl.components if str(c.get("type", "")).upper() == "HEADER"), None)
    return header.get("format") if header else "NONE"


def build_ab_components_by_variant(
    db: Session,
    client_id: int,
    mapping: Any,
    payload: dict,
    variables: dict,
) -> Dict[str, List[dict]]:
    """
    Monta os componentes (parâmetros) do template de TODAS as variantes do A/B.
    Usado no envio da variante sorteada e no failover imediato para outra variante,
    para que o template de resgate receba as próprias variáveis.
    """
    ab_cfg = getattr(mapping, "ab_test_config", None)
    if not isinstance(ab_cfg, dict) or not ab_cfg.get("enabled"):
        return {}

    result: Dict[str, List[dict]] = {}
    for variant in ab_cfg.get("variants") or []:
        if not isinstance(variant, dict):
            continue
        key = str(variant.get("key") or "").upper()
        if not key:
            continue
        header_format = get_template_header_format(db, client_id, variant.get("template_name"))
        result[key] = extract_mapped_variables(
            payload,
            variables,
            get_variant_variables_mapping(mapping, variant),
            header_format,
        )
    return result
