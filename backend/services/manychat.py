# Grupo 1: Bibliotecas padrão do Python
import asyncio
import re
from urllib.parse import quote

# Grupo 2: Bibliotecas externas
import httpx

# Grupo 3: Arquivos e módulos locais do projeto
from config_loader import get_settings
from core.logger import logger

async def sync_to_manychat_and_update_history(client_id: int, name: str, phone: str, tag: str, email: str, history_id: int, custom_field_name: str = None):
    """
    Wrapper para o background task que sincroniza com ManyChat e atualiza o histórico.
    """
    from database import SessionLocal
    import models
    
    # 1. Marcar como pendente no banco IMEDIATAMENTE
    db = SessionLocal()
    try:
        history = db.query(models.WebhookHistory).filter(models.WebhookHistory.id == history_id).first()
        if history:
            updated_data = dict(history.processed_data or {})
            
            pending_acc_name = None
            pending_key_preview = None
            try:
                tokens = get_manychat_tokens(client_id)
                if tokens:
                    curr_ptr = _MANYCHAT_ROTATION_POINTERS.get(client_id, 0)
                    sel_token = tokens[curr_ptr % len(tokens)]
                    pending_acc_name = sel_token.get("name")
                    sel_key = str(sel_token.get("key", "")).strip()
                    if sel_key:
                        pending_key_preview = f"...{sel_key[-4:]}" if len(sel_key) >= 4 else sel_key
            except Exception:
                pass

            updated_data["manychat_sync"] = {
                "status": "pending",
                "contact": {"status": "processing"},
                "tag": {"status": "pending", "name": tag},
                "account_name": pending_acc_name,
                "key_preview": pending_key_preview
            }
            history.processed_data = updated_data
            db.commit()
            logger.info(f"MANYCHAT | Webhook #{history_id} marcado como processando.")

            # Emitir evento para o WebSocket mostrar "PENDENTE" imediatamente
            try:
                from rabbitmq_client import rabbitmq
                asyncio.create_task(rabbitmq.publish_event("webhook_history_update", {
                    "history_id": int(history_id) if history_id else None,
                    "integration_id": str(history.integration_id) if history.integration_id else None,
                    "client_id": int(client_id) if client_id else None,
                    "processed_data": updated_data
                }))
            except Exception as ws_err:
                logger.warning(f"MANYCHAT | Erro ao emitir evento WS (pending): {ws_err}")
    except Exception as e:
        logger.error(f"MANYCHAT | Erro ao marcar status inicial no webhook #{history_id}: {e}")
        db.rollback()
    finally:
        db.close()

    # 2. Executar Sincronização Real
    try:
        result = await sync_to_manychat(client_id, name, phone, tag, email, custom_field_name=custom_field_name)
        
        # 3. Atualizar com o resultado final
        db = SessionLocal()
        try:
            history = db.query(models.WebhookHistory).filter(models.WebhookHistory.id == history_id).first()
            if history:
                updated_data = dict(history.processed_data or {})
                updated_data["manychat_sync"] = result
                history.processed_data = updated_data
                db.commit()
                logger.info(f"MANYCHAT | Webhook #{history_id} sincronizado com sucesso. Status final: {result.get('status')}")
                
                # Emitir evento para o WebSocket atualizar o frontend em tempo real
                try:
                    from rabbitmq_client import rabbitmq
                    # Usamos um agendamento curto para garantir que o commit do banco terminou antes do frontend ler
                    asyncio.create_task(rabbitmq.publish_event("webhook_history_update", {
                        "history_id": int(history_id) if history_id else None,
                        "integration_id": str(history.integration_id) if history.integration_id else None,
                        "client_id": int(client_id) if client_id else None,
                        "processed_data": updated_data
                    }))
                except Exception as ws_err:
                    logger.warning(f"MANYCHAT | Erro ao emitir evento WS: {ws_err}")
        except Exception as update_err:
            logger.error(f"MANYCHAT | Erro ao salvar status final no webhook #{history_id}: {update_err}")
            db.rollback()
        finally:
            db.close()
        return result
    except Exception as e:
        logger.error(f"MANYCHAT | Erro crítico na tarefa de fundo do ManyChat: {e}")
        return {"status": "failed", "error": str(e)}

