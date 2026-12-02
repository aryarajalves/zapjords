from datetime import datetime, timedelta, timezone
import json
import re
from typing import Any, Dict, List, Optional, Union

from core.logger import logger


def extract_mapped_variables(payload: dict, parsed_data: dict, mapping_config: Union[dict, list], header_format: str = None) -> list:
    components = []
    if not mapping_config:
        return components
    
    body_params = []
    header_params = []
    button_params = []

    def extract_value(key, custom_val=None):
        # Se o valor for 'custom', usamos o custom_val (que pode ser um path ou valor fixo)
        lookup_key = custom_val if key == 'custom' else key
        if not lookup_key:
            return ""
            
        if lookup_key in ("bussola_pdf_auto", "bussola_cover_auto"):
            b_msg = (
                parsed_data.get("mensagem")
                or payload.get("mensagem")
                or payload.get("variables", {}).get("mensagem")
                or (payload.get("data", {}).get("variables", {}).get("mensagem") if isinstance(payload.get("data"), dict) else None)
            )
            l_name = parsed_data.get("name") or parsed_data.get("first_name") or "Consulente"
            b_date = parsed_data.get("nascimento_completo") or parsed_data.get("nascimento_data") or ""

            if not parsed_data.get("bussola_pdf_url") and b_msg:
                try:
                    from services.bussola_pdf_service import generate_and_upload_bussola_pdf
                    pdf_url, disp_fn = generate_and_upload_bussola_pdf(lead_name=l_name, birth_date=b_date, message_text=b_msg)
                    parsed_data["bussola_pdf_url"] = pdf_url
                    parsed_data["bussola_pdf_filename"] = disp_fn
                except Exception as err:
                    logger.error(f"Erro JIT ao gerar PDF da Bússola: {err}")

            if (lookup_key == "bussola_cover_auto" or header_format == "IMAGE") and not parsed_data.get("bussola_cover_image_url") and b_msg:
                try:
                    from services.bussola_pdf_service import generate_and_upload_bussola_cover_image
                    cover_url = generate_and_upload_bussola_cover_image(lead_name=l_name, birth_date=b_date, message_text=b_msg)
                    parsed_data["bussola_cover_image_url"] = cover_url
                except Exception as err:
                    logger.error(f"Erro JIT ao gerar Capa da Bússola: {err}")

            if lookup_key == "bussola_cover_auto":
                return parsed_data.get("bussola_cover_image_url", "")
            return parsed_data.get("bussola_pdf_url", "")

        # Tenta no parsed_data primeiro (chaves simples como 'name', 'phone')
        if lookup_key in parsed_data:
            val = parsed_data.get(lookup_key)
            if val is not None: return str(val)
            
        # Se não achou ou é um path, tenta no payload bruto (suporta caminhos aninhados)
        parts = str(lookup_key).split('.')
        curr = payload
        for p in parts:
            if isinstance(curr, dict) and p in curr:
                curr = curr[p]
            else:
                curr = None
                break
        
        if curr is not None:
            return str(curr)
            
        # Se for um mapeamento customizado e não encontramos no payload
        if key == 'custom' and lookup_key:
            lookup_str = str(lookup_key)
            # Se parecer uma URL ou um valor fixo sem pontos, retornamos como está
            if lookup_str.startswith(("http://", "https://")) or "." not in lookup_str:
                return lookup_str
            
        return ""

    # Caso 1: Formato Novo (Lista de Objetos) - Vindo do Frontend atualizado
    if isinstance(mapping_config, list):
        for var in mapping_config:
            key_index = var.get("key")
            val_type = var.get("value")
            custom_val = var.get("custom_value")
            comp_type = var.get("type", "body")
            
            extracted_text = extract_value(val_type, custom_val)
            param = {"type": "text", "text": extracted_text if extracted_text else "-"}
            
            if comp_type == "body":
                body_params.append(param)
            elif comp_type == "header":
                if header_format == "NONE":
                    logger.warning(
                        "⚠️ [WEBHOOK_VARS] Ignorando parâmetro de header incompatível: template não possui cabeçalho."
                    )
                    continue
                # Para header, se for mídia, o formato é diferente (link)
                if header_format in ["IMAGE", "VIDEO", "DOCUMENT"]:
                    media_type = header_format.lower()
                    if media_type == "image" and (val_type in ("bussola_pdf_auto", "bussola_cover_auto") or custom_val in ("bussola_pdf_auto", "bussola_cover_auto")):
                        media_link = parsed_data.get("bussola_cover_image_url") or extracted_text
                    else:
                        media_link = extracted_text or (parsed_data.get("bussola_pdf_url", "") if media_type == "document" else "")
                    media_payload = {"link": media_link}
                    if media_type == "document":
                        pdf_fn = parsed_data.get("bussola_pdf_filename")
                        if not pdf_fn:
                            from services.bussola_pdf_service import format_bussola_display_filename
                            lead_fn = parsed_data.get("name") or parsed_data.get("first_name") or "Consulente"
                            pdf_fn, _ = format_bussola_display_filename(lead_fn)
                        media_payload["filename"] = pdf_fn
                    header_params.append({"type": media_type, media_type: media_payload})
                else:
                    header_params.append(param)
            elif comp_type == "button":
                button_params.append(param)

    # Caso 2: Formato Antigo (Dicionário) - Legado
    elif isinstance(mapping_config, dict):
        body_mapping = {k: v for k, v in mapping_config.items() if k.isdigit()}
        for index_str, key in sorted(body_mapping.items(), key=lambda x: int(x[0])):
            val = extract_value(key)
            body_params.append({"type": "text", "text": val if val else "-"})
            
        header_url_key = mapping_config.get("header_url")
        if header_url_key and header_format in ["IMAGE", "VIDEO", "DOCUMENT"]:
            val = extract_value(header_url_key)
            if val:
                media_type = header_format.lower()
                header_params.append({
                    "type": "header",
                    "parameters": [{"type": media_type, media_type: {"link": val}}]
                })

    # Monta os componentes finais
    if body_params:
        components.append({"type": "body", "parameters": body_params})
    if header_params:
        # Se for mídia, o componente header já vem formatado internamente no Caso 2, 
        # mas no Caso 1 precisamos envelopar
        if isinstance(header_params[0], dict) and "type" in header_params[0] and header_params[0]["type"] in ["image", "video", "document"]:
             components.append({"type": "header", "parameters": header_params})
        else:
             components.append({"type": "header", "parameters": header_params})
    if button_params:
        # Botões na API da Meta costumam ser componentes separados por índice
        for idx, btn_param in enumerate(button_params):
            components.append({
                "type": "button",
                "sub_type": "url",
                "index": idx,
                "parameters": [btn_param]
            })

    return components

