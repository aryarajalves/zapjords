from sqlalchemy import func

import models
from core.logger import setup_logger
from ..logging import log_node_execution

logger = setup_logger("FunnelEngine.Nodes.SendEmail")


def _digits_only(value: str) -> str:
    return "".join(filter(str.isdigit, str(value or "")))


def _is_valid_email(value: str) -> bool:
    if not value:
        return False
    text = str(value).strip()
    return "@" in text and "." in text.split("@")[-1] and " " not in text


def _extract_email_from_dict(data: dict) -> str:
    if not isinstance(data, dict):
        return ""
    for key in ("email", "contact_email", "customer_email", "buyer_email", "e-mail"):
        val = data.get(key)
        if _is_valid_email(val):
            return str(val).strip().lower()
    return ""


def _resolve_contact_email(db, trigger, contact_phone: str) -> str:
    """Resolve o e-mail do contato em ordem de prioridade: execução, Contatos, CRM."""
    # 1. Dados da própria execução do funil (processed_data)
    email = _extract_email_from_dict(getattr(trigger, "processed_data", None))
    if email:
        return email

    # 2. Lista de contatos do trigger (contacts_list)
    contacts_list = getattr(trigger, "contacts_list", None) or []
    if isinstance(contacts_list, list) and contacts_list:
        first = contacts_list[0]
        if isinstance(first, dict):
            email = _extract_email_from_dict(first)
            if email:
                return email
            meta = first.get("meta")
            if isinstance(meta, dict):
                sender = meta.get("sender")
                email = _extract_email_from_dict(sender)
                if email:
                    return email

    phone_digits = _digits_only(contact_phone or getattr(trigger, "contact_phone", ""))
    if not phone_digits:
        return ""

    suffix = phone_digits[-10:] if len(phone_digits) >= 10 else phone_digits

    # 3. Aba Contatos (WebhookLead)
    try:
        leads = (
            db.query(models.WebhookLead)
            .filter(
                models.WebhookLead.client_id == trigger.client_id,
                models.WebhookLead.email.isnot(None),
                models.WebhookLead.phone.like(f"%{suffix}%"),
            )
            .order_by(models.WebhookLead.id.desc())
            .limit(10)
            .all()
        )
        for lead in leads:
            lead_digits = _digits_only(lead.phone)
            if lead_digits and (lead_digits == phone_digits or (len(lead_digits) >= 10 and lead_digits[-10:] == suffix)):
                if _is_valid_email(lead.email):
                    return lead.email.strip().lower()
    except Exception as lead_err:
        logger.warning(f"SendEmail: erro ao consultar WebhookLead para {phone_digits}: {lead_err}")

    # 4. CRM (SalesDeal)
    try:
        deals = (
            db.query(models.SalesDeal)
            .filter(
                models.SalesDeal.client_id == trigger.client_id,
                models.SalesDeal.contact_email.isnot(None),
                models.SalesDeal.contact_phone.like(f"%{suffix}%"),
            )
            .order_by(models.SalesDeal.id.desc())
            .limit(10)
            .all()
        )
        for deal in deals:
            deal_digits = _digits_only(deal.contact_phone)
            if deal_digits and (deal_digits == phone_digits or (len(deal_digits) >= 10 and deal_digits[-10:] == suffix)):
                if _is_valid_email(deal.contact_email):
                    return deal.contact_email.strip().lower()
    except Exception as deal_err:
        logger.warning(f"SendEmail: erro ao consultar SalesDeal para {phone_digits}: {deal_err}")

    return ""