import json

def get_manychat_tokens(client_id: int) -> list:
    """
    Retorna a lista de tokens do ManyChat configurados para o client_id.
    Suporta formato JSON estruturado [ {"id": "...", "name": "...", "key": "..."}, ... ],
    formato separado por vírgulas ou quebra de linha, ou token único legado.
    """
    settings = get_settings(client_id)
    raw_keys = settings.get("MANYCHAT_API_KEYS")
    raw_single = settings.get("MANYCHAT_API_KEY")

    tokens = []
    
    if raw_keys:
        if isinstance(raw_keys, list):
            for idx, item in enumerate(raw_keys):
                if isinstance(item, dict) and item.get("key"):
                    tokens.append({
                        "id": str(item.get("id") or idx + 1),
                        "name": item.get("name") or f"Conta {idx + 1}",
                        "key": str(item.get("key")).strip()
                    })
                elif isinstance(item, str) and item.strip():
                    tokens.append({
                        "id": str(idx + 1),
                        "name": f"Conta {idx + 1}",
                        "key": item.strip()
                    })
        elif isinstance(raw_keys, str) and raw_keys.strip():
            raw_str = raw_keys.strip()
            if raw_str.startswith("[") and raw_str.endswith("]"):
                try:
                    parsed = json.loads(raw_str)
                    if isinstance(parsed, list):
                        for idx, item in enumerate(parsed):
                            if isinstance(item, dict) and item.get("key"):
                                tokens.append({
                                    "id": str(item.get("id") or idx + 1),
                                    "name": item.get("name") or f"Conta {idx + 1}",
                                    "key": str(item.get("key")).strip()
                                })
                            elif isinstance(item, str) and item.strip():
                                tokens.append({
                                    "id": str(idx + 1),
                                    "name": f"Conta {idx + 1}",
                                    "key": item.strip()
                                })
                except Exception:
                    pass
            if not tokens:
                parts = [p.strip() for p in raw_str.replace("\n", ",").split(",") if p.strip()]
                for idx, p in enumerate(parts):
                    tokens.append({
                        "id": str(idx + 1),
                        "name": f"Conta {idx + 1}",
                        "key": p
                    })

    if not tokens and raw_single and isinstance(raw_single, str) and raw_single.strip():
        raw_str = raw_single.strip()
        if raw_str.startswith("[") and raw_str.endswith("]"):
            try:
                parsed = json.loads(raw_str)
                if isinstance(parsed, list):
                    for idx, item in enumerate(parsed):
                        if isinstance(item, dict) and item.get("key"):
                            tokens.append({
                                "id": str(item.get("id") or idx + 1),
                                "name": item.get("name") or f"Conta {idx + 1}",
                                "key": str(item.get("key")).strip()
                            })
                        elif isinstance(item, str) and item.strip():
                            tokens.append({
                                "id": str(idx + 1),
                                "name": f"Conta {idx + 1}",
                                "key": item.strip()
                            })
            except Exception:
                pass
        if not tokens:
            parts = [p.strip() for p in raw_str.replace("\n", ",").split(",") if p.strip()]
            for idx, p in enumerate(parts):
                tokens.append({
                    "id": str(idx + 1),
                    "name": f"Conta {idx + 1}" if len(parts) > 1 else "Conta Principal",
                    "key": p
                })

    return tokens

_MANYCHAT_ROTATION_POINTERS = {}

def get_current_manychat_token_info(client_id: int) -> tuple:
    """
    Retorna (token_info, position, total) apontando para a conta atual na fila de rotação.
    NÃO avança a ponteira.
    """
    tokens = get_manychat_tokens(client_id)
    if not tokens:
        return (None, 0, 0)
    
    if len(tokens) == 1:
        return (tokens[0], 1, 1)

    current_idx = _MANYCHAT_ROTATION_POINTERS.get(client_id, 0)
    selected_idx = current_idx % len(tokens)
    
    return (tokens[selected_idx], selected_idx + 1, len(tokens))