def extract_nested_custom_fields(payload: dict, mapping: dict) -> dict:
    custom_fields = {}
    if not mapping:
        return custom_fields
    for field_name, json_paths_str in mapping.items():
        if not json_paths_str:
            continue
        # Suporta múltiplos caminhos separados por vírgula como fallback
        paths = [p.strip() for p in str(json_paths_str).split(',') if p.strip()]
        for path in paths:
            parts = path.split('.')
            curr = payload
            for p in parts:
                if isinstance(curr, dict) and p in curr:
                    curr = curr[p]
                else:
                    curr = None
                    break
            if curr is not None and str(curr).strip() != "":
                custom_fields[field_name] = str(curr).strip()
                break # Usou o primeiro fallback que deu certo, para
    return custom_fields

def apply_custom_mapping_to_parsed_data(payload: dict, parsed_data: dict, custom_fields_mapping: dict) -> dict:
    """
    Aplica o mapeamento de campos customizados sobre os dados extraídos por padrão do payload do webhook.
    Garante suporte a múltiplos fallbacks por campo e substituição robusta das variáveis principais.
    """
    final_vars = parsed_data.copy()
    
    # Adiciona resolução robusta padrão
    final_vars["name"] = replace_variables_in_string("{{name}}", payload, parsed_data)
    final_vars["phone"] = replace_variables_in_string("{{phone}}", payload, parsed_data)
    final_vars["email"] = replace_variables_in_string("{{email}}", payload, parsed_data)

    if custom_fields_mapping:
        custom_vars = extract_nested_custom_fields(payload, custom_fields_mapping)
        final_vars.update(custom_vars)
        
        # Sincroniza campos principais se foram mapeados customizados
        for field in ["name", "phone", "email", "product_name", "price", "payment_method"]:
            if field in custom_vars:
                final_vars[field] = custom_vars[field]
                
    return final_vars

