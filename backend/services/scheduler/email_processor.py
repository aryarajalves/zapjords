from services.blocked_contacts_service import is_email_blocked
from datetime import datetime, timezone
import models
from sqlalchemy import and_, or_
from sqlalchemy.orm.attributes import flag_modified
from database import SessionLocal
from rabbitmq_client import rabbitmq
from core.logger import setup_logger
from services.email_service import send_single_email, extract_template_invite_config

logger = setup_logger(__name__)


async def execute_scheduled_webhook_email_trigger(db, trigger):
    """
    Executa um ScheduledTrigger individual de e-mail (sent_as='EMAIL') que foi
    agendado com atraso pelo fluxo de webhooks.
    Suporta envio de template único (com persistência da prévia renderizada) e
    matrícula em funil de e-mail marketing.
    """
    pdata = dict(trigger.processed_data or {})
    contact_email = (pdata.get("email_to") or pdata.get("email") or "").strip()
    action_type = pdata.get("email_action_type") or (
        "funnel" if pdata.get("email_funnel_id") else "template"
    )

    try:
        if not contact_email:
            raise ValueError("E-mail do destinatário não encontrado no agendamento.")

        # Ação 1: Matrícula em Funil de E-mail Marketing
        if action_type == "funnel" and pdata.get("email_funnel_id"):
            from services.email_funnel_service import enroll_contact_in_funnel
            funnel_id = int(pdata["email_funnel_id"])
            lead = db.query(models.WebhookLead).filter(
                models.WebhookLead.client_id == trigger.client_id,
                models.WebhookLead.email == contact_email
            ).first()
            await enroll_contact_in_funnel(
                db=db,
                client_id=trigger.client_id,
                funnel_id=funnel_id,
                contact_email=contact_email,
                contact_name=pdata.get("name") or trigger.contact_name,
                lead_id=lead.id if lead else None,
                start_immediately=True
            )
            trigger.status = "completed"
            trigger.failure_reason = None
            trigger.total_sent = 1
            trigger.total_delivered = 1
            trigger.total_failed = 0
            db.commit()
            logger.info(
                f"✅ [EMAIL_SCHEDULER] Trigger #{trigger.id} matriculou {contact_email} no funil #{funnel_id}."
            )
        else:
            # Ação 2: Envio de Template de E-mail Único
            email_template_id = pdata.get("email_template_id")
            if not email_template_id:
                raise ValueError("ID do template de e-mail não encontrado no agendamento.")

            email_tpl = db.query(models.EmailTemplate).filter(
                models.EmailTemplate.id == int(email_template_id),
                models.EmailTemplate.client_id == trigger.client_id,
                models.EmailTemplate.is_active == True
            ).first()
            if not email_tpl:
                trigger.status = "failed"
                trigger.failure_reason = f"Template de e-mail #{email_template_id} não encontrado ou inativo"
                trigger.total_sent = 0
                trigger.total_delivered = 0
                trigger.total_failed = 1
                db.commit()
                logger.warning(f"⚠️ [EMAIL_SCHEDULER] Trigger #{trigger.id}: {trigger.failure_reason}")
            else:
                email_cfg = db.query(models.EmailConfig).filter(
                    models.EmailConfig.client_id == trigger.client_id
                ).first()
                if not email_cfg:
                    trigger.status = "failed"
                    trigger.failure_reason = "Nenhuma configuração SMTP de e-mail ativa para o cliente"
                    trigger.total_sent = 0
                    trigger.total_delivered = 0
                    trigger.total_failed = 1
                    db.commit()
                    logger.warning(f"⚠️ [EMAIL_SCHEDULER] Trigger #{trigger.id}: {trigger.failure_reason}")
                else:
                    subject = (pdata.get("email_subject_override") or "").strip() or email_tpl.subject
                    email_res = await send_single_email(
                        config=email_cfg,
                        to_email=contact_email,
                        subject=subject,
                        body_html=email_tpl.body_html,
                        recipient_name=pdata,
                        invite_config=extract_template_invite_config(email_tpl)
                    )
                    is_success = bool(email_res.get("success"))
                    pdata.update({
                        "email_to": contact_email,
                        "email_template_name": email_tpl.name,
                        "email_subject_rendered": email_res.get("rendered_subject") or subject,
                        "email_body_html_rendered": email_res.get("rendered_html") or email_tpl.body_html,
                    })
                    trigger.processed_data = pdata
                    if hasattr(trigger, "_sa_instance_state"):
                        flag_modified(trigger, "processed_data")
                    trigger.status = "completed" if is_success else "failed"
                    trigger.failure_reason = None if is_success else str(
                        email_res.get("error") or "Falha no envio de e-mail"
                    )
                    trigger.total_sent = 1 if is_success else 0
                    trigger.total_delivered = 1 if is_success else 0
                    trigger.total_failed = 0 if is_success else 1
                    db.commit()
                    if is_success:
                        logger.info(
                            f"✅ [EMAIL_SCHEDULER] Trigger #{trigger.id} enviou e-mail '{subject}' para {contact_email}."
                        )
                    else:
                        logger.error(
                            f"❌ [EMAIL_SCHEDULER] Trigger #{trigger.id} falhou ao enviar e-mail para "
                            f"{contact_email}: {trigger.failure_reason}"
                        )
    except Exception as e_mail:
        logger.error(
            f"❌ [EMAIL_SCHEDULER] Erro inesperado ao executar trigger de e-mail #{trigger.id}: {e_mail}",
            exc_info=True
        )
        trigger.status = "failed"
        trigger.failure_reason = f"Erro no envio de e-mail agendado: {str(e_mail)}"
        trigger.total_sent = 0
        trigger.total_delivered = 0
        trigger.total_failed = 1
        db.commit()

    try:
        await rabbitmq.publish_event("trigger_updated", {
            "trigger_id": trigger.id,
            "client_id": trigger.client_id,
            "status": trigger.status,
        })
    except Exception as ws_err:
        logger.warning(f"⚠️ Erro ao publicar evento WS do trigger de e-mail #{trigger.id}: {ws_err}")