def advance_manychat_rotation_pointer(client_id: int):
    """
    Avança a ponteira de rotação do ManyChat para a próxima conta após uma sincronização BEM-SUCEDIDA.
    """
    tokens = get_manychat_tokens(client_id)
    if not tokens or len(tokens) <= 1:
        return
    
    current_idx = _MANYCHAT_ROTATION_POINTERS.get(client_id, 0)
    _MANYCHAT_ROTATION_POINTERS[client_id] = (current_idx + 1) % len(tokens)
    logger.info(f"🔄 [MANYCHAT-ROTATION] Ponteira avançada para o próximo ManyChat (Cliente #{client_id}).")


def get_next_rotated_manychat_token(client_id: int) -> tuple:
    """
    Obtém o token atual da rotação e avança a ponteira sequencialmente (útil para testes e rotação direta).
    """
    token_info, pos, total = get_current_manychat_token_info(client_id)
    advance_manychat_rotation_pointer(client_id)
    return token_info, pos, total


async def sync_to_manychat(client_id: int, name: str, phone: str, tag: str, email: str = None, custom_field_name: str = None) -> dict:

    """
    Sincroniza contato com ManyChat utilizando rotação sequencial (Round-Robin).
    A ponteira de rotação só avança para a próxima conta se esta integração for 100% BEM-SUCEDIDA (status == 'success').
    """
    token_info, pos, total = get_current_manychat_token_info(client_id)
    if not token_info:
        return {
            "status": "skipped",
            "contact": {"status": "unknown", "id": None},
            "tag": {"status": "pending", "name": tag},
            "error": "API Key not configured"
        }

    res = await _sync_to_manychat_with_key(token_info["key"], name, phone, tag, email, custom_field_name=custom_field_name)
    res["account_name"] = token_info["name"]
    res["rotation_info"] = f"Rotação {pos} de {total}" if total > 1 else "Conta Única"
    key_str = str(token_info.get("key", "")).strip()
    if key_str:
        res["key_preview"] = f"...{key_str[-4:]}" if len(key_str) >= 4 else key_str

    if res.get("status") == "success":
        advance_manychat_rotation_pointer(client_id)
        logger.info(f"✅ [MANYCHAT-ROTATION] Sincronização BEM-SUCEDIDA na conta '{token_info['name']}' ({pos}/{total}). Rotação avançada.")
    else:
        logger.warning(f"⚠️ [MANYCHAT-ROTATION] Falha na sincronização na conta '{token_info['name']}' ({pos}/{total}). Ponteira MANTIDA na mesma conta para o próximo contato.")

    return res


MAX_NAME_SCAN_CANDIDATES = 25


