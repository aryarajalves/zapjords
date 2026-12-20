import asyncio
import copy
import os
import random
import zoneinfo
from datetime import datetime, timezone, timedelta

from sqlalchemy.orm.attributes import flag_modified

import models
import database


def SessionLocal():
    return database.SessionLocal()


from chatwoot_client import ChatwootClient
from rabbitmq_client import rabbitmq
from config_loader import get_setting
from core.logger import setup_logger
from services.utils.bulk_helpers import (
    render_template_body,
    extract_body_from_components,
    resolve_template_body_with_sync,
    sanitize_template_components,
    extract_trigger_invite_config,
    ensure_bulk_invite_vars,
)
from services.utils.phone_utils import normalize_phone
from services.bulk_persistence import get_sent_phones_set, update_trigger_stats, record_blocked_status, record_skipped_status
from services.bulk_core import send_smart_message, _extract_header_media

# Re-exportações para compatibilidade retrógrada (Padrão Barrel)
from services.bulk_funnel import process_bulk_funnel
from services.bulk_simulation import simulate_lifecycle, notify_progress
from services.bulk_errors import translate_meta_error
from services.bulk_dynamic_labels import refresh_dynamic_label_contacts, sync_queued_dynamic_triggers
from services.bulk_ab_test import (
    SmoothWeightedSelector,
    is_template_blocked_error,
    mark_ab_variant_blocked,
    normalize_ab_test_config,
    record_ab_rescue,
)
from services.bulk_utility_guard import (
    enforce_utility_guard_before_batch,
    format_utility_reclassified_reason,
)
from services.bulk_dispatch_helpers import (
    sanitize_and_deduplicate_contacts,
    check_initial_deadline_expiration,
    prefetch_blocked_and_resting,
    check_batch_deadline_expiration,
    extract_contact_vars,
    build_progress_payload,
    BRAZIL_TZ,
)

logger = setup_logger(__name__)


