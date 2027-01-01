from datetime import datetime, timedelta, timezone
import models
from core.logger import logger
from rabbitmq_client import rabbitmq


def _get_mapping_delay_seconds(mapping) -> int:
    """Reaproveita o mesmo atraso (delay_minutes + delay_seconds) configurado no gatilho de WhatsApp."""
    delay_min = int(getattr(mapping, "delay_minutes", 0) or 0)
    delay_sec = int(getattr(mapping, "delay_seconds", 0) or 0)
    return max(0, (delay_min * 60) + delay_sec)


async def process_webhook_email_actions(
    db,
    client_id: int,
    mapping,
    history,
    phone: str,
    variables: dict,
    has_email_action: bool,
    email_template_id: int,
    email_funnel_id: int,
    has_whatsapp_action: bool,
    email_subject_override: str = None,
    use_template_subject_if_override_empty: bool = False,
) -> bool:
    """
    Processa ações de envio de template único de e-mail e matrícula em funil de e-mail marketing.
    Reaproveita o atraso (delay_minutes / delay_seconds) do gatilho: quando > 0, agenda o disparo
    com status='queued' para execução pelo scheduler; quando 0, dispara imediatamente.
    Grava o ScheduledTrigger no banco de dados para garantir visibilidade no histórico de disparos da integração.
    Retorna True se a automação é exclusivamente de e-mail e deve ser encerrada.
    """
    contact_email = variables.get("email")
    total_delay_sec = _get_mapping_delay_seconds(mapping)

    if contact_email and has_email_action:
        logger.info(
            f"📧 [EMAIL_WEBHOOK] Processando envio de e-mail marketing para {contact_email} "
            f"(template={email_template_id}, funil={email_funnel_id}, atraso={total_delay_sec}s)"
        )

        # 1. Envio de Template de E-mail Único
        if email_template_id:
            try:
                email_tpl = db.query(models.EmailTemplate).filter(
                    models.EmailTemplate.id == email_template_id,
                    models.EmailTemplate.client_id == client_id,
                    models.EmailTemplate.is_active == True
                ).first()

                if email_tpl:
                    email_cfg = db.query(models.EmailConfig).filter(
                        models.EmailConfig.client_id == client_id
                    ).first()

                    if email_cfg:
                        if use_template_subject_if_override_empty:
                            subject = (email_subject_override or "").strip() or email_tpl.subject
                        else:
                            subject = (email_subject_override or "").strip() or getattr(mapping, "email_subject", None) or email_tpl.subject

                        if total_delay_sec > 0:
                            scheduled_time = datetime.now(timezone.utc) + timedelta(seconds=total_delay_sec)
                            email_processed_data = dict(variables or {})
                            email_processed_data.update({
                                "email_action_type": "template",
                                "email_to": contact_email,
                                "email_template_id": email_template_id,
                                "email_template_name": email_tpl.name,
                                "email_subject_override": subject,
                                "email_delay_seconds": total_delay_sec,
                            })
                            st_email = models.ScheduledTrigger(
                                scheduled_time=scheduled_time,
                                status="queued",
                                contact_name=variables.get("name") or "Contato Webhook",
                                contact_phone=phone or contact_email,
                                template_name=f"E-mail: {email_tpl.name}",
                                template_components=[],
                                template_language="pt_BR",
                                client_id=client_id,
                                product_name=variables.get("product_name"),
                                is_free_message=True,
                                cost_per_unit=0.0,
                                sent_as="EMAIL",
                                total_sent=0,
                                total_delivered=0,
                                total_failed=0,
                                event_type=history.event_type,
                                integration_id=mapping.integration_id,
                                is_bulk=False,
                                processed_data=email_processed_data,
                            )
                            db.add(st_email)
                            db.commit()
                            logger.info(
                                f"⏳ [EMAIL_WEBHOOK] E-mail '{subject}' agendado para {contact_email} "
                                f"em {total_delay_sec}s (scheduled_time={scheduled_time.isoformat()})."
                            )
                        else:
                            from services.email_service import send_single_email, extract_template_invite_config
                            email_res = await send_single_email(
                                config=email_cfg,
                                to_email=contact_email,
                                subject=subject,
                                body_html=email_tpl.body_html,
                                recipient_name=variables,
                                invite_config=extract_template_invite_config(email_tpl)
                            )
                            is_success = bool(email_res.get("success"))
                            email_processed_data = dict(variables or {})
                            email_processed_data.update({
                                "email_to": contact_email,
                                "email_template_name": email_tpl.name,
                                "email_subject_rendered": email_res.get("rendered_subject") or subject,
                                "email_body_html_rendered": email_res.get("rendered_html") or email_tpl.body_html,
                            })
                            st_email = models.ScheduledTrigger(
                                scheduled_time=datetime.now(timezone.utc),
                                status="completed" if is_success else "failed",
                                failure_reason=None if is_success else str(email_res.get("error") or "Falha no envio de e-mail"),
                                contact_name=variables.get("name") or "Contato Webhook",
                                contact_phone=phone or contact_email,
                                template_name=f"E-mail: {email_tpl.name}",
                                template_components=[],
                                template_language="pt_BR",
                                client_id=client_id,
                                product_name=variables.get("product_name"),
                                is_free_message=True,
                                cost_per_unit=0.0,
                                sent_as="EMAIL",
                                total_sent=1 if is_success else 0,
                                total_delivered=1 if is_success else 0,
                                total_failed=0 if is_success else 1,
                                event_type=history.event_type,
                                integration_id=mapping.integration_id,
                                is_bulk=False,
                                processed_data=email_processed_data
                            )
                            db.add(st_email)
                            db.commit()
                            if is_success:
                                logger.info(f"✅ [EMAIL_WEBHOOK] E-mail '{subject}' enviado com sucesso para {contact_email} e registrado no histórico de disparos.")
                            else:
                                logger.error(f"❌ [EMAIL_WEBHOOK] Falha ao enviar e-mail para {contact_email}: {email_res.get('error')}")
                    else:
                        logger.warning(f"⚠️ [EMAIL_WEBHOOK] Nenhuma configuração de e-mail (EmailConfig) ativa para o cliente {client_id}")
                        st_email = models.ScheduledTrigger(
                            scheduled_time=datetime.now(timezone.utc),
                            status="failed",
                            failure_reason="Nenhuma configuração SMTP de e-mail ativa para o cliente",
                            contact_name=variables.get("name") or "Contato Webhook",
                            contact_phone=phone or contact_email,
                            template_name=f"E-mail: {email_tpl.name}",
                            template_components=[],
                            client_id=client_id,
                            is_free_message=True,
                            cost_per_unit=0.0,
                            sent_as="EMAIL",
                            total_sent=0,
                            total_failed=1,
                            event_type=history.event_type,
                            integration_id=mapping.integration_id,
                            is_bulk=False,
                            processed_data=variables
                        )
                        db.add(st_email)
                        db.commit()
                else:
                    logger.warning(f"⚠️ [EMAIL_WEBHOOK] Template de e-mail {email_template_id} não encontrado ou inativo")
                    st_email = models.ScheduledTrigger(
                        scheduled_time=datetime.now(timezone.utc),
                        status="failed",
                        failure_reason=f"Template de e-mail #{email_template_id} não encontrado ou inativo",
                        contact_name=variables.get("name") or "Contato Webhook",
                        contact_phone=phone or contact_email,
                        template_name=f"E-mail: #{email_template_id}",
                        template_components=[],
                        client_id=client_id,
                        is_free_message=True,
                        cost_per_unit=0.0,
                        sent_as="EMAIL",
                        total_sent=0,
                        total_failed=1,
                        event_type=history.event_type,
                        integration_id=mapping.integration_id,
                        is_bulk=False,
                        processed_data=variables
                    )
                    db.add(st_email)
                    db.commit()
            except Exception as e_mail:
                logger.error(f"❌ [EMAIL_WEBHOOK] Erro inesperado ao enviar template de e-mail: {e_mail}", exc_info=True)
                try:
                    st_err = models.ScheduledTrigger(
                        scheduled_time=datetime.now(timezone.utc),
                        status="failed",
                        failure_reason=f"Erro no envio de e-mail: {str(e_mail)}",
                        contact_name=variables.get("name") or "Contato Webhook",
                        contact_phone=phone or contact_email,
                        template_name="E-mail",
                        client_id=client_id,
                        is_free_message=True,
                        cost_per_unit=0.0,
                        sent_as="EMAIL",
                        total_sent=0,
                        total_failed=1,
                        event_type=history.event_type,
                        integration_id=mapping.integration_id,
                        is_bulk=False,
                        processed_data=variables
                    )
                    db.add(st_err)
                    db.commit()
                except Exception:
                    pass

        # 2. Inscrição em Funil de E-mail Marketing
        if email_funnel_id:
            try:
                email_funnel = db.query(models.EmailFunnel).filter(
                    models.EmailFunnel.id == email_funnel_id,
                    models.EmailFunnel.client_id == client_id
                ).first()
                funnel_title = email_funnel.name if email_funnel else f"#{email_funnel_id}"

                if total_delay_sec > 0:
                    scheduled_time = datetime.now(timezone.utc) + timedelta(seconds=total_delay_sec)
                    funnel_processed_data = dict(variables or {})
                    funnel_processed_data.update({
                        "email_action_type": "funnel",
                        "email_to": contact_email,
                        "email_funnel_id": email_funnel_id,
                        "email_funnel_name": funnel_title,
                        "email_delay_seconds": total_delay_sec,
                    })
                    st_funnel = models.ScheduledTrigger(
                        scheduled_time=scheduled_time,
                        status="queued",
                        contact_name=variables.get("name") or "Contato Webhook",
                        contact_phone=phone or contact_email,
                        template_name=f"Funil E-mail: {funnel_title}",
                        template_components=[],
                        client_id=client_id,
                        product_name=variables.get("product_name"),
                        is_free_message=True,
                        cost_per_unit=0.0,
                        sent_as="EMAIL",
                        total_sent=0,
                        total_delivered=0,
                        total_failed=0,
                        event_type=history.event_type,
                        integration_id=mapping.integration_id,
                        is_bulk=False,
                        processed_data=funnel_processed_data,
                    )
                    db.add(st_funnel)
                    db.commit()
                    logger.info(
                        f"⏳ [EMAIL_WEBHOOK] Matrícula de {contact_email} no funil #{email_funnel_id} "
                        f"agendada para {scheduled_time.isoformat()} ({total_delay_sec}s)."
                    )
                else:
                    from services.email_funnel_service import enroll_contact_in_funnel
                    lead = db.query(models.WebhookLead).filter(
                        models.WebhookLead.client_id == client_id,
                        models.WebhookLead.email == contact_email
                    ).first()

                    await enroll_contact_in_funnel(
                        db=db,
                        client_id=client_id,
                        funnel_id=email_funnel_id,
                        contact_email=contact_email,
                        contact_name=variables.get("name"),
                        lead_id=lead.id if lead else None,
                        start_immediately=True
                    )
                    logger.info(f"✅ [EMAIL_WEBHOOK] Lead {contact_email} matriculado no funil de e-mail #{email_funnel_id}")

                    st_funnel = models.ScheduledTrigger(
                        scheduled_time=datetime.now(timezone.utc),
                        status="completed",
                        contact_name=variables.get("name") or "Contato Webhook",
                        contact_phone=phone or contact_email,
                        template_name=f"Funil E-mail: {funnel_title}",
                        template_components=[],
                        client_id=client_id,
                        product_name=variables.get("product_name"),
                        is_free_message=True,
                        cost_per_unit=0.0,
                        sent_as="EMAIL",
                        total_sent=1,
                        total_delivered=1,
                        event_type=history.event_type,
                        integration_id=mapping.integration_id,
                        is_bulk=False,
                        processed_data=variables
                    )
                    db.add(st_funnel)
                    db.commit()
            except Exception as e_funnel:
                logger.error(f"❌ [EMAIL_WEBHOOK] Erro ao matricular lead no funil de e-mail: {e_funnel}", exc_info=True)
                try:
                    st_err = models.ScheduledTrigger(
                        scheduled_time=datetime.now(timezone.utc),
                        status="failed",
                        failure_reason=f"Erro ao matricular no funil de e-mail: {str(e_funnel)}",
                        contact_name=variables.get("name") or "Contato Webhook",
                        contact_phone=phone or contact_email,
                        template_name=f"Funil E-mail: #{email_funnel_id}",
                        client_id=client_id,
                        is_free_message=True,
                        cost_per_unit=0.0,
                        sent_as="EMAIL",
                        total_sent=0,
                        total_failed=1,
                        event_type=history.event_type,
                        integration_id=mapping.integration_id,
                        is_bulk=False,
                        processed_data=variables
                    )
                    db.add(st_err)
                    db.commit()
                except Exception:
                    pass
    elif not contact_email and has_email_action and not has_whatsapp_action:
        history.status = "failed"
        history.error_message = "Campo de e-mail não encontrado no payload do webhook"
        try:
            st_no_email = models.ScheduledTrigger(
                scheduled_time=datetime.now(timezone.utc),
                status="failed",
                failure_reason="Campo de e-mail não encontrado no payload do webhook",
                contact_name=variables.get("name") or "Contato Webhook",
                contact_phone=phone or "Sem e-mail",
                template_name="E-mail Marketing",
                client_id=client_id,
                is_free_message=True,
                cost_per_unit=0.0,
                sent_as="EMAIL",
                total_sent=0,
                total_failed=1,
                event_type=history.event_type,
                integration_id=mapping.integration_id,
                is_bulk=False,
                processed_data=variables
            )
            db.add(st_no_email)
            db.commit()
        except Exception:
            pass

    # Se houver apenas ação de E-mail Marketing (sem WhatsApp), encerra o webhook com sucesso
    if not has_whatsapp_action:
        history.status = "processed"
        db.commit()
        logger.info(f"✅ AUTO_SUCCESS | Webhook #{history.id} processado com sucesso para E-mail Marketing.")
        try:
            await rabbitmq.publish_event("webhook_history_update", {
                "history_id": int(history.id),
                "integration_id": str(history.integration_id),
                "client_id": int(client_id),
                "event_type": history.event_type,
                "status": "processed",
                "processed_data": history.processed_data,
                "duplicate_count": history.duplicate_count or 0,
                "is_new": False
            })
        except Exception as ws_err:
            logger.warning(f"Erro ao emitir evento WS de webhook processed (email only): {ws_err}")
        return True

    return False
