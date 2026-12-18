import re
from typing import List, Optional, Union, Any
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified
from core.logger import setup_logger
from core.utils import robust_extract_labels
import models

logger = setup_logger("ContactLabelService")


def _clean_phone_digits(phone: str) -> str:
    if not phone:
        return ""
    return re.sub(r"\D", "", str(phone))


def apply_contact_labels_locally(
    db: Session,
    client_id: int,
    phone: str,
    raw_labels: Any,
    contact_name: Optional[str] = None
) -> List[str]:
    """
    Aplica etiquetas diretamente no cadastro do contato (WebhookLead / perfil do lead),
    preservando as etiquetas já existentes (modo append) e respeitando o limite de 25 chars.
    Pelo cadastro único de etiquetas, a sincronia automática (services.unified_labels)
    replica a etiqueta nas conversas do mesmo telefone.
    """
    clean_labels = robust_extract_labels(raw_labels) if raw_labels else []
    if not clean_labels:
        return []

    # Corta cada etiqueta para no máximo 25 caracteres conforme regra de negócio
    truncated_labels = [lbl.strip()[:25] for lbl in clean_labels if lbl and lbl.strip()]
    if not truncated_labels:
        return []

    digits = _clean_phone_digits(phone)
    if not digits or len(digits) < 8:
        logger.warning(f"⚠️ [CONTACT-LABEL] Telefone inválido para aplicar etiquetas de contato: '{phone}'")
        return []

    suffix = digits[-8:]

    try:
        lead = db.query(models.WebhookLead).filter(
            models.WebhookLead.client_id == client_id,
            models.WebhookLead.phone.like(f"%{suffix}")
        ).first()

        if lead:
            existing_tags = [t.strip() for t in (lead.tags or "").split(",") if t.strip()]
            tags_lower = [t.lower() for t in existing_tags]
            added = []
            for tag in truncated_labels:
                if tag.lower() not in tags_lower:
                    existing_tags.append(tag)
                    tags_lower.append(tag.lower())
                    added.append(tag)

            if added:
                lead.tags = ", ".join(existing_tags)
                flag_modified(lead, "tags")
                db.commit()
                logger.info(f"🏷️ [CONTACT-LABEL] Etiquetas do contato {added} adicionadas ao Lead #{lead.id} ({phone})")
            return existing_tags
        else:
            # Se o lead não existir, cria o cadastro com as etiquetas no perfil
            new_lead = models.WebhookLead(
                client_id=client_id,
                phone=digits,
                name=(contact_name or digits).strip()[:100],
                tags=", ".join(truncated_labels)
            )
            db.add(new_lead)
            db.commit()
            db.refresh(new_lead)
            logger.info(f"🏷️ [CONTACT-LABEL] Novo Lead #{new_lead.id} criado com etiquetas do contato {truncated_labels} ({phone})")
            return truncated_labels

    except Exception as e:
        logger.error(f"❌ [CONTACT-LABEL] Erro ao aplicar etiquetas no contato {phone}: {e}")
        db.rollback()
        return []