async def handle_send_email_node(db, trigger, node, contact_phone: str, apply_vars_func=None):
    """
    Nó Enviar E-mail (com verificação de existência e bloqueio).
    Saídas:
      - "sent": e-mail enviado com sucesso
      - "no_email": contato não possui e-mail válido
      - "fail": e-mail bloqueado, template/config ausente ou falha no envio
    """
    current_node_id = node.get("id")
    data = node.get("data", {})
    raw_template_id = data.get("emailTemplateId") or data.get("templateId")

    try:
        template_id = int(raw_template_id) if raw_template_id else None
    except (TypeError, ValueError):
        template_id = None

    contact_email = _resolve_contact_email(db, trigger, contact_phone)
    if not contact_email:
        log_node_execution(
            db,
            trigger,
            current_node_id,
            "completed",
            f"ℹ️ Contato {contact_phone} não possui e-mail cadastrado. Seguindo saída 'Sem e-mail'.",
        )
        return "no_email"

    # Respeita a aba Contatos Bloqueados por e-mail
    is_blocked = (
        db.query(models.BlockedContact.id)
        .filter(
            models.BlockedContact.client_id == trigger.client_id,
            func.lower(models.BlockedContact.email) == contact_email.lower(),
        )
        .first()
    )
    if is_blocked:
        log_node_execution(
            db,
            trigger,
            current_node_id,
            "failed",
            f"🚫 Envio cancelado: e-mail '{contact_email}' está na lista de Contatos Bloqueados.",
        )
        return "fail"

    if not template_id:
        log_node_execution(
            db,
            trigger,
            current_node_id,
            "failed",
            "Envio de e-mail falhou: nenhum template de e-mail selecionado no nó.",
        )
        return "fail"

    email_tpl = (
        db.query(models.EmailTemplate)
        .filter(
            models.EmailTemplate.id == template_id,
            models.EmailTemplate.client_id == trigger.client_id,
            models.EmailTemplate.is_active == True,
        )
        .first()
    )
    if not email_tpl:
        log_node_execution(
            db,
            trigger,
            current_node_id,
            "failed",
            f"Envio de e-mail falhou: template de e-mail #{template_id} não encontrado ou inativo.",
        )
        return "fail"

    email_cfg = (
        db.query(models.EmailConfig)
        .filter(models.EmailConfig.client_id == trigger.client_id)
        .first()
    )
    if not email_cfg:
        log_node_execution(
            db,
            trigger,
            current_node_id,
            "failed",
            "Envio de e-mail falhou: nenhuma configuração de e-mail (SMTP/Brevo) ativa para esta empresa.",
        )
        return "fail"

    subject = email_tpl.subject or ""
    if apply_vars_func and subject:
        try:
            subject = apply_vars_func(subject)
        except Exception as var_err:
            logger.warning(f"SendEmail: falha ao aplicar variáveis no assunto: {var_err}")

    recipient_vars = dict(getattr(trigger, "processed_data", None) or {})
    recipient_vars.setdefault("name", getattr(trigger, "contact_name", None) or contact_email)
    recipient_vars.setdefault("email", contact_email)
    recipient_vars.setdefault("phone", contact_phone or getattr(trigger, "contact_phone", ""))

    log_node_execution(
        db,
        trigger,
        current_node_id,
        "processing",
        f"📧 Enviando template de e-mail '{email_tpl.name}' para {contact_email}...",
    )

    try:
        from services.email_service import send_single_email, extract_template_invite_config

        email_res = await send_single_email(
            config=email_cfg,
            to_email=contact_email,
            subject=subject,
            body_html=email_tpl.body_html,
            recipient_name=recipient_vars,
            invite_config=extract_template_invite_config(email_tpl),
        )
    except Exception as send_err:
        logger.error(
            f"SendEmail: erro inesperado ao enviar template #{email_tpl.id} para {contact_email} "
            f"(trigger={trigger.id}, client_id={trigger.client_id}): {send_err}"
        )
        log_node_execution(
            db,
            trigger,
            current_node_id,
            "failed",
            f"Erro ao enviar e-mail para {contact_email}: {send_err}",
        )
        return "fail"

    if email_res and email_res.get("success"):
        log_node_execution(
            db,
            trigger,
            current_node_id,
            "completed",
            f"✅ E-mail '{email_tpl.name}' enviado para {contact_email} (Assunto: {subject}).",
        )
        logger.info(
            f"SendEmail: template #{email_tpl.id} enviado para {contact_email} "
            f"(trigger={trigger.id}, client_id={trigger.client_id})."
        )
        return "sent"

    err_msg = (email_res or {}).get("error") or "Erro desconhecido ao enviar e-mail."
    log_node_execution(
        db,
        trigger,
        current_node_id,
        "failed",
        f"Falha ao enviar e-mail para {contact_email}: {err_msg}",
    )
    logger.error(
        f"SendEmail: falha ao enviar template #{email_tpl.id} para {contact_email} "
        f"(trigger={trigger.id}, client_id={trigger.client_id}): {err_msg}"
    )
    return "fail"