async def _self_heal_manychat_contact(
    client: httpx.AsyncClient,
    headers: dict,
    subscriber_id: int,
    clean_phone_digits: str,
    custom_field_name: str = None,
    cf_id: int = None,
    located_via_cf: bool = False,
    located_via_phone: bool = False,
    contact_status: str = "created",
):
    """
    Auto-cura (best-effort): grava o telefone no campo customizado configurado e tenta
    preencher o System Field 'Phone' em contatos antigos para que futuras buscas sempre encontrem o ID.
    Falhas aqui nunca derrubam a aplicação da tag.
    """
    formatted_phone = f"+{clean_phone_digits}"
    cf_clean = (custom_field_name or "telefone_whatsapp").strip()
    if not cf_clean or cf_clean.startswith("{") or cf_clean.lower().startswith("phone"):
        cf_clean = "telefone_whatsapp"
    if cf_clean and not located_via_cf:
        try:
            if cf_id:
                cf_url = "https://api.manychat.com/fb/subscriber/setCustomField"
                cf_payload = {
                    "subscriber_id": subscriber_id,
                    "field_id": cf_id,
                    "field_value": formatted_phone,
                }
            else:
                cf_url = "https://api.manychat.com/fb/subscriber/setCustomFieldByName"
                cf_payload = {
                    "subscriber_id": subscriber_id,
                    "field_name": cf_clean,
                    "field_value": formatted_phone,
                }
            cf_resp = await client.post(cf_url, json=cf_payload, headers=headers)
            if cf_resp.status_code == 200:
                logger.info(
                    f"MANYCHAT | Auto-cura: campo customizado '{cf_clean}' atualizado para contato {subscriber_id}."
                )
            else:
                logger.warning(
                    f"MANYCHAT | Auto-cura: não foi possível atualizar campo '{cf_clean}' "
                    f"no contato {subscriber_id} (Status {cf_resp.status_code}): {cf_resp.text[:150]}"
                )
        except Exception as cf_err:
            logger.warning(
                f"MANYCHAT | Auto-cura: exceção ao gravar campo customizado '{cf_clean}' "
                f"no contato {subscriber_id}: {cf_err}"
            )

    if contact_status == "existed" and not located_via_phone:
        try:
            upd_url = "https://api.manychat.com/fb/subscriber/updateSubscriber"
            upd_payload = {
                "subscriber_id": subscriber_id,
                "phone": formatted_phone,
                "has_opt_in_sms": True,
            }
            upd_resp = await client.post(upd_url, json=upd_payload, headers=headers)
            if upd_resp.status_code == 200:
                logger.info(
                    f"MANYCHAT | Auto-cura: System Field 'Phone' atualizado no contato {subscriber_id}."
                )
            else:
                logger.warning(
                    f"MANYCHAT | Auto-cura: conta recusou atualizar System Field 'Phone' "
                    f"no contato {subscriber_id} (Status {upd_resp.status_code})."
                )
        except Exception as upd_err:
            logger.warning(
                f"MANYCHAT | Auto-cura: exceção ao atualizar System Field 'Phone' "
                f"no contato {subscriber_id}: {upd_err}"
            )