async def process_bulk_send(
    trigger_id: int,
    template_name: str,
    contacts: list,
    delay: int,
    concurrency: int,
    language: str = 'pt_BR',
    components: list = None,
    direct_message: str = None,
    direct_message_params: dict = None,
    db=None
):
    logger.info(f"Starting BULK SEND {trigger_id} | Contacts: {len(contacts or [])} | Delay: {delay}s |  Concurrency: {concurrency} | Lang: {language} | DM: {bool(direct_message)}")

    # 1. Inicialização do Trigger e cliente de envio
    db_init = db or SessionLocal()
    should_close_init = (db is None)
    try:
        init_trig = db_init.query(models.ScheduledTrigger).get(trigger_id)
        if not init_trig:
            return logger.error(f"ScheduledTrigger {trigger_id} not found")

        if not components and getattr(init_trig, "template_components", None):
            components = init_trig.template_components

        chatwoot = ChatwootClient(client_id=init_trig.client_id)

        is_stress_test_flag = (getattr(init_trig, 'is_stress_test', False) is True) or (getattr(init_trig, 'product_name', None) == 'SCALE_TEST')
        if is_stress_test_flag:
            chatwoot.simulate = True
            try:
                chatwoot.simulate_sync_error_rate = max(
                    0.0, min(1.0, float(os.getenv("STRESS_TEST_SYNC_ERROR_RATE", "0.10")))
                )
            except (TypeError, ValueError):
                chatwoot.simulate_sync_error_rate = 0.10
        is_simulate_messaging = is_stress_test_flag or (getattr(chatwoot, 'simulate', False) is True) or (os.getenv("SIMULATE_MESSAGING", "false").lower() in ("true", "1", "yes"))

        # Se for um agendamento dinâmico por etiqueta, recarrega os contatos atualizados
        updated_dynamic_contacts = await refresh_dynamic_label_contacts(init_trig, db=db_init)
        if updated_dynamic_contacts is not None:
            contacts = updated_dynamic_contacts

        # Higienização e deduplicação preventiva
        trigger_invite_cfg = extract_trigger_invite_config(init_trig)
        contacts, duplicates_removed, invalid_removed = sanitize_and_deduplicate_contacts(contacts, trigger_id)

        if not contacts:
            if init_trig:
                init_trig.status = "completed"
                init_trig.total_sent = 0
                init_trig.total_failed = 0
            db_init.query(models.ScheduledTrigger).filter_by(id=trigger_id).update({
                "status": "completed", "total_sent": 0, "total_failed": 0
            })
            db_init.commit()
            return

        # Checagem de prazo limite antes do início
        if check_initial_deadline_expiration(init_trig, contacts, template_name, db_init, trigger_id):
            return

        total = len(contacts)
        existing_status_count = db_init.query(models.MessageStatus).filter(
            models.MessageStatus.trigger_id == trigger_id
        ).count()

        # Configuração de Teste A/B com failover automático (2 a 4 variantes)
        ab_config = None
        ab_selector = None
        try:
            ab_config = normalize_ab_test_config(getattr(init_trig, "ab_test_config", None))
        except ValueError as e_ab_init:
            logger.warning(f"⚠️ [BULK_AB] Configuração A/B inválida no trigger #{trigger_id}: {e_ab_init}")
            ab_config = None

        if ab_config:
            ab_selector = SmoothWeightedSelector(ab_config)
            if existing_status_count == 0 and len(contacts) > 1:
                random.shuffle(contacts)

        # Configuração opcional de simulação de bloqueio #132015 ou troca Utilidade->Marketing no Teste de Escala
        ab_sim_block_cfg = None
        ab_sim_utility_cfg = None
        ab_sim_variant_counts = {}
        if is_stress_test_flag:
            raw_sim_block = (init_trig.processed_data or {}).get("ab_simulate_block")
            if ab_config and isinstance(raw_sim_block, dict) and raw_sim_block.get("mode") not in (None, "", "none"):
                ab_sim_block_cfg = raw_sim_block
            raw_sim_util = (init_trig.processed_data or {}).get("ab_simulate_utility_to_marketing")
            if isinstance(raw_sim_util, dict) and raw_sim_util.get("mode") not in (None, "", "none"):
                ab_sim_utility_cfg = raw_sim_util

        all_phones = [normalize_phone(c if isinstance(c, str) else (c.get('phone') or c.get('telefone') or '')) for c in contacts]

        if existing_status_count > 0:
            # Retomada de disparo parcial ou retry: preserva contatos originais e contadores já processados
            if not init_trig.contacts_list or len(contacts) >= len(init_trig.contacts_list):
                init_trig.contacts_list = contacts
                init_trig.total_contacts = total
            else:
                total = init_trig.total_contacts or len(init_trig.contacts_list)
            init_trig.pending_contacts = all_phones
            try:
                from services.triggers_service import reconcile_trigger_stats_logic
                await reconcile_trigger_stats_logic(trigger_id, init_trig.client_id, db_init)
            except Exception as e_init_rec:
                logger.warning(f"⚠️ [BULK RESUME] Aviso ao reconciliar contadores iniciais do trigger #{trigger_id}: {e_init_rec}")
            init_trig.status = "processing"
        else:
            init_trig.contacts_list = contacts
            init_trig.pending_contacts = all_phones
            init_trig.processed_contacts = []
            init_trig.total_sent = init_trig.total_failed = init_trig.total_blocked = 0
            init_trig.total_contacts = total
            init_trig.status = "processing"

        # Timestamp de início (preserva se já existir no resume)
        pdata = dict(init_trig.processed_data or {})
        if "started_at" not in pdata:
            pdata["started_at"] = datetime.utcnow().isoformat()
        pdata.pop("finished_at", None)
        if duplicates_removed > 0:
            pdata["duplicates_removed"] = duplicates_removed
        if invalid_removed > 0:
            pdata["invalid_removed"] = invalid_removed
        init_trig.processed_data = pdata

        c_label = init_trig.chatwoot_label
        c_contact_labels = getattr(init_trig, "contact_labels", None)
        c_id = init_trig.client_id
        trig_exclusion_list = list(init_trig.exclusion_list or []) if getattr(init_trig, 'exclusion_list', None) else []

        from services.engine import log_node_execution
        client_name = get_setting("CLIENT_NAME", "ZAPVOICE", client_id=init_trig.client_id)
        log_node_execution(db_init, init_trig, node_id='DISCOVERY', status='completed', details=f'{client_name}: Iniciando disparo em massa...')
        log_node_execution(db_init, init_trig, node_id='DELIVERY', status='processing', details=f'{client_name}: Enviando para {total} contatos...')
        db_init.commit()
    finally:
        if should_close_init:
            db_init.close()

    # 2. Pré-carregamento do cache do template (e variantes A/B se ativo)
    template_body_cache = None
    template_btn_info = {"quick_replies": [], "has_special_buttons": False}
    ab_variant_caches = {}
    if c_id and (template_name or ab_config):
        db_tmpl = SessionLocal()
        try:
            if template_name:
                template_body_cache, template_btn_info = await resolve_template_body_with_sync(db_tmpl, c_id, template_name)
            if ab_config:
                for v_item in ab_config.get("variants", []):
                    v_tpl = v_item.get("template_name")
                    if v_tpl:
                        v_body, v_btn = await resolve_template_body_with_sync(db_tmpl, c_id, v_tpl)
                        ab_variant_caches[v_item["key"]] = (v_body, v_btn)
        finally:
            db_tmpl.close()

    # 3. Pré-carregamento de bloqueados, descanso e exclusão
    db_check_init = SessionLocal()
    try:
        blocked_set, sent_phones_set = await prefetch_blocked_and_resting(c_id, trig_exclusion_list, trigger_id, db_check_init)
    finally:
        db_check_init.close()

    # 4. Pré-aquecimento do Media ID da Meta para headers multimídia (template único e variantes A/B)
    warmup_component_lists = []
    if components:
        warmup_component_lists.append(components)
    if ab_config:
        for v_item in ab_config.get("variants", []):
            if v_item.get("components"):
                warmup_component_lists.append(v_item["components"])

    warmed_media_urls = set()
    for comp_list in warmup_component_lists:
        header_media = _extract_header_media(comp_list)
        if header_media:
            m_type, m_url = header_media
            if m_url in warmed_media_urls:
                continue
            warmed_media_urls.add(m_url)
            try:
                logger.info(f"🚀 [BULK WARMUP] Pré-carregando mídia do header ({m_type}) para obter Media ID único na Meta: {m_url}")
                wa_client = getattr(chatwoot, "_wa", chatwoot)
                media_payload = {"link": m_url}
                if hasattr(wa_client, "_resolve_and_upload_media_param"):
                    await wa_client._resolve_and_upload_media_param(m_type, media_payload)
                    if media_payload.get("id"):
                        logger.info(f"✅ [BULK WARMUP] Media ID ({media_payload['id']}) obtido e armazenado em cache para todos os contatos!")
            except Exception as e_warm:
                logger.warning(f"⚠️ [BULK WARMUP] Não foi possível pré-aquecer mídia do template: {e_warm}")

    # 5. Loop de envio por lotes (concurrency)
    all_sim_tasks = []
    try:
        i = 0
        while i < len(contacts):
            db_batch = SessionLocal()
            try:
                current_trig = db_batch.query(models.ScheduledTrigger).get(trigger_id)
                if not current_trig or current_trig.status in ['cancelled', 'deleted_pending', 'aborted', 'failed']:
                    if current_trig and current_trig.status == 'deleted_pending':
                        db_batch.delete(current_trig)
                        db_batch.commit()
                    return

                # Atualizar heartbeat a cada iteração
                pdata = dict(current_trig.processed_data or {})
                pdata["last_heartbeat"] = datetime.utcnow().isoformat()
                current_trig.processed_data = pdata
                db_batch.commit()

                # Espera se estiver pausado
                while current_trig and current_trig.status == 'paused':
                    pdata = dict(current_trig.processed_data or {})
                    pdata["last_heartbeat"] = datetime.utcnow().isoformat()
                    current_trig.processed_data = pdata
                    db_batch.commit()
                    await asyncio.sleep(5)
                    db_batch.refresh(current_trig)
                    if not current_trig or current_trig.status == 'cancelled':
                        return

                # Checagem de Proteção Utilidade -> Marketing antes do lote (Camadas 1, 2 e 3)
                if enforce_utility_guard_before_batch(db_batch, current_trig, ab_config, template_name, c_id):
                    await rabbitmq.publish_event("trigger_updated", {"trigger_id": trigger_id, "status": "aborted", "client_id": c_id})
                    return

                # Checagem de expiração de prazo do lote
                if await check_batch_deadline_expiration(current_trig, contacts, i, sent_phones_set, template_name, c_id, db_batch, trigger_id, rabbitmq):
                    return

                batch = contacts[i:i + concurrency]
                batch_phones_norm = [normalize_phone(c if isinstance(c, str) else (c.get('phone') or c.get('telefone') or '')) for c in batch]

                windows = db_batch.query(models.ContactWindow).filter(
                    models.ContactWindow.client_id == c_id,
                    models.ContactWindow.phone.in_(batch_phones_norm)
                ).all()
                batch_interaction_map = {w.phone: w.last_interaction_at for w in windows}

                lead_name_map = {}
                try:
                    leads_in_batch = db_batch.query(models.WebhookLead).filter(
                        models.WebhookLead.client_id == c_id,
                        models.WebhookLead.phone.in_(batch_phones_norm)
                    ).all()
                    for ld in leads_in_batch:
                        if getattr(ld, "phone", None) and getattr(ld, "name", None):
                            ld_name = str(ld.name).strip()
                            if ld_name and not ld_name.isdigit():
                                lead_name_map[normalize_phone(ld.phone)] = ld_name
                except Exception:
                    pass

                tasks = []
                batch_meta = []
                seen_in_batch = set()
                pre_skipped_records = []

                for c in batch:
                    phone_raw = c if isinstance(c, str) else (c.get('phone') or c.get('telefone') or c.get('whatsapp') or '')
                    phone = normalize_phone(phone_raw)
                    if not phone:
                        pre_skipped_records.append({
                            "phone_number": str(phone_raw or "SEM_TELEFONE")[:50],
                            "failure_reason": "Telefone ausente ou inválido",
                        })
                        continue
                    if phone in seen_in_batch:
                        pre_skipped_records.append({
                            "phone_number": phone,
                            "failure_reason": "Número duplicado na lista (ignorado para evitar repetição)",
                        })
                        continue
                    if phone in sent_phones_set:
                        continue
                    seen_in_batch.add(phone)

                    name = ""
                    phone_digits = "".join(filter(str.isdigit, str(phone)))
                    if isinstance(c, dict):
                        raw_n = str(c.get('{{1}}') or c.get('1') or c.get('name') or c.get('nome') or c.get('cliente') or "").strip()
                        raw_n_digits = "".join(filter(str.isdigit, raw_n))
                        if raw_n and not (raw_n.startswith("{{") and raw_n.endswith("}}")) and not (raw_n_digits and raw_n_digits == phone_digits):
                            name = raw_n
                        if not name and 'components' in c:
                            for comp in c['components']:
                                if str(comp.get("type", "")).lower() == "body":
                                    p0 = comp.get("parameters", [])[0] if comp.get("parameters") else None
                                    cand = str((p0.get("text") if isinstance(p0, dict) else p0) or "").strip()
                                    cand_digits = "".join(filter(str.isdigit, cand))
                                    if cand and not (cand.startswith("{{") and cand.endswith("}}")) and not (cand_digits and cand_digits == phone_digits):
                                        name = cand
                                    break
                    if not name:
                        name = lead_name_map.get(phone, "")

                    phone_suffix = phone[-8:] if len(phone) >= 8 else phone
                    if phone in blocked_set or phone_suffix in blocked_set:
                        tasks.append(asyncio.create_task(asyncio.to_thread(record_blocked_status, trigger_id, phone)))
                        batch_meta.append({"phone": phone, "name": name, "blocked": True, "vars": {}, "contact_obj": c})
                        continue

                    cvars = extract_contact_vars(c, name)
                    contact_vars = c.get('vars') if isinstance(c, dict) else None
                    raw_contact_comps = c.get('components') if isinstance(c, dict) else None
                    rescued_from_key = c.get('_ab_rescued_from') if isinstance(c, dict) else None

                    # Seleção dinâmica de variante A/B ativa (com rebalanceamento automático)
                    contact_ab_variant = None
                    contact_template_name = template_name
                    contact_language = language
                    contact_body_cache = template_body_cache
                    contact_btn_info = template_btn_info
                    base_components = components

                    if ab_selector is not None:
                        chosen_var = ab_selector.pick_next()
                        if chosen_var:
                            contact_ab_variant = chosen_var["key"]
                            contact_template_name = chosen_var["template_name"]
                            contact_language = chosen_var.get("language") or language
                            contact_body_cache, contact_btn_info = ab_variant_caches.get(
                                contact_ab_variant, (template_body_cache, template_btn_info)
                            )
                            if chosen_var.get("components"):
                                base_components = chosen_var["components"]

                    per_contact_components = raw_contact_comps if raw_contact_comps else base_components
                    contact_vars = await ensure_bulk_invite_vars(
                        client_id=c_id,
                        components=per_contact_components or [],
                        contact_vars=contact_vars,
                        invite_config=trigger_invite_cfg
                    )
                    resolved_components = sanitize_template_components(
                        per_contact_components or [],
                        contact_name=name,
                        contact_phone=phone,
                        contact_vars=contact_vars,
                        template_body=contact_body_cache
                    )

                    batch_meta.append({
                        "phone": phone,
                        "name": name,
                        "blocked": False,
                        "vars": cvars,
                        "contact_vars": contact_vars,
                        "components": resolved_components,
                        "contact_obj": c,
                        "ab_variant": contact_ab_variant,
                        "template_name": contact_template_name,
                        "body_cache": contact_body_cache,
                        "rescued_from": rescued_from_key,
                    })
                    tasks.append(send_smart_message(
                        chatwoot, phone, trigger_id, (contact_template_name or "").split('|')[0], contact_language,
                        components=resolved_components, direct_message=direct_message, direct_message_params=direct_message_params,
                        last_interaction=batch_interaction_map.get(phone), template_body_cache=contact_body_cache,
                        template_btn_info=contact_btn_info, contact_name=name,
                        chatwoot_label=c_label,
                        contact_labels=c_contact_labels,
                        conversation_id=c.get('conversation_id') or c.get('id') if isinstance(c, dict) else None,
                        contact_vars=contact_vars
                    ))

                if not tasks:
                    if pre_skipped_records:
                        for sk in pre_skipped_records:
                            db_batch.add(models.MessageStatus(
                                trigger_id=trigger_id,
                                phone_number=sk["phone_number"],
                                status="skipped",
                                failure_reason=sk["failure_reason"],
                                content=f"[Pulado] {template_name or 'Mensagem Direta'}",
                            ))
                        update_trigger_stats(db_batch, trigger_id, skipped=len(pre_skipped_records), commit=True)
                    i += concurrency
                    continue

                # Libera a conexão do pool antes das chamadas HTTP externas para a Meta/Chatwoot
                db_batch.close()
                db_batch = None

                results = await asyncio.gather(*tasks, return_exceptions=True)

                # Reabre a conexão apenas para persistir os resultados do lote rapidamente
                db_batch = SessionLocal()
                current_trig = db_batch.query(models.ScheduledTrigger).get(trigger_id)
                if not current_trig:
                    return

                sent_message_ids = []
                batch_sent = batch_failed = batch_blocked = 0
                batch_skipped = len(pre_skipped_records)
                for sk in pre_skipped_records:
                    db_batch.add(models.MessageStatus(
                        trigger_id=trigger_id,
                        phone_number=sk["phone_number"],
                        status="skipped",
                        failure_reason=sk["failure_reason"],
                        content=f"[Pulado] {template_name or 'Mensagem Direta'}",
                    ))
                abort_disparo = False
                abort_reason = None
                ab_config_dirty = False
                rescued_batch_contacts = []

                for idx, res in enumerate(results):
                    meta = batch_meta[idx]
                    if meta["blocked"]:
                        batch_blocked += 1
                        continue

                    vars_dict = dict(meta.get("vars", {}))
                    meta_tpl_name = meta.get("template_name") or template_name
                    meta_ab_variant = meta.get("ab_variant")
                    meta_body_cache = meta.get("body_cache") if meta.get("body_cache") is not None else template_body_cache

                    # Simulação controlada de bloqueio #132015 ou troca Utilidade->Marketing no Teste de Escala
                    sim_key = meta_ab_variant or "SINGLE"
                    cur_count = ab_sim_variant_counts.get(sim_key, 0)
                    if ab_sim_block_cfg and meta_ab_variant:
                        sim_mode = str(ab_sim_block_cfg.get("mode") or "none").lower()
                        sim_after = max(0, int(ab_sim_block_cfg.get("after_sent") or 0))
                        sim_targets = ab_sim_block_cfg.get("variants") or (
                            [ab_sim_block_cfg.get("variant")] if ab_sim_block_cfg.get("variant") else []
                        )
                        sim_targets_upper = {str(v).upper() for v in sim_targets if v}
                        should_sim_block = (
                            (sim_mode == "all" and cur_count >= sim_after)
                            or (sim_mode in ("variant", "variants") and meta_ab_variant.upper() in sim_targets_upper and cur_count >= sim_after)
                        )
                        if should_sim_block:
                            res = {
                                "error": True,
                                "detail": "(#132015) O template está temporariamente indisponível para uso porque foi pausado devido à baixa qualidade."
                            }
                    if ab_sim_utility_cfg:
                        u_mode = str(ab_sim_utility_cfg.get("mode") or "none").lower()
                        u_after = max(0, int(ab_sim_utility_cfg.get("after_sent") or 0))
                        u_targets = ab_sim_utility_cfg.get("variants") or (
                            [ab_sim_utility_cfg.get("variant")] if ab_sim_utility_cfg.get("variant") else []
                        )
                        u_targets_upper = {str(v).upper() for v in u_targets if v}
                        should_sim_util = (
                            (u_mode == "all" and cur_count >= u_after)
                            or (u_mode in ("variant", "variants") and meta_ab_variant and meta_ab_variant.upper() in u_targets_upper and cur_count >= u_after)
                            or (u_mode == "single" and not meta_ab_variant and cur_count >= u_after)
                        )
                        if should_sim_util:
                            res = {
                                "error": True,
                                "detail": format_utility_reclassified_reason(meta_tpl_name or template_name or "template", source="simulacao_escala"),
                                "_utility_reclassified": True,
                            }
                    ab_sim_variant_counts[sim_key] = cur_count + 1

                    try:
                        with db_batch.begin_nested():
                            if isinstance(res, Exception):
                                fail_msg = models.MessageStatus(
                                    trigger_id=trigger_id,
                                    phone_number=meta["phone"],
                                    contact_name=meta.get("name") or "",
                                    status='failed',
                                    failure_reason=str(res),
                                    template_name=meta_tpl_name,
                                    ab_variant=meta_ab_variant,
                                    content=f"[Falha no Envio] {meta_tpl_name or 'Mensagem Direta'}",
                                    **vars_dict
                                )
                                db_batch.add(fail_msg)
                                batch_failed += 1
                                continue

                            is_success = False
                            message_id = None
                            msg_type = res.get("type", "UNKNOWN") if isinstance(res, dict) else "UNKNOWN"

                            if isinstance(res, dict) and not res.get("error"):
                                raw_res = res.get("result") or res
                                message_id = (raw_res.get("messages", [{}])[0].get("id") or raw_res.get("id", "")).replace("wamid.", "")
                                if message_id:
                                    is_success = True

                            if is_success:
                                if direct_message:
                                    content = direct_message
                                elif meta_body_cache:
                                    content = render_template_body(meta_body_cache, meta["components"] or [], contact_name=meta["name"])
                                else:
                                    content = extract_body_from_components(meta["components"] or [])
                                    if not content:
                                        content = f"[Template: {meta_tpl_name}]"

                                tpl_media_url = None
                                if meta.get("components"):
                                    for comp in meta["components"]:
                                        if str(comp.get("type", "")).lower() == "header":
                                            params = comp.get("parameters", [])
                                            for param in params:
                                                param_type = str(param.get("type", "")).lower()
                                                if param_type in ["image", "video", "document"]:
                                                    media_data = param.get(param_type, {})
                                                    if isinstance(media_data, dict):
                                                        tpl_media_url = media_data.get("link") or media_data.get("url")

                                if tpl_media_url:
                                    vars_dict["var5"] = tpl_media_url

                                existing_ms = db_batch.query(models.MessageStatus).filter(
                                    models.MessageStatus.message_id == message_id
                                ).first()
                                early_status = 'sent'
                                early_deliv_counted = False
                                early_read_counted = False
                                early_price_brl = None
                                early_price_cat = None

                                if existing_ms:
                                    if existing_ms.trigger_id != trigger_id:
                                        if existing_ms.status in ('delivered', 'read', 'interaction'):
                                            early_status = existing_ms.status
                                            early_deliv_counted = bool(existing_ms.delivered_counted)
                                            early_read_counted = bool(existing_ms.read_counted)
                                            early_price_brl = existing_ms.meta_price_brl
                                            early_price_cat = existing_ms.meta_price_category
                                        existing_ms.message_id = f"reclaimed_{existing_ms.id}_{existing_ms.trigger_id}"
                                        db_batch.flush()
                                        existing_ms = None
                                    else:
                                        existing_ms.phone_number = meta["phone"]
                                        existing_ms.contact_name = meta.get("name") or ""
                                        existing_ms.message_type = msg_type
                                        existing_ms.content = content
                                        existing_ms.template_name = meta_tpl_name
                                        existing_ms.ab_variant = meta_ab_variant
                                        for k_v, v_v in vars_dict.items():
                                            setattr(existing_ms, k_v, v_v)

                                if not existing_ms:
                                    msg_status = models.MessageStatus(
                                        trigger_id=trigger_id, message_id=message_id, phone_number=meta["phone"],
                                        contact_name=meta.get("name") or "",
                                        status=early_status, delivered_counted=early_deliv_counted, read_counted=early_read_counted,
                                        meta_price_brl=early_price_brl, meta_price_category=early_price_cat,
                                        message_type=msg_type, content=content, template_name=meta_tpl_name,
                                        ab_variant=meta_ab_variant,
                                        **vars_dict
                                    )
                                    db_batch.add(msg_status)
                                batch_sent += 1
                                sent_phones_set.add(meta["phone"])
                                sent_message_ids.append(message_id)
                                if ab_config and meta.get("rescued_from") and meta_ab_variant:
                                    record_ab_rescue(ab_config, meta["rescued_from"], meta_ab_variant, 1)
                                    ab_config_dirty = True
                            else:
                                is_skipped_24h = isinstance(res, dict) and res.get("skipped_24h") is True
                                if is_skipped_24h:
                                    skip_reason = res.get("skip_reason") or "Template já enviado nas últimas 24h"
                                    record_skipped_status(trigger_id, meta["phone"], reason=skip_reason)
                                    batch_skipped += 1
                                else:
                                    reason = "Erro na API da Meta ou dados inválidos"
                                    if isinstance(res, dict):
                                        if res.get("detail"):
                                            reason = res.get("detail")
                                        elif res.get("error"):
                                            err_val = res.get("error")
                                            reason = res.get("detail") or "Erro na API da Meta ou dados inválidos" if isinstance(err_val, bool) else str(err_val)
                                    reason = translate_meta_error(reason)

                                    # Failover Automático de Teste A/B quando template for bloqueado/pausado (#132015, #132016, #132001) ou reclassificado de Utilidade -> Marketing
                                    is_util_reclass = isinstance(res, dict) and res.get("_utility_reclassified") is True
                                    if ab_config and meta_ab_variant and (is_template_blocked_error(reason) or is_util_reclass):
                                        has_remaining = mark_ab_variant_blocked(ab_config, meta_ab_variant, reason)
                                        ab_config_dirty = True
                                        if has_remaining:
                                            raw_c = meta.get("contact_obj")
                                            rescue_obj = dict(raw_c) if isinstance(raw_c, dict) else {"phone": meta["phone"]}
                                            rescue_obj["phone"] = meta["phone"]
                                            rescue_obj["_ab_rescued_from"] = meta_ab_variant
                                            rescued_batch_contacts.append(rescue_obj)
                                            continue
                                        else:
                                            abort_disparo = True
                                            abort_reason = (
                                                "🛡️ Disparo abortado automaticamente pela Proteção Utilidade: "
                                                "todos os templates do Teste A/B foram pausados/bloqueados ou reclassificados para Marketing pela Meta."
                                                if is_util_reclass
                                                else "Todos os templates do Teste A/B foram pausados/bloqueados pela Meta."
                                            )
                                    elif not ab_config and is_util_reclass:
                                        abort_disparo = True
                                        abort_reason = reason

                                    fail_msg = models.MessageStatus(
                                        trigger_id=trigger_id,
                                        phone_number=meta["phone"],
                                        contact_name=meta.get("name") or "",
                                        status='failed',
                                        failure_reason=reason,
                                        template_name=meta_tpl_name,
                                        ab_variant=meta_ab_variant,
                                        content=f"[Falha no Envio] {meta_tpl_name or 'Mensagem Direta'}",
                                        **vars_dict
                                    )
                                    db_batch.add(fail_msg)
                                    from services.meta_failure_policy import apply_meta_failure_policy
                                    policy_action = apply_meta_failure_policy(
                                        db_batch, fail_msg, current_trig, reason, client_id=c_id
                                    )
                                    if policy_action != "retrying":
                                        batch_failed += 1

                                    if not ab_config and ("132015" in reason or "paused due to low quality" in reason):
                                        abort_disparo = True
                                        abort_reason = "(#132015) O template está temporariamente indisponível para uso porque foi pausado devido à baixa qualidade."
                    except Exception as e_contact_item:
                        logger.error(
                            f"⚠️ [BULK_CONTACT_ERR] Erro isolado ao persistir resultado do contato {meta.get('phone')} no disparo #{trigger_id}: {e_contact_item}"
                        )
                        batch_failed += 1

                update_trigger_stats(db_batch, trigger_id, sent=batch_sent, failed=batch_failed, blocked=batch_blocked, skipped=batch_skipped, commit=False)

                if ab_config_dirty and ab_config is not None:
                    current_trig.ab_test_config = copy.deepcopy(ab_config)
                    flag_modified(current_trig, "ab_test_config")

                if rescued_batch_contacts and not abort_disparo:
                    insert_pos = i + concurrency
                    contacts[insert_pos:insert_pos] = rescued_batch_contacts

                if abort_disparo:
                    current_trig.status = 'aborted'
                    current_trig.failure_reason = abort_reason
                    logger.error(f"🛑 [ABORT] Disparo {trigger_id} abortado. Template pausado por baixa qualidade.")

                if current_trig.status == 'deleted_pending':
                    db_batch.delete(current_trig)
                    db_batch.commit()
                    logger.info(f"🗑️ [BULK] Disparo #{trigger_id} deletado pelo usuário. Encerrando worker.")
                    return

                if current_trig.status == 'cancelling':
                    from services.engine import log_node_execution
                    current_trig.status = 'cancelled'
                    log_node_execution(db_batch, current_trig, node_id=current_trig.current_node_id or 'DELIVERY',
                                       status='cancelled', details='Disparo cancelado pelo usuário. Batch atual foi concluído antes de encerrar.')
                    db_batch.commit()
                    logger.info(f"🛑 [BULK] Disparo #{trigger_id} cancelado graciosamente após batch.")
                    await rabbitmq.publish_event("trigger_updated", {"trigger_id": trigger_id, "status": "cancelled", "client_id": c_id})
                    return

                try:
                    db_batch.commit()
                except Exception as e_batch_commit:
                    logger.warning(f"⚠️ [BULK_BATCH_COMMIT_RETRY] Erro ao comitar lote no disparo #{trigger_id}: {e_batch_commit}. Tentando novamente em 0.5s...")
                    db_batch.rollback()
                    await asyncio.sleep(0.5)
                    try:
                        db_batch.commit()
                    except Exception as e_batch_commit_2:
                        logger.error(f"❌ [BULK_BATCH_COMMIT_ERR] Falha definitiva ao comitar lote no disparo #{trigger_id}: {e_batch_commit_2}. Isolando falha do lote para prosseguir campanha.")
                        db_batch.rollback()

                if is_simulate_messaging:
                    for mid in sent_message_ids:
                        all_sim_tasks.append(asyncio.create_task(simulate_lifecycle(mid, trigger_id, c_id)))

                try:
                    db_batch.refresh(current_trig)
                except Exception:
                    current_trig = db_batch.query(models.ScheduledTrigger).get(trigger_id)
                progress_payload = build_progress_payload(trigger_id, c_id, current_trig, len(contacts)) if current_trig else {}
                db_batch.close()
                db_batch = None

                if progress_payload:
                    await rabbitmq.publish_event("bulk_progress", progress_payload)

                if abort_disparo:
                    return

            except Exception as e_batch_loop:
                logger.error(f"⚠️ [BULK_BATCH_ERR] Erro isolado no lote (índice {i}) do disparo #{trigger_id}: {e_batch_loop}. Continuando próximos lotes...")
                if db_batch is not None:
                    try:
                        db_batch.rollback()
                    except Exception:
                        pass
            finally:
                if db_batch is not None:
                    db_batch.close()

            i += concurrency
            if i < len(contacts):
                await asyncio.sleep(delay)

        # 6. Aguardar simulações de ciclo de vida se aplicável
        if all_sim_tasks:
            logger.info(f"⏳ [SIMULATE] Aguardando conclusão da simulação de ciclo de vida ({len(all_sim_tasks)} tarefas) para o Trigger #{trigger_id}...")
            await asyncio.gather(*all_sim_tasks, return_exceptions=True)

        # 7. Finalização do Disparo
        db_final = SessionLocal()
        try:
            t = db_final.query(models.ScheduledTrigger).get(trigger_id)
            if t and t.status == 'cancelling':
                from services.engine import log_node_execution
                log_node_execution(db_final, t, node_id=t.current_node_id or 'DELIVERY',
                                   status='cancelled', details='Disparo cancelado pelo usuário. Todos os contatos do último batch foram processados antes do encerramento.')
                t.status = 'cancelled'
                db_final.commit()
                logger.info(f"🛑 [BULK] Disparo #{trigger_id} finalizado como cancelado (todos os batches já tinham sido processados).")
                await rabbitmq.publish_event("trigger_updated", {"trigger_id": trigger_id, "status": "cancelled", "client_id": c_id})
            elif t and t.status not in ['cancelled']:
                from services.triggers_service import reconcile_trigger_stats_logic
                try:
                    await reconcile_trigger_stats_logic(trigger_id, c_id, db_final)
                    db_final.refresh(t)
                except Exception as e_rec:
                    logger.warning(f"⚠️ [RECONCILE] Falha na reconciliação final de estatísticas do #{trigger_id}: {e_rec}")

                from services.engine import log_node_execution
                client_name = get_setting("CLIENT_NAME", "ZAPVOICE", client_id=t.client_id)
                log_node_execution(db_final, t, node_id='DELIVERY', status='completed', details=f'{client_name}: Envio finalizado para {t.total_sent} contatos.')

                pdata = dict(t.processed_data or {})
                pdata["finished_at"] = datetime.utcnow().isoformat()
                t.processed_data = pdata
                t.status = "completed"
                db_final.commit()

                await rabbitmq.publish_event("bulk_progress", build_progress_payload(trigger_id, c_id, t, total, {"status": "completed", "processed_data": pdata}))
        finally:
            db_final.close()

    except Exception as e_fatal_bulk:
        logger.error(f"❌ [BULK_FATAL_ERROR] Exceção não tratada no disparo #{trigger_id}: {e_fatal_bulk}")
        db_recovery = SessionLocal()
        try:
            t_rec = db_recovery.query(models.ScheduledTrigger).get(trigger_id)
            if t_rec and getattr(t_rec, 'status', None) == 'processing':
                rec_sent_val = getattr(t_rec, 'total_sent', 0)
                rec_failed_val = getattr(t_rec, 'total_failed', 0)
                rec_skipped_val = getattr(t_rec, 'total_skipped', 0)
                rec_blocked_val = getattr(t_rec, 'total_blocked', 0)
                rec_sent_int = int(rec_sent_val) if isinstance(rec_sent_val, (int, float)) else 0
                rec_proc_int = (
                    rec_sent_int
                    + (int(rec_failed_val) if isinstance(rec_failed_val, (int, float)) else 0)
                    + (int(rec_skipped_val) if isinstance(rec_skipped_val, (int, float)) else 0)
                    + (int(rec_blocked_val) if isinstance(rec_blocked_val, (int, float)) else 0)
                )
                t_rec.status = 'completed' if (rec_sent_int > 0 and rec_proc_int >= total) else 'failed'
                t_rec.failure_reason = f"Erro de processamento: {str(e_fatal_bulk)}"
                db_recovery.commit()
                logger.info(f"🛡️ [RECOVERY] Status do Trigger #{trigger_id} atualizado para '{t_rec.status}' após erro fatal.")

                await rabbitmq.publish_event("bulk_progress", build_progress_payload(trigger_id, c_id, t_rec, total, {
                    "status": t_rec.status,
                    "failure_reason": t_rec.failure_reason
                }))
                await rabbitmq.publish_event("trigger_updated", {
                    "trigger_id": trigger_id,
                    "status": t_rec.status,
                    "client_id": c_id
                })
        except Exception as e_rec:
            logger.error(f"❌ [RECOVERY_FAILED] Erro ao recuperar trigger em exceção fatal: {e_rec}")
        finally:
            db_recovery.close()