def replace_variables_in_string(text: str, payload: dict, parsed_data: dict) -> str:
    """
    Substitui variáveis por valores reais.
    Suporta dois formatos:
    1. Chave simples (do dropdown): 'name', 'phone', 'email', 'buyer.name', etc.
    2. Sintaxe mustache: {{name}}, {{phone}}, {{campo_customizado}}, etc.
    """
    if not text: return ""

    # Mapeamento das chaves simples do dropdown para os campos do parsed_data
    SIMPLE_KEY_MAP = {
        "name": "name",
        "phone": "phone",
        "email": "email",
        "product_name": "product_name",
        "payment_method": "payment_method",
        "checkout_url": "checkout_url",
        "pix_qrcode": "pix_qrcode",
        "pix_code": "pix_code",
        "first_name": "first_name",
        "primeiro_nome": "first_name"
    }

    # 1. Se o texto for uma chave simples conhecida (sem {{ }}), resolve direto
    text_stripped = text.strip()
    if text_stripped in SIMPLE_KEY_MAP and "{{" not in text_stripped:
        val = parsed_data.get(SIMPLE_KEY_MAP[text_stripped])
        # Fallback se name estiver presente mas first_name não
        if val is None and text_stripped in ["first_name", "primeiro_nome"]:
            contact_name = parsed_data.get("name")
            if contact_name:
                parts = str(contact_name).strip().split()
                val = parts[0] if parts else ""
            else:
                val = ""
        return str(val) if val is not None else ""

    # 2. Se for uma chave de caminho (ex: 'buyer.name' ou 'Customer.full_name') sem {{ }}
    if "{{" not in text_stripped and "." in text_stripped:
        parts = text_stripped.split(".")
        curr = payload
        for p in parts:
            if isinstance(curr, dict) and p in curr:
                curr = curr[p]
            else:
                curr = None
                break
        if curr is not None:
            return str(curr)

    # 3. Processa sintaxe mustache: {{variavel}}
    matches = re.findall(r"\{\{([^}]+)\}\}", text)
    for match in matches:
        key = match.strip()
        
        # Tenta no parsed_data primeiro
        val = None
        if key in SIMPLE_KEY_MAP:
            val = parsed_data.get(SIMPLE_KEY_MAP[key])
            if val is None and key in ["first_name", "primeiro_nome"]:
                contact_name = parsed_data.get("name")
                if contact_name:
                    parts = str(contact_name).strip().split()
                    val = parts[0] if parts else ""
                else:
                    val = ""
        elif key in parsed_data:
            val = parsed_data.get(key)
            
        # Se não achou, tenta no payload bruto (suporta caminhos aninhados)
        if val is None:
            parts = key.split('.')
            curr = payload
            for p in parts:
                if isinstance(curr, dict) and p in curr:
                    curr = curr[p]
                else:
                    curr = None
                    break
            val = curr
            
        if val is not None:
            text = text.replace(f"{{{{{match}}}}}", str(val))
        else:
            # Se não achou de jeito nenhum, limpa a variável para não enviar o texto bruto
            text = text.replace(f"{{{{{match}}}}}", "")

    return text
