import re
from sqlalchemy.orm.attributes import flag_modified

from services.webhooks_parsing import (
    apply_custom_mapping_to_parsed_data,
    compute_dynamic_manychat_tag,
    extract_mapped_variables,
    extract_nested_custom_fields,
    get_brasilia_now,
    is_refund_eligible_for_lead,
    mapping_matches_product,
    normalize_event_type,
    normalize_phone_suf,
    normalize_product_key,
    parse_mapping_products,
    parse_webhook_payload,
    replace_variables_in_string,
)


def register_discovered_product(db, integration, product_name) -> bool:
    """
    Registra um ou mais nomes de produto (inclusive Order Bumps) em integration.discovered_products.
    Retorna True se adicionou algum produto novo.
    """
    if not integration or not product_name:
        return False

    current_products = list(getattr(integration, "discovered_products", None) or [])
    changed = False
    for part in [p.strip() for p in str(product_name).split("|")]:
        p_clean = re.sub(r'\s*\([^)]*?(R\$|\$|€|£|BRL|USD|EUR|US\$|R\$ )[\d\.,\s]+[^)]*?\)', '', part)
        p_clean = re.sub(r'\s*-?\s*(R\$|\$|€|£|BRL|USD|EUR|US\$)\s*[\d\.,]+', '', p_clean).strip()
        if p_clean and p_clean not in current_products:
            current_products.append(p_clean)
            changed = True

    if changed:
        integration.discovered_products = sorted(current_products)
        if hasattr(integration, "_sa_instance_state"):
            flag_modified(integration, "discovered_products")
    return changed


__all__ = [
    'get_brasilia_now',
    'compute_dynamic_manychat_tag',
    'normalize_event_type',
    'parse_webhook_payload',
    'extract_mapped_variables',
    'extract_nested_custom_fields',
    'apply_custom_mapping_to_parsed_data',
    'replace_variables_in_string',
    'normalize_phone_suf',
    'normalize_product_key',
    'is_refund_eligible_for_lead',
    'parse_mapping_products',
    'mapping_matches_product',
    'register_discovered_product',
]