async def _sync_to_manychat_with_key(api_key: str, name: str, phone: str, tag: str, email: str = None, custom_field_name: str = None) -> dict:
    """
    Executa a sincronização para uma API Key específica do ManyChat.
    """
    result_status = {
        "status": "pending",
        "contact": {"status": "unknown", "id": None},
        "tag": {"status": "pending", "name": tag},
        "error": None
    }

    clean_phone_digits = "".join(filter(str.isdigit, str(phone or "")))
    if not clean_phone_digits:
        logger.warning("Sincronização do ManyChat abortada: Telefone ausente ou inválido.")
        result_status["status"] = "failed"
        result_status["contact"]["status"] = "failed"
        result_status["tag"]["status"] = "failed"
        result_status["error"] = "Erro: Telefone ausente ou inválido no webhook recebido"
        return result_status

    if not api_key or api_key == "seu_token_aqui":
        result_status["status"] = "skipped"
        result_status["error"] = "Apikey do manychat"
        return result_status

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "accept": "application/json"
    }


    try:
        async with httpx.AsyncClient(timeout=30.0) as client:

            # --- 1. TENTATIVA DE CRIAÇÃO DIRETA ---
            create_url = f"https://api.manychat.com/fb/subscriber/createSubscriber"
            create_payload = {
                "first_name": name,
                "phone": f"+{clean_phone_digits}",
                "whatsapp_phone": clean_phone_digits,
                "has_opt_in_sms": True,
                "consent_phrase": "Ao fornecer seu número, você concorda em receber mensagens de marketing."
            }
            if email:
                create_payload["email"] = email
                create_payload["has_opt_in_email"] = True

            create_payload_no_email = {
                "first_name": name,
                "phone": f"+{clean_phone_digits}",
                "whatsapp_phone": clean_phone_digits,
                "has_opt_in_sms": True,
                "consent_phrase": "Ao fornecer seu número, você concorda em receber mensagens de marketing."
            }

            logger.info(f"Tentando criar contato {clean_phone_digits} no ManyChat...")
            resp = await client.post(create_url, json=create_payload, headers=headers)
            
            # Se falhar por falta de permissão de email, tenta criar novamente sem email
            if resp.status_code == 400 and "Permission denied to import email" in resp.text:
                logger.warning("MANYCHAT | Conta sem permissão para e-mail. Tentando criar contato sem o campo de e-mail...")
                create_payload = dict(create_payload_no_email)
                resp = await client.post(create_url, json=create_payload, headers=headers)

            # Se falhar por recusa ao campo 'phone' (ex: conta sem SMS), faz fallback sem 'phone'
            if (
                resp.status_code == 400
                and "already exists" not in resp.text.lower()
                and "phone" in create_payload
                and ("phone" in resp.text.lower() or "sms" in resp.text.lower())
            ):
                logger.warning("MANYCHAT | Conta recusou campo 'phone' na criação. Tentando criar apenas com whatsapp_phone...")
                create_payload = {k: v for k, v in create_payload.items() if k != "phone"}
                create_payload_no_email = {k: v for k, v in create_payload_no_email.items() if k != "phone"}
                resp = await client.post(create_url, json=create_payload, headers=headers)

            subscriber_id = None
            located_via_phone = False
            located_via_cf = False
            cf_id = None
            
            if resp.status_code == 200:
                result = resp.json()
                subscriber_id = result.get("data", {}).get("id")
                logger.info(f"Contato criado com sucesso. ID: {subscriber_id}")
                result_status["contact"]["status"] = "created"
                result_status["contact"]["id"] = subscriber_id
            elif resp.status_code == 400 and "already exists" in resp.text:
                logger.info(f"Contato já existe. Iniciando Deep Scan para localizar o ID...")
                result_status["contact"]["status"] = "existed"
                
                # Tentar extrair o ID numérico da mensagem de erro (muitas respostas de erro trazem o ID do subscriber em conflito)
                match = re.search(r'\b\d{8,16}\b', resp.text)
                if match:
                    extracted_id = match.group(0)
                    if extracted_id != clean_phone_digits and extracted_id != clean_phone_digits[2:]:
                        try:
                            subscriber_id = int(extracted_id)
                            logger.info(f"ID {subscriber_id} extraído via regex da resposta de erro do ManyChat.")
                        except ValueError:
                            pass
                
                # A0. Tentar busca direta por e-mail se fornecido (mais rápido e preciso para conflitos de e-mail)
                if not subscriber_id and email:
                    find_email_url = f"https://api.manychat.com/fb/subscriber/findBySystemField?email={email}"
                    f_resp_email = await client.get(find_email_url, headers=headers)
                    if f_resp_email.status_code == 200:
                        subs = f_resp_email.json().get("data", [])
                        if subs:
                            subscriber_id = subs[0].get("id")
                            logger.info(f"ID {subscriber_id} localizado via E-mail ({email})")

                if not subscriber_id:
                    # Preparar variantes de telefone para comparação (incluindo nono dígito do Brasil de forma bidirecional)
                    phone_variants = [clean_phone_digits]
                    if clean_phone_digits.startswith("55"):
                        if len(clean_phone_digits) == 13:
                            # Remover o 9 (se for 13 dígitos)
                            variant_no_9 = "55" + clean_phone_digits[2:4] + clean_phone_digits[5:]
                            phone_variants.append(variant_no_9)
                        elif len(clean_phone_digits) == 12:
                            # Adicionar o 9 (se for 12 dígitos)
                            variant_with_9 = "55" + clean_phone_digits[2:4] + "9" + clean_phone_digits[4:]
                            phone_variants.append(variant_with_9)
                    
                    if not clean_phone_digits.startswith("55") and len(clean_phone_digits) in (10, 11):
                        phone_variants.append("55" + clean_phone_digits)
                        if len(clean_phone_digits) == 10:
                            phone_variants.append("55" + clean_phone_digits[:2] + "9" + clean_phone_digits[2:])
                            phone_variants.append(clean_phone_digits[:2] + "9" + clean_phone_digits[2:])
                    
                    extended_variants = [p for p in phone_variants] + [f"+{p}" for p in phone_variants]

                    # Buscar ID do campo customizado (usando custom_field_name da mapeação ou 'telefone_whatsapp' como padrão)
                    target_cf_name = (custom_field_name or "telefone_whatsapp").strip()
                    if target_cf_name.startswith("{") or target_cf_name.startswith("phone"):
                        target_cf_name = "telefone_whatsapp"

                    cf_id = None
                    try:
                        cf_resp = await client.get("https://api.manychat.com/fb/page/getCustomFields", headers=headers)
                        if cf_resp.status_code == 200:
                            custom_fields = cf_resp.json().get("data", [])
                            for cf in custom_fields:
                                if cf.get("name", "").lower() == target_cf_name.lower():
                                    cf_id = cf.get("id")
                                    logger.info(f"MANYCHAT | Campo customizado '{target_cf_name}' encontrado com ID: {cf_id}")
                                    break
                    except Exception as cf_err:
                        logger.error(f"Erro ao buscar campo customizado '{target_cf_name}' no ManyChat: {cf_err}")

                    # A. Tentar busca direta por múltiplos campos (Fallback rápido, sem duplicatas)
                    raw_search_targets = extended_variants + ([clean_phone_digits[2:]] if len(clean_phone_digits) > 2 else [])
                    search_targets = list(dict.fromkeys(raw_search_targets))
                    for p_var in search_targets:
                        encoded_p_var = quote(p_var, safe="")
                        # 0. Tenta pelo campo customizado se localizado (testando tanto sem '+' quanto com '+')
                        if cf_id:
                            find_url_cf = f"https://api.manychat.com/fb/subscriber/findByCustomField?field_id={cf_id}&field_value={encoded_p_var}"
                            try:
                                f_resp_cf = await client.get(find_url_cf, headers=headers)
                                if f_resp_cf.status_code == 200:
                                    subs_cf = f_resp_cf.json().get("data", [])
                                    if subs_cf:
                                        subscriber_id = subs_cf[0].get("id")
                                        located_via_cf = True
                                        located_via_phone = True
                                        logger.info(f"ID {subscriber_id} localizado via custom field '{target_cf_name}' ({p_var})")
                                        break
                            except Exception as cf_search_err:
                                logger.error(f"Erro ao buscar por custom field no ManyChat: {cf_search_err}")

                        # 1. Tenta pelo campo 'phone' padrão
                        find_url = f"https://api.manychat.com/fb/subscriber/findBySystemField?phone={encoded_p_var}"
                        f_resp = await client.get(find_url, headers=headers)
                        if f_resp.status_code == 200:
                            subs = f_resp.json().get("data", [])
                            if subs:
                                subscriber_id = subs[0].get("id")
                                located_via_phone = True
                                logger.info(f"ID {subscriber_id} localizado via phone ({p_var})")
                                break
                        
                        # 2. Tenta pelo campo 'whatsapp_id' (Algumas contas usam wa_id)
                        for param in ["whatsapp_id", "wa_id"]:
                            find_url_wa = f"https://api.manychat.com/fb/subscriber/getInfoByWhatsAppId?{param}={encoded_p_var}"
                            f_resp_wa = await client.get(find_url_wa, headers=headers)
                            if f_resp_wa.status_code == 200:
                                res_wa = f_resp_wa.json()
                                if res_wa.get("status") == "success":
                                    subscriber_id = res_wa.get("data", {}).get("id")
                                    located_via_phone = True
                                    logger.info(f"ID {subscriber_id} localizado via {param} ({p_var})")
                                    break
                        if subscriber_id: break
                
                # B. Deep Scan por Nome (Nome completo e, se não achar, fallback pelo primeiro nome)
                clean_name = (name or "").strip()
                if not subscriber_id and clean_name and clean_name.lower() != "name":
                    name_queries = [(clean_name, True)]
                    name_parts = [part for part in clean_name.split() if part]
                    if len(name_parts) > 1 and len(name_parts[0]) >= 2:
                        name_queries.append((name_parts[0], False))

                    inspected_ids = set()
                    total_inspected = 0

                    for query_name, allow_single_unverified in name_queries:
                        if subscriber_id or total_inspected >= MAX_NAME_SCAN_CANDIDATES:
                            break
                        logger.info(f"Busca direta falhou. Vasculhando candidatos por nome '{query_name}'...")
                        find_url_name = f"https://api.manychat.com/fb/subscriber/findByName?name={quote(query_name, safe='')}"
                        name_resp = await client.get(find_url_name, headers=headers)
                        if name_resp.status_code != 200:
                            continue
                        candidates = name_resp.json().get("data", [])
                        logger.info(f"Encontrados {len(candidates)} candidatos para '{query_name}'. Investigando...")
                        for cand in candidates:
                            if total_inspected >= MAX_NAME_SCAN_CANDIDATES:
                                logger.info(f"Limite de {MAX_NAME_SCAN_CANDIDATES} candidatos atingido no Deep Scan por nome.")
                                break
                            c_id = cand.get("id")
                            if not c_id or c_id in inspected_ids:
                                continue
                            inspected_ids.add(c_id)
                            total_inspected += 1

                            info_url = f"https://api.manychat.com/fb/subscriber/getInfo?subscriber_id={c_id}"
                            info_resp = await client.get(info_url, headers=headers)
                            if info_resp.status_code == 200:
                                details = info_resp.json().get("data", {})
                                
                                c_wa_id = str(details.get("whatsapp_id") or "")
                                c_wa_phone = str(details.get("whatsapp_phone") or "")
                                c_wa_obj_id = str(details.get("whatsapp_info", {}).get("id") or "")
                                
                                found_match = False
                                for v in search_targets:
                                    v_clean = v.replace("+", "")
                                    if v_clean in [c_wa_id.replace("+", ""), c_wa_phone.replace("+", ""), c_wa_obj_id.replace("+", "")]:
                                        found_match = True
                                        break
                                
                                if found_match:
                                    subscriber_id = c_id
                                    logger.info(f"✅ SUCESSO! ID {subscriber_id} localizado via WhatsApp ID no scan de nome ('{query_name}').")
                                    break
                                
                                if email and email.lower() == str(details.get("email") or "").lower():
                                    subscriber_id = c_id
                                    logger.info(f"✅ SUCESSO! ID {subscriber_id} localizado via Email no scan de nome ('{query_name}').")
                                    break
                                
                                if allow_single_unverified and len(candidates) == 1 and not c_wa_id and not c_wa_phone:
                                    subscriber_id = c_id
                                    logger.info(f"Candidato único '{query_name}' sem WhatsApp ID. Assumindo que é o perfil correto para vincular.")
                                    break
                
                if subscriber_id:
                    result_status["contact"]["id"] = subscriber_id
            else:
                logger.error(f"Erro inesperado no ManyChat (Status {resp.status_code}): {resp.text}")
                result_status["status"] = "failed"
                result_status["error"] = f"API Error {resp.status_code}: {resp.text[:200]}"
                
            if subscriber_id:
                # --- 2. ADIÇÃO DE TAG ---
                # Garantir que a tag existe
                await client.post(f"https://api.manychat.com/fb/page/createTag", json={"name": tag}, headers=headers)
                
                # Aplicar a tag
                tag_add_payload = {"subscriber_id": subscriber_id, "tag_name": tag}
                tag_resp = await client.post(f"https://api.manychat.com/fb/subscriber/addTagByName", 
                                           json=tag_add_payload, 
                                           headers=headers)
                if tag_resp.status_code == 200:
                    logger.info(f"Tag '{tag}' aplicada com sucesso ao contato {subscriber_id}")
                    result_status["tag"]["status"] = "applied"
                    result_status["status"] = "success"
                    # Auto-cura best-effort: grava telefone no campo customizado / System Field Phone
                    await _self_heal_manychat_contact(
                        client=client,
                        headers=headers,
                        subscriber_id=subscriber_id,
                        clean_phone_digits=clean_phone_digits,
                        custom_field_name=custom_field_name,
                        cf_id=cf_id,
                        located_via_cf=located_via_cf,
                        located_via_phone=located_via_phone,
                        contact_status=result_status["contact"]["status"],
                    )
                else:
                    logger.warning(f"Erro ao aplicar tag no contato existente {subscriber_id} (Status {tag_resp.status_code}): {tag_resp.text}. Iniciando fallback de deleção e re-criação...")
                    
                    # --- FALLBACK DE DELEÇÃO E RE-CRIAÇÃO ---
                    # Se localizamos o ID, mas a aplicação da tag falhou (porque o contato está quebrado ou sem canal ativo),
                    # deletamos e recriamos o contato no ManyChat para registrá-lo com o telefone correto.
                    delete_url = "https://api.manychat.com/fb/subscriber/deleteSubscriber"
                    try:
                        del_resp = await client.post(delete_url, json={"subscriber_id": subscriber_id}, headers=headers)
                        if del_resp.status_code == 200:
                            logger.info(f"MANYCHAT | Contato {subscriber_id} deletado com sucesso do ManyChat.")
                            # Tentar recriar agora com o telefone correto
                            resp_retry = await client.post(create_url, json=create_payload, headers=headers)
                            if resp_retry.status_code == 400 and "Permission denied to import email" in resp_retry.text:
                                resp_retry = await client.post(create_url, json=create_payload_no_email, headers=headers)
                            
                            if resp_retry.status_code == 200:
                                result_retry = resp_retry.json()
                                new_sub_id = result_retry.get("data", {}).get("id")
                                logger.info(f"MANYCHAT | Contato recriado com sucesso após deleção. Novo ID: {new_sub_id}")
                                result_status["contact"]["status"] = "created"
                                result_status["contact"]["id"] = new_sub_id
                                
                                # Aplicar a tag no novo contato recriado
                                tag_retry_resp = await client.post(f"https://api.manychat.com/fb/subscriber/addTagByName", 
                                                                   json={"subscriber_id": new_sub_id, "tag_name": tag}, 
                                                                   headers=headers)
                                if tag_retry_resp.status_code == 200:
                                    logger.info(f"Tag '{tag}' aplicada com sucesso ao novo contato {new_sub_id}")
                                    result_status["tag"]["status"] = "applied"
                                    result_status["status"] = "success"
                                    result_status["error"] = None
                                    await _self_heal_manychat_contact(
                                        client=client,
                                        headers=headers,
                                        subscriber_id=new_sub_id,
                                        clean_phone_digits=clean_phone_digits,
                                        custom_field_name=custom_field_name,
                                        cf_id=cf_id,
                                        located_via_cf=False,
                                        located_via_phone=False,
                                        contact_status="created",
                                    )
                                else:
                                    result_status["tag"]["status"] = "failed"
                                    result_status["status"] = "partial_success"
                                    result_status["error"] = f"Tag error: {tag_retry_resp.text[:200]}"
                            else:
                                result_status["status"] = "failed"
                                result_status["error"] = f"Erro ao recriar contato após deleção: {resp_retry.text[:200]}"
                        else:
                            logger.warning(f"MANYCHAT | Falha ao deletar contato {subscriber_id} (Status {del_resp.status_code}): {del_resp.text}")
                            result_status["tag"]["status"] = "failed"
                            result_status["status"] = "failed"
                            result_status["error"] = f"Tag error: {tag_resp.text[:200]}"
                    except Exception as del_err:
                        logger.error(f"MANYCHAT | Exceção ao tentar deletar/recriar contato {subscriber_id}: {del_err}")
                        result_status["status"] = "failed"
                        result_status["error"] = str(del_err)
            else:
                logger.error("Falha total em localizar ou criar o contato no ManyChat após Deep Scan.")
                if result_status["status"] != "failed":
                    result_status["status"] = "failed"
                    result_status["error"] = (
                        "O contato já existe no ManyChat, mas a API não conseguiu localizá-lo porque o "
                        "campo de telefone do sistema (System Field 'Phone') está vazio nesse contato no ManyChat, "
                        "e a busca por e-mail ou nome também falhou. Certifique-se de preencher o Telefone "
                        "do Sistema ou usar o nome idêntico ao do perfil do WhatsApp para que a busca encontre o ID."
                    )

    except Exception as e:
        logger.error(f"Exceção ao sincronizar com ManyChat: {e}")
        result_status["status"] = "failed"
        result_status["error"] = str(e)

    return result_status
