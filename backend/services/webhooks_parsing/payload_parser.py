from datetime import datetime, timedelta, timezone
import json
import re
from typing import Any, Dict, List, Optional, Union
from urllib.parse import parse_qs, urlparse

from core.logger import logger
from services.webhooks_parsing.event_helpers import normalize_event_type


def parse_webhook_payload(platform: str, payload: dict) -> dict:
    """
    Função dedicada para extrair os dados padronizados de diferentes plataformas.
    """
    platform_lower = str(platform or "outros").lower().strip()
    result = {
        "name": None,
        "first_name": None,
        "phone": None,
        "email": None,
        "event_type": None, # 'pix_gerado', 'compra_aprovada', 'carrinho_abandonado', 'cartao_recusado', 'pix_expirado', 'outros'
        "country": None,
        "product_name": None,
        "order_bump": False,
        "order_bump_products": [],
        "payment_method": None,
        "raw_status": None,
        "price": None,
        "checkout_url": None,
        "pix_qrcode": None,
        "utm_source": None,
        "utm_medium": None,
        "utm_campaign": None,
        "platform": platform_lower,
        "event_time": None,
        "currency": "BRL",
        "items": [],
        "is_stress_test": bool(payload.get("_zapvoice_stress_test"))
    }
    
    def get_val(keys, default=None):
        curr = payload
        for key in keys:
            if isinstance(curr, dict) and key in curr:
                curr = curr[key]
            else:
                return default
        
        # Smart unwrapping for WordPress/Elementor/Typeform style objects
        if isinstance(curr, dict) and "value" in curr:
            return curr["value"]
            
        return curr
    
    def clean_str(val):
        if not val: return None
        return str(val).strip().replace('\u00a0', ' ')

    if platform_lower == 'hotmart':
        from services.utils.webhook_platform_parsers import parse_hotmart
        parse_hotmart(payload, result)
    elif platform_lower == 'kiwify':
        from services.utils.webhook_platform_parsers import parse_kiwify
        parse_kiwify(payload, result)
    elif platform_lower == 'eduzz':
        from services.utils.webhook_platform_parsers import parse_eduzz
        parse_eduzz(payload, result)
    elif platform_lower == 'kirvano':
        from services.utils.webhook_platform_parsers import parse_kirvano
        parse_kirvano(payload, result)
    elif platform_lower == 'pagtrust':
        from services.utils.webhook_platform_parsers import parse_pagtrust
        parse_pagtrust(payload, result)
    elif platform_lower == 'ticto':
        from services.utils.webhook_platform_parsers import parse_ticto
        parse_ticto(payload, result)
    elif platform_lower == 'pepper':
        from services.utils.webhook_platform_parsers import parse_pepper
        parse_pepper(payload, result)
    elif platform_lower == 'braip':
        from services.utils.webhook_platform_parsers import parse_braip
        parse_braip(payload, result)
    elif platform_lower == 'monetizze':
        from services.utils.webhook_platform_parsers import parse_monetizze
        parse_monetizze(payload, result)
    elif platform_lower == 'cakto':
        from services.utils.webhook_platform_parsers import parse_cakto
        parse_cakto(payload, result)
    elif platform_lower == 'guru':
        from services.utils.webhook_platform_parsers import parse_guru
        parse_guru(payload, result)
    elif platform_lower == 'lastlink':
        from services.utils.webhook_platform_parsers import parse_lastlink
        parse_lastlink(payload, result)
    elif platform_lower == 'hubla':
        from services.utils.webhook_platform_parsers import parse_hubla
        parse_hubla(payload, result)
    elif platform_lower == 'greenn':
        from services.utils.webhook_platform_parsers import parse_greenn
        parse_greenn(payload, result)
    elif platform_lower == 'herospark':
        from services.utils.webhook_platform_parsers import parse_herospark
        parse_herospark(payload, result)
    elif platform_lower == 'appmax':
        from services.utils.webhook_platform_parsers import parse_appmax
        parse_appmax(payload, result)
    elif platform_lower == 'zapgroup':
        from services.utils.webhook_platform_parsers import parse_zapgroup
        parse_zapgroup(payload, result)
    elif platform_lower in ['bussola_quiz', 'quiz_bussola', 'landing_page_bussola_quiz']:
        from services.utils.webhook_platform_parsers import parse_bussola_quiz
        parse_bussola_quiz(payload, result)
    elif platform_lower == 'yayforms':
        from services.utils.webhook_platform_parsers import parse_yayforms
        parse_yayforms(payload, result)
    elif platform_lower in ['checkout_jords', 'checkoutjords', 'jords']:
        from services.utils.webhook_platform_parsers import parse_checkout_jords
        parse_checkout_jords(payload, result)
    elif platform_lower in ['formulario_personalizado', 'formulario', 'custom_form', 'formulariopersonalizado']:
        from services.utils.webhook_platform_parsers import parse_formulario_personalizado
        parse_formulario_personalizado(payload, result)
    elif platform_lower in ['liveflow', 'live_flow', 'webinario_liveflow']:
        from services.utils.webhook_platform_parsers import parse_liveflow
        parse_liveflow(payload, result)
    elif platform_lower in ['elementor', 'generic', 'outra', 'outros']:
        if isinstance(payload.get("order"), dict) and (payload.get("order", {}).get("order_code") or payload.get("order", {}).get("crypto_currency") or payload.get("order", {}).get("gateway_name")):
            from services.utils.webhook_platform_parsers import parse_checkout_jords
            parse_checkout_jords(payload, result)
        elif isinstance(payload.get("lead"), dict) and isinstance(payload.get("webinar"), dict):
            from services.utils.webhook_platform_parsers import parse_liveflow
            parse_liveflow(payload, result)
        elif isinstance(payload.get("answers"), (list, dict)):
            from services.utils.webhook_platform_parsers import parse_formulario_personalizado
            parse_formulario_personalizado(payload, result)
        else:
            # Tenta capturar campos comuns em payloads desconhecidos
            result['name'] = (
                get_val(["name"]) or get_val(["first_name"]) or get_val(["full_name"]) or 
                get_val(["nome"]) or get_val(["buyer_name"]) or get_val(["customer_name"]) or
                get_val(["contact_name"]) or
                get_val(["data", "name"]) or get_val(["data", "customer", "name"])
            )
            result['email'] = (
                get_val(["email"]) or get_val(["email_address"]) or 
                get_val(["contact_email"]) or
                get_val(["data", "email"]) or get_val(["customer", "email"])
            )
            result['phone'] = (
                get_val(["phone"]) or get_val(["telephone"]) or get_val(["cellphone"]) or 
                get_val(["whatsapp"]) or get_val(["phone_number"]) or get_val(["mobile"]) or
                get_val(["celular"]) or get_val(["telefone"]) or
                get_val(["contact_phone"]) or get_val(["contact_phone_number"]) or
                get_val(["data", "phone"]) or get_val(["customer", "phone"]) or
                get_val(["fields", "whatsapp"]) or get_val(["form", "phone"])
            )
            result['product_name'] = (
                get_val(["product"]) or get_val(["product_name"]) or get_val(["item_name"]) or
                get_val(["data", "product", "name"]) or get_val(["form_name"])
            )
            result['event_type'] = (
                get_val(["event"]) or get_val(["event_type"]) or get_val(["status"]) or 
                ("form_submission" if platform_lower == "elementor" else "outros")
            )

    # Standardize Phone (Generic Fallback)
    if not result.get('phone'):
        # Tenta buscar nas chaves do payload de forma case-insensitive se for Elementor ou similar
        for k, v in payload.items():
            k_lower = k.lower()
            if "fields[" in k_lower and "][value]" in k_lower:
                if any(x in k_lower for x in ["phone", "tel", "cell", "whats", "cel"]):
                    result['phone'] = v
                    break

    if not result.get('phone'):
        result['phone'] = (
            payload.get("phone") or payload.get("phone_number") or payload.get("celular") or 
            payload.get("telefone") or payload.get("mobile") or payload.get("whatsapp") or
            payload.get("Telefone") or payload.get("Celular") or payload.get("Whatsapp") or
            payload.get("contact_phone") or payload.get("contact_phone_number") or
            payload.get("contact_whatsapp") or
            payload.get("WhatsApp") or
            payload.get("fields[phone][value]") or payload.get("fields[whatsapp][value]") or
            payload.get("fields[telefone][value]") or payload.get("fields[celular][value]") or
            get_val(["fields", "phone"]) or get_val(["fields", "phone", "value"]) or
            get_val(["respondent", "answers", "INFORME AQUI QUAL O MELHOR NÚMERO PARA FALAR COM VOCÊ NO WHATS"]) or
            get_val(["respondent", "answers", "WHATSAPP"]) or get_val(["respondent", "answers", "TELEFONE"]) or
            get_val(["customer", "phone"]) or get_val(["customer", "phone_number"]) or
            get_val(["buyer", "phone"]) or get_val(["data", "buyer", "phone"]) or
            get_val(["fields", "celular"]) or get_val(["fields", "whatsapp"]) or 
            get_val(["cliente", "phone"])
        )
    
    # Standardize Name (Generic Fallback)
    if not result.get('name'):
        result['name'] = (
            payload.get("name") or payload.get("fullname") or payload.get("first_name") or
            payload.get("nome") or payload.get("nome_completo") or payload.get("full_name") or
            payload.get("primeiro_nome") or payload.get("Nome") or payload.get("Nome Completo") or
            payload.get("fields[name][value]") or payload.get("fields[nome][value]") or
            get_val(["fields", "name"]) or get_val(["fields", "name", "value"]) or
            get_val(["respondent", "answers", "SEU NOME COMPLETO"]) or
            get_val(["respondent", "answers", "NOME COMPLETO"]) or
            get_val(["respondent", "answers", "NOME"]) or
            get_val(["customer", "name"]) or get_val(["buyer", "name"]) or
            get_val(["fields", "nome"]) or get_val(["data", "buyer", "name"])
        )

    # Standardize Email (Generic Fallback)
    if not result.get('email'):
        result['email'] = (
            payload.get("email") or payload.get("mail") or payload.get("contactEmail") or
            payload.get("fields[email][value]") or
            get_val(["respondent", "answers", "SEU MELHOR E-MAIL"]) or
            get_val(["respondent", "answers", "E-MAIL"]) or
            get_val(["respondent", "answers", "Email"]) or
            get_val(["customer", "email"]) or get_val(["buyer", "email"]) or
            get_val(["fields", "email"])
        )

    # Standardize Product Name (Generic Fallback)
    if not result.get('product_name'):
        products = payload.get("products")
        if isinstance(products, list) and len(products) > 0:
            main_product = next((p for p in products if not p.get("is_order_bump")), products[0])
            result['product_name'] = main_product.get("name")
            ob_products = [p for p in products if p.get("is_order_bump")]
            if ob_products:
                result['order_bump_products'] = [
                    {'name': p.get('name'), 'price': p.get('price')} for p in ob_products
                ]
        
        if not result.get('product_name'):
            result['product_name'] = (
                payload.get("product_name") or payload.get("produto") or
                get_val(["product", "name"]) or get_val(["Product", "product_name"]) or
                get_val(["form", "form_name"])
            )

    # Final String Sanitization for product_name, name, and event_type
    if result.get('product_name'):
        if isinstance(result['product_name'], dict):
            result['product_name'] = result['product_name'].get('nome') or result['product_name'].get('name') or result['product_name'].get('title') or result['product_name'].get('id') or str(result['product_name'])
        elif isinstance(result['product_name'], list):
            result['product_name'] = ", ".join(map(str, result['product_name']))
        else:
            result['product_name'] = str(result['product_name']).strip()

    if result.get('name') and isinstance(result['name'], dict):
        result['name'] = result['name'].get('nome') or result['name'].get('name') or str(result['name'])

    if result.get('event_type') and not isinstance(result['event_type'], str):
        result['event_type'] = str(result['event_type'])

    # Kirvano / Eduzz: mesmo payload com OB embutido → event_type diferente
    if result.get('order_bump_products') and result.get('event_type') == 'compra_aprovada':
        result['event_type'] = 'compra_aprovada_com_ob'

    # Price Normalization
    if not result.get('price'):
        val = (
            payload.get("total_price") or payload.get("amount") or 
            payload.get("net_value") or payload.get("total_amount") or 
            payload.get("price") or payload.get("valor") or
            get_val(["fiscal", "total_value"]) or
            get_val(["data", "amount"]) or get_val(["payment", "amount"]) or
            get_val(["Commissions", "charge_amount"])
        )
        if val: result['price'] = val

    price_to_normalize = result.get('price')
    if price_to_normalize:
        try:
            is_cents = False
            f_val = 0.0
            val = price_to_normalize
            if isinstance(val, (int, float)):
                f_val = float(val)
                is_cents = isinstance(val, int) or (f_val == int(f_val))
            elif isinstance(val, str):
                val_clean = val.replace('\u00a0', ' ').replace("R$", "").replace("$", "").replace(" ", "").strip()
                if "," in val_clean and "." in val_clean:
                    val_clean = val_clean.replace(".", "").replace(",", ".")
                elif "," in val_clean:
                    val_clean = val_clean.replace(",", ".")
                is_cents = "." not in val_clean
                f_val = float(val_clean)
            
            if is_cents and platform_lower == 'kiwify':
                f_val = f_val / 100
            
            currency = str(result.get('currency') or payload.get("currency") or get_val(["Commissions", "currency"]) or "BRL").upper()
            result['currency'] = currency
            rates = {"USD": 5.45, "EUR": 5.85, "GBP": 6.80, "MXN": 0.30}
            if currency != "BRL" and currency in rates:
                f_val = f_val * rates[currency]
            result['price'] = f"{f_val:.2f}"
        except:
            result['price'] = str(price_to_normalize)

    # Detecção prioritária para checkout pré-populado
    if result.get('event_type') != "leitura_concluida" and (
        payload.get("checkout_pre_populado") or
        payload.get("is_checkout_pre_populado") or
        str(payload.get("tipo", "")).lower() == "checkout_pre_populado" or
        str(payload.get("origem", "")).lower() == "checkout_pre_populado" or
        str(payload.get("event", "")).upper() in ["PURCHASE_OUT_OF_SHOPPING_CART", "CHECKOUT_PRE_POPULADO"] or
        str(payload.get("event_type", "")).lower() == "checkout_pre_populado" or
        str(payload.get("status", "")).lower() == "checkout_pre_populado"
    ):
        result['event_type'] = "checkout_pre_populado"
        result['raw_status'] = "Checkout Pré-populado"

    # Final event_type fallback
    if not result.get('event_type'):
        event_raw = payload.get("event") or payload.get("status") or payload.get("event_type") or ("form_submission" if platform_lower == "elementor" else "outros")
        result['event_type'] = str(event_raw).lower().replace(".", "_")

    # Map status to a friendly name
    raw_val = str(result.get('raw_status') or result.get('status') or payload.get("status") or payload.get("event") or result.get("event_type") or "outros").upper()
    friendly_map = {
        "APPROVED": "Compra Aprovada", "SALE_APPROVED": "Compra Aprovada", "PAID": "Compra Aprovada",
        "COMPLETED": "Compra Aprovada", "COMPLETE": "Compra Aprovada",
        "COMPRA_APROVADA": "Compra Aprovada", "COMPRA APROVADA": "Compra Aprovada",
        "PIX_GERADO": "Pix Gerado", "PIX GERADO": "Pix Gerado",
        "BOLETO_IMPRESSO": "Boleto Impresso", "BOLETO IMPRESSO": "Boleto Impresso",
        "REEMBOLSO": "Reembolso", "CARTAO_RECUSADO": "Cartão Recusado",
        "CARRINHO_ABANDONADO": "Carrinho Abandonado", "CARRINHO ABANDONADO": "Carrinho Abandonado",
        "CHECKOUT_PRE_POPULADO": "Checkout Pré-populado",
        "CHECKOUT PRÉ-POPULADO": "Checkout Pré-populado",
        "CHECKOUT PRE-POPULADO": "Checkout Pré-populado",
        "CHECKOUT PRE_POPULADO": "Checkout Pré-populado",
        "CHECKOUT_PRE-POPULADO": "Checkout Pré-populado",
        "PIX_EXPIRADO": "Pix Expirado", "EVENTO_ALUNO": "Evento do Aluno", "OUTROS": "Outros",
        "FORMULARIO": "Formulário", "FORM_SUBMISSION": "Formulário",
        "LEITURA_CONCLUIDA": "Leitura Concluída", "LEITURA_CONCLUÍDA": "Leitura Concluída",
        "LEITURA CONCLUIDA": "Leitura Concluída", "LEITURA CONCLUÍDA": "Leitura Concluída",
        "PENDING": "Pix Gerado", "WAITING_PAYMENT": "Pix Gerado", "REFUNDED": "Reembolso",
        "PURCHASE_REFUNDED": "Reembolso", "PURCHASE_CANCELED": "Compra Cancelada",
        "REFUSED": "Cartão Recusado", "ABANDONED_CART": "Carrinho Abandonado", "ABANDONED": "Carrinho Abandonado",
        "WAITING": "Aguardando", "CANCELED": "Cancelado", "EXPIRED": "Expirado",
        "COMMISSION_PROCESSED": "Comissão Processada",
        "OPEN": "Aguardando o Pagamento",
        "WAITING_REFUND": "Aguardando Reembolso",
        "BOLETO_IMPRESSO": "Boleto Impresso",
        "CHARGEBACK": "Reembolso",
        "DELAYED": "Cartão Recusado",
        "DISPUTE": "Em Disputa",
        "CLUB_FIRST_ACCESS": "Primeiro Acesso ao Club",
        "CLUB_MODULE_COMPLETED": "Módulo Concluído",
        "PURCHASE_OUT_OF_SHOPPING_CART": "Checkout Pré-populado",
        "SUBSCRIPTION_CANCELLATION": "Assinatura Cancelada",
        "SUBSCRIPTION_CANCELED": "Assinatura Cancelada",
        "ASSINATURA_CANCELADA": "Assinatura Cancelada",
        "SUBSCRIPTION_EXPIRED": "Assinatura Atrasada",
        "ASSINATURA_ATRASADA": "Assinatura Atrasada",
        "SUBSCRIPTION_RENEWED":  "Assinatura Renovada",
        "ASSINATURA_RENOVADA":   "Assinatura Renovada",
        "BANK_SLIP_GENERATED": "Boleto Gerado",
        "BANK_SLIP_EXPIRED": "Boleto Expirado",
        "BOLETO_EXPIRADO": "Boleto Expirado",
        "PIX_GENERATED": "PIX Gerado",
        "PIX_EXPIRED": "PIX Expirado",
        "SALE_REFUSED": "Cartão Recusado",
        "SALE_CHARGEBACK": "Chargeback",
        "SALE_REFUNDED": "Reembolso",
        "SWITCH_PLAN": "Troca de Plano",
        "UPDATE_SUBSCRIPTION_CHARGE_DATE": "Alteração de Vencimento",
        "LEAD_REGISTERED": "Novo inscrito",
        "NOVO INSCRITO": "Novo inscrito",
        "SAW_OFFER": "Viu a oferta",
        "VIU A OFERTA": "Viu a oferta",
        "VIU_A_OFERTA": "Viu a oferta",
        "CLICKED_OFFER": "Clicou na oferta",
        "CLICOU NA OFERTA": "Clicou na oferta",
        "CLICOU_NA_OFERTA": "Clicou na oferta",
        "CLICKED_WHATSAPP": "Clicou no WhatsApp",
        "CLICOU NO WHATSAPP": "Clicou no WhatsApp",
        "CLICOU_NO_WHATSAPP": "Clicou no WhatsApp",
        "WATCHED_END": "Chegou ao final do vídeo",
        "CHEGOU AO FINAL DO VÍDEO": "Chegou ao final do vídeo",
        "ASSISTIU_ATE_O_FINAL": "Chegou ao final do vídeo",
        "SENT_CHAT_MESSAGE": "Enviou mensagem no chat",
        "ENVIOU MENSAGEM NO CHAT": "Enviou mensagem no chat",
        "ENVIOU_MENSAGEM_CHAT": "Enviou mensagem no chat",
    }
    result['raw_status'] = friendly_map.get(raw_val, raw_val.capitalize())

    # Phone Normalization (The 9-digit fix)
    if result.get("phone"):
        cleaned = ''.join(filter(str.isdigit, str(result["phone"])))
        if not cleaned.startswith("55") and len(cleaned) <= 11:
            cleaned = "55" + cleaned
        if cleaned.startswith("55") and len(cleaned) == 12:
            ddd = cleaned[2:4]
            number = cleaned[4:]
            cleaned = f"55{ddd}9{number}"
        result["phone"] = cleaned

    # Country Detection (fallback after platform parser)
    if not result.get("country"):
        # 1. Try currency-based detection
        currency = str(result.get("currency") or "").upper()
        currency_country_map = {
            "BRL": "BR", "USD": "US", "EUR": "PT", "ARS": "AR",
            "CLP": "CL", "COP": "CO", "MXN": "MX", "PEN": "PE",
            "UYU": "UY", "PYG": "PY", "BOB": "BO", "VEF": "VE",
            "GBP": "GB", "CAD": "CA", "AUD": "AU",
        }
        if currency and currency in currency_country_map:
            result["country"] = currency_country_map[currency]

        # 2. If currency was BRL or still missing, try phone prefix
        if not result.get("country") or result.get("country") == "BR":
            phone_digits = ''.join(filter(str.isdigit, str(result.get("phone") or "")))
            if phone_digits:
                # Common country codes to ISO mapping (longest prefix first)
                phone_prefix_map = [
                    ("351", "PT"),  # Portugal
                    ("376", "AD"),  # Andorra
                    ("598", "UY"),  # Uruguay
                    ("595", "PY"),  # Paraguay
                    ("591", "BO"),  # Bolivia
                    ("593", "EC"),  # Ecuador
                    ("502", "GT"),  # Guatemala
                    ("503", "SV"),  # El Salvador
                    ("504", "HN"),  # Honduras
                    ("505", "NI"),  # Nicaragua
                    ("506", "CR"),  # Costa Rica
                    ("507", "PA"),  # Panama
                    ("569", "CL"),  # Chile (alt)
                    ("549", "AR"),  # Argentina (alt)
                    ("521", "MX"),  # Mexico (mobile)
                    ("44", "GB"),   # UK
                    ("61", "AU"),   # Australia
                    ("55", "BR"),   # Brazil
                    ("54", "AR"),   # Argentina
                    ("56", "CL"),   # Chile
                    ("57", "CO"),   # Colombia
                    ("58", "VE"),   # Venezuela
                    ("51", "PE"),   # Peru
                    ("52", "MX"),   # Mexico
                    ("1", "US"),    # USA/Canada
                ]
                for prefix, iso in phone_prefix_map:
                    if phone_digits.startswith(prefix):
                        result["country"] = iso
                        break

    # Name Validation
    if result.get("name") and platform_lower != "zapgroup":
        name_val = str(result["name"]).strip()
        if name_val.isdigit() or len(name_val) <= 1:
             result["name"] = None

    # Tradução Global de Forma de Pagamento
    if result.get("payment_method"):
        pm_clean = str(result["payment_method"]).strip().lower().replace("_", "").replace("-", "").replace(" ", "")
        pm_map = {
            "creditcard": "Cartão de Crédito",
            "credit_card": "Cartão de Crédito",
            "cardpix": "Cartão de Crédito",
            "card_pix": "Cartão de Crédito",
            "pix": "Pix",
            "billet": "Boleto",
            "boleto": "Boleto",
            "banktransfer": "Transferência",
            "directdebit": "Débito",
            "paypal": "PayPal",
            "transferencia": "Transferência",
            "debito": "Débito",
            "cartao": "Cartão de Crédito",
            "cartaodecredito": "Cartão de Crédito",
            "crypto": "Criptomoeda",
            "cripto": "Criptomoeda",
            "cryptocurrency": "Criptomoeda"
        }
        result["payment_method"] = pm_map.get(pm_clean, result["payment_method"])

    # First Name Extraction
    if result.get("name"):
        parts = str(result["name"]).strip().split()
        result["first_name"] = parts[0] if parts else ""
    else:
        result["first_name"] = ""

    # Normalização canônica universal do event_type
    result["event_type"] = normalize_event_type(result.get("event_type"))

    return result
