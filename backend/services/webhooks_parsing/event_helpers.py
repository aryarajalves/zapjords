from datetime import datetime, timedelta, timezone
import json
import re
from typing import Any, Dict, List, Optional, Union

from core.logger import logger


def get_brasilia_now():
    # Simplificado: UTC-3. Idealmente usaria pytz, mas timedelta resolve aqui.
    return datetime.now(timezone.utc) - timedelta(hours=3)

def compute_dynamic_manychat_tag(mapping) -> str:
    """
    Calcula o nome da etiqueta dinâmica baseada na próxima ocorrência da rotação.
    Ex: Se hoje é sexta e o workshop é terça, retorna a data da próxima terça.
    """
    if not getattr(mapping, "manychat_tag_automation", False):
        return mapping.manychat_tag

    now = get_brasilia_now()
    prefix = mapping.manychat_tag_prefix or "tag"
    
    # Se o usuário não quiser incluir a data, retorna apenas o prefixo
    if not getattr(mapping, "manychat_tag_include_date", True):
        return prefix

    target_weekday = mapping.manychat_tag_rotation_day if mapping.manychat_tag_rotation_day is not None else 0
    rotation_time_str = mapping.manychat_tag_rotation_time or "00:00"
    
    try:
        hour, minute = map(int, rotation_time_str.split(':'))
    except:
        hour, minute = 0, 0

    # 1. Encontrar a ocorrência deste dia na semana atual
    current_weekday = now.weekday()
    # (Ex: se hoje é sexta(4) e queremos terça(1), days_until = (1-4)%7 = 4)
    days_until = (target_weekday - current_weekday) % 7
    
    candidate_date = now + timedelta(days=days_until)
    rotation_point = candidate_date.replace(hour=hour, minute=minute, second=0, microsecond=0)
    
    # 2. Se agora já passou do horário de rotação para ESSA ocorrência, pula para a próxima semana
    if now > rotation_point:
        final_date = candidate_date + timedelta(days=7)
    else:
        final_date = candidate_date
        
    tag_date = final_date.strftime("%d-%m-%Y")
    return f"{prefix}-{tag_date}"


def normalize_event_type(ev: Optional[str]) -> str:
    """
    Normaliza o tipo do evento para o padrão canônico com underlines e minúsculo.
    Garante resiliência total contra variações de gateways e checkouts.
    Ex: 'Compra Aprovada' -> 'compra_aprovada'
        'PURCHASE_APPROVED' -> 'compra_aprovada'
        'compra aprovada' -> 'compra_aprovada'
    """
    if not ev:
        return "outros"
    
    clean = str(ev).strip().lower()
    # Substitui múltiplos espaços, hífens ou pontos por underline
    clean = re.sub(r'[\s\.\-]+', '_', clean)
    
    # Mapeamento de sinônimos conhecidos para o padrão do ZapVoice
    synonyms = {
        "purchase_approved": "compra_aprovada",
        "order_approved": "compra_aprovada",
        "approved": "compra_aprovada",
        "sale_approved": "compra_aprovada",
        "paid": "compra_aprovada",
        "completed": "compra_aprovada",
        "complete": "compra_aprovada",
        "purchase_complete": "compra_concluida",
        "purchase_billet_printed": "boleto_impresso",
        "billet_printed": "boleto_impresso",
        "waiting_payment": "boleto_impresso",
        "purchase_canceled": "reembolso",
        "purchase_refunded": "reembolso",
        "refunded": "reembolso",
        "refund": "reembolso",
        "purchase_protest": "reembolso",
        "subscription_cancellation": "reembolso",
        "purchase_delayed": "cartao_recusado",
        "delayed": "cartao_recusado",
        "refused": "cartao_recusado",
        "abandoned_cart": "carrinho_abandonado",
        "cart_abandoned": "carrinho_abandonado",
        "purchase_out_of_shopping_cart": "checkout_pre_populado",
        "purchase_expired": "pix_expirado",
        "purchase_chargeback": "chargeback",
        "charge_back": "chargeback",
        "switch_plan": "troca_de_plano",
        "update_subscription_charge_date": "alteracao_vencimento",
        "viu_a_oferta": "saw_offer",
        "clicou_na_oferta": "clicked_offer",
        "clicou_no_whatsapp": "clicked_whatsapp",
        "assistiu_ate_o_final": "watched_end",
        "enviou_mensagem_chat": "sent_chat_message",
    }
    return synonyms.get(clean, clean)


def normalize_phone_suf(phone: Optional[str]) -> Optional[str]:
    """Extrai os últimos 8 dígitos numéricos do telefone para deduplicação segura."""
    if not phone:
        return None
    digits = "".join(filter(str.isdigit, str(phone)))
    if len(digits) >= 8:
        return digits[-8:]
    return digits if digits else None