async def process_scheduled_email_dispatches(db_session=None):
    """
    Verifica disparos de e-mail agendados cujo horário já passou e os executa.
    Roda em todo ciclo do scheduler.
    """
    db = db_session or SessionLocal()
    close_db = db_session is None
    try:
        now_utc = datetime.now(timezone.utc)
        # 1. Recuperar dispatches que ficaram em 'processing' ou 'scheduled' vencidos
        due_dispatches = db.query(models.EmailDispatch).filter(
            or_(
                and_(
                    models.EmailDispatch.status == "scheduled",
                    models.EmailDispatch.scheduled_time <= now_utc
                ),
                models.EmailDispatch.status == "processing"
            )
        ).with_for_update(skip_locked=True).all()

        if not due_dispatches:
            return

        for dispatch in due_dispatches:
            logger.info(f"📧 [EMAIL SCHEDULER] Processando disparo ID={dispatch.id} (Status: {dispatch.status}, Total: {dispatch.total_contacts})...")
            if dispatch.status != "processing":
                dispatch.status = "processing"
                db.commit()

            # Notifica WebSocket
            try:
                await rabbitmq.publish_event("email_dispatch_updated", {
                    "dispatch_id": dispatch.id,
                    "client_id": dispatch.client_id,
                    "status": "processing",
                    "total_sent": dispatch.total_sent or 0,
                    "total_failed": dispatch.total_failed or 0
                })
            except Exception as ws_err:
                logger.warning(f"⚠️ Erro ao publicar evento WS de e-mail: {ws_err}")

            try:
                config = db.query(models.EmailConfig).filter_by(client_id=dispatch.client_id).first()
                if not config:
                    dispatch.status = "failed"
                    dispatch.failure_reason = "Configuração de e-mail não encontrada para o cliente."
                    db.commit()
                    logger.error(f"❌ [EMAIL SCHEDULER] Disparo {dispatch.id} falhou: sem config de e-mail.")
                    await rabbitmq.publish_event("email_dispatch_updated", {
                        "dispatch_id": dispatch.id,
                        "client_id": dispatch.client_id,
                        "status": "failed",
                        "failure_reason": dispatch.failure_reason
                    })
                    continue

                template = db.query(models.EmailTemplate).filter_by(
                    id=dispatch.template_id, client_id=dispatch.client_id
                ).first()
                if not template:
                    dispatch.status = "failed"
                    dispatch.failure_reason = "Template de e-mail não encontrado."
                    db.commit()
                    logger.error(f"❌ [EMAIL SCHEDULER] Disparo {dispatch.id} falhou: template não encontrado.")
                    await rabbitmq.publish_event("email_dispatch_updated", {
                        "dispatch_id": dispatch.id,
                        "client_id": dispatch.client_id,
                        "status": "failed",
                        "failure_reason": dispatch.failure_reason
                    })
                    continue

                contacts = dispatch.contacts_list or []
                sent_count = dispatch.total_sent or 0
                fail_count = dispatch.total_failed or 0

                # Itera sobre os contatos que ainda não foram processados (status != sent/failed)
                for c in contacts:
                    if c.get("sent_status") in ("sent", "failed"):
                        continue

                    target_email = (c.get("email") or "").strip().lower()
                    if is_email_blocked(db, dispatch.client_id, target_email):
                        fail_count += 1
                        c["sent_status"] = "failed"
                        c["error"] = "Contato bloqueado na Blacklist de e-mail (descadastrado)"
                        logger.info(f"🚫 [EMAIL SCHEDULER] E-mail {target_email} ignorado (está na blacklist)")
                        continue

                    try:
                        res = await send_single_email(
                            config=config,
                            to_email=c.get("email", ""),
                            subject=template.subject,
                            body_html=template.body_html,
                            recipient_name=c,
                            invite_config=extract_template_invite_config(template)
                        )
                        if res.get("success"):
                            sent_count += 1
                            c["sent_status"] = "sent"
                        else:
                            fail_count += 1
                            c["sent_status"] = "failed"
                            c["error"] = res.get("error", "Erro de envio")
                    except Exception as send_err:
                        fail_count += 1
                        c["sent_status"] = "failed"
                        c["error"] = str(send_err)
                        logger.error(f"❌ [EMAIL SCHEDULER] Erro ao enviar para {c.get('email')}: {send_err}")

                    # Persiste o progresso no banco a cada e-mail para resiliência a restarts
                    dispatch.total_sent = sent_count
                    dispatch.total_failed = fail_count
                    dispatch.contacts_list = contacts
                    db.commit()

                    # Notifica progresso no WebSocket
                    try:
                        await rabbitmq.publish_event("email_dispatch_updated", {
                            "dispatch_id": dispatch.id,
                            "client_id": dispatch.client_id,
                            "status": "processing",
                            "total_sent": sent_count,
                            "total_failed": fail_count
                        })
                    except Exception:
                        pass

                dispatch.total_sent = sent_count
                dispatch.total_failed = fail_count
                dispatch.status = (
                    "completed" if fail_count == 0
                    else ("completed_with_errors" if sent_count > 0 else "failed")
                )
                db.commit()
                logger.info(f"✅ [EMAIL SCHEDULER] Disparo {dispatch.id} concluído: {sent_count} enviados, {fail_count} falhas.")

                await rabbitmq.publish_event("email_dispatch_updated", {
                    "dispatch_id": dispatch.id,
                    "client_id": dispatch.client_id,
                    "status": dispatch.status,
                    "total_sent": sent_count,
                    "total_failed": fail_count
                })

            except Exception as dispatch_err:
                logger.error(f"❌ [EMAIL SCHEDULER] Erro ao processar disparo {dispatch.id}: {dispatch_err}")
                dispatch.status = "failed"
                dispatch.failure_reason = str(dispatch_err)
                db.commit()
                await rabbitmq.publish_event("email_dispatch_updated", {
                    "dispatch_id": dispatch.id,
                    "client_id": dispatch.client_id,
                    "status": "failed",
                    "failure_reason": str(dispatch_err)
                })
    except Exception as e:
        logger.error(f"❌ [EMAIL SCHEDULER] Erro na rotina de e-mails agendados: {e}")
    finally:
        if close_db:
            db.close()