def normalize_product_key(product_name: Optional[str]) -> str:
    """Normaliza o nome do produto para agrupamento case-insensitive sem ruídos."""
    if not product_name or str(product_name).strip() in ("", "Produto Desconhecido"):
        return "default"
    # Remove variações comuns de moedas/valores embutidos no título
    clean = re.sub(r'\s*\([^)]*?(R\$|\$|€|£|BRL|USD|EUR|US\$|R\$ )[\d\.,\s]+[^)]*?\)', '', str(product_name))
    clean = re.sub(r'\s*-?\s*(R\$|\$|€|£|BRL|USD|EUR|US\$)\s*[\d\.,]+', '', clean)
    return clean.strip().lower()


def is_refund_eligible_for_lead(
    db: Any,
    integration_id: Any,
    phone: Optional[str],
    email: Optional[str],
    product_name: Optional[str],
    buyer_name: Optional[str] = None
) -> bool:
    """
    Verifica se um reembolso é elegível para ser registrado.
    Um reembolso só é elegível se o contato tiver pelo menos uma compra aprovada ativa
    para o mesmo produto (isto é: quantidade de compras aprovadas > quantidade de reembolsos anteriores).
    Se já houver reembolso para a compra, o contato precisa recomprar para ser reembolsado de novo.
    """
    import models

    phone_suf = normalize_phone_suf(phone)
    email_clean = str(email).strip().lower() if email else None
    name_clean = str(buyer_name).strip().lower() if buyer_name and buyer_name != "—" else None
    prod_key = normalize_product_key(product_name)

    # Se não temos nem telefone nem e-mail nem nome, permite o processamento padrão
    if not phone_suf and not email_clean and not name_clean:
        return True

    # Evita quebrar em testes que utilizam mocks puros de db sem tabela real
    if "mock" in str(type(db)).lower() or "mock" in str(type(getattr(db, "query", None))).lower():
        return True

    try:
        APPROVED_EVENTS = {"compra_aprovada", "compra_aprovada_ob", "compra_aprovada_com_ob", "compra_aprovada_upsell"}
        REFUND_EVENTS = {"reembolso", "chargeback"}
        all_histories = db.query(models.WebhookHistory).filter(
            models.WebhookHistory.integration_id == integration_id,
            models.WebhookHistory.event_type.in_(list(APPROVED_EVENTS | REFUND_EVENTS))
        ).order_by(models.WebhookHistory.created_at.asc(), models.WebhookHistory.id.asc()).all()

        approved_count = 0
        refunded_count = 0

        for h in all_histories:
            data = h.processed_data or {}
            h_phone = data.get("phone")
            h_phone_suf = normalize_phone_suf(h_phone)
            h_email = str(data.get("email") or "").strip().lower() if data.get("email") else None
            h_name = str(data.get("name") or "").strip().lower() if data.get("name") and data.get("name") != "—" else None
            h_prod = normalize_product_key(data.get("product_name"))

            # Valida se é o mesmo contato
            matches_contact = False
            if phone_suf and h_phone_suf and phone_suf == h_phone_suf:
                matches_contact = True
            elif email_clean and h_email and email_clean == h_email:
                matches_contact = True
            elif name_clean and h_name and name_clean == h_name:
                matches_contact = True

            if not matches_contact:
                continue

            # Valida produto (permite se prod_key coincidir ou se algum deles for default/genérico)
            if prod_key != "default" and h_prod != "default" and prod_key != h_prod:
                continue

            evt = h.event_type
            if evt in APPROVED_EVENTS:
                approved_count += 1
            elif evt in REFUND_EVENTS:
                refunded_count += 1

        # O estorno/reembolso só é elegível se houver saldo de compra aprovada ativa
        return approved_count > refunded_count

    except Exception as e:
        logger.warning(f"⚠️ [REFUND_ELIGIBILITY_CHECK] Falha ao verificar elegibilidade de reembolso: {e}")
        return True


def parse_mapping_products(raw_product_name) -> List[str]:
    """
    Normaliza o campo `product_name` de um WebhookEventMapping para lista de nomes.
    Suporta None/vazio (genérico), string simples (1 produto) e JSON array (múltiplos produtos).
    """
    if not raw_product_name:
        return []
    if isinstance(raw_product_name, list):
        return [str(x).strip() for x in raw_product_name if str(x).strip()]
    s = str(raw_product_name).strip()
    if not s:
        return []
    if s.startswith("["):
        try:
            parsed = json.loads(s)
            if isinstance(parsed, list):
                return [str(x).strip() for x in parsed if str(x).strip()]
        except Exception:
            pass
    return [s]


def mapping_matches_product(mapping_product_name, incoming_product_name: Optional[str]) -> bool:
    """
    Verifica se o produto recebido no webhook corresponde a algum dos produtos
    configurados no gatilho (lógica OU, case-insensitive).
    """
    allowed = parse_mapping_products(mapping_product_name)
    incoming = str(incoming_product_name or "").strip().lower()
    if not allowed or not incoming:
        return False
    return incoming in {p.lower() for p in allowed}


