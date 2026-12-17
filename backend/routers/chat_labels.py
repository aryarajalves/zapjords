from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, text
from typing import List, Optional, Tuple, Dict
from pydantic import BaseModel, Field, ConfigDict
from core.deps import get_db, get_current_user
from core.logger import setup_logger
import models
from routers.chat import get_client_id
from services.unified_labels import (
    apply_label_in_configs,
    collect_label_usages,
    count_contacts_by_label,
    is_client_unified,
    label_key,
    rename_label_in_configs,
    replace_label_everywhere,
    unify_client_labels,
)

logger = setup_logger("ChatLabelsRouter")
router = APIRouter()


def _ensure_unified(db: Session, client_id: int):
    """Garante a junção (etiquetas de contato + conversa) na primeira vez que o cliente abre as etiquetas."""
    try:
        if not is_client_unified(db, client_id):
            unify_client_labels(db, client_id)
    except Exception as e:
        db.rollback()
        logger.error(f"❌ Erro ao unificar etiquetas do cliente {client_id}: {e}")

def _move_folder_items(db: Session, client_id: int, source_label_id: int, target_name: str):
    """Ao mover X → Y (X é excluída), Y passa a estar nas pastas de X."""
    target = next(
        (l for l in db.query(models.ChatLabel).filter(models.ChatLabel.client_id == client_id).all()
         if label_key(l.name) == label_key(target_name)),
        None,
    )
    items = db.query(models.LabelFolderItem).filter(models.LabelFolderItem.label_id == source_label_id).all()
    if target:
        current = {
            fid for (fid,) in db.query(models.LabelFolderItem.folder_id).filter(
                models.LabelFolderItem.label_id == target.id
            ).all()
        }
        for item in items:
            if item.folder_id not in current:
                db.add(models.LabelFolderItem(client_id=client_id, folder_id=item.folder_id, label_id=target.id))
                current.add(item.folder_id)
    for item in items:
        db.delete(item)
    db.flush()


class ChatLabelCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=25)
    color: str = Field("#3B82F6", max_length=7)

class ChatLabelOut(BaseModel):
    id: int
    name: str
    color: str
    is_legacy: bool = False
    usage_count: int = 0
    contact_count: int = 0
    used_in: List[dict] = []
    updated_configs: int = 0

    model_config = ConfigDict(from_attributes=True)

def _get_conversation_label_usage(db: Session, client_id: int) -> Tuple[Dict[str, int], Dict[str, str]]:
    """
    Agrega contagem de uso e nomes canônicos das etiquetas nas conversas do cliente
    sem carregar objetos ChatConversation completos em memória.
    """
    usage_counts: Dict[str, int] = {}
    canonical_names: Dict[str, str] = {}
    dialect = db.bind.dialect.name if getattr(db, "bind", None) is not None else ""

    if dialect == "postgresql":
        rows = db.execute(
            text("""
                SELECT TRIM(elem) AS label_name, COUNT(DISTINCT c.id) AS cnt
                FROM chat_conversations c,
                     LATERAL jsonb_array_elements_text(c.labels::jsonb) AS elem
                WHERE c.client_id = :cid
                  AND c.labels IS NOT NULL
                  AND jsonb_typeof(c.labels::jsonb) = 'array'
                  AND TRIM(elem) <> ''
                GROUP BY TRIM(elem)
            """),
            {"cid": client_id}
        ).fetchall()
        for label_name, cnt in rows:
            clean = (label_name or "").strip()
            if not clean:
                continue
            key = clean.lower()
            usage_counts[key] = usage_counts.get(key, 0) + int(cnt or 0)
            if key not in canonical_names:
                canonical_names[key] = clean
    else:
        rows = db.query(models.ChatConversation.labels).filter(
            models.ChatConversation.client_id == client_id,
            models.ChatConversation.labels.isnot(None)
        ).yield_per(500)
        for (labels_val,) in rows:
            if not isinstance(labels_val, list):
                continue
            seen_in_conv = set()
            for label_name in labels_val:
                if not isinstance(label_name, str):
                    continue
                name_clean = label_name.strip()
                if not name_clean:
                    continue
                name_lower = name_clean.lower()
                if name_lower not in seen_in_conv:
                    seen_in_conv.add(name_lower)
                    usage_counts[name_lower] = usage_counts.get(name_lower, 0) + 1
                if name_lower not in canonical_names:
                    canonical_names[name_lower] = name_clean

    return usage_counts, canonical_names


@router.get("/chat/labels")
async def list_chat_labels(
    client_id: int = Depends(get_client_id),
    db: Session = Depends(get_db)
):
    if not client_id:
        raise HTTPException(status_code=400, detail="Client ID não fornecido.")
    _ensure_unified(db, client_id)

    # 1. Obter etiquetas definidas globalmente no banco de dados
    db_labels = db.query(models.ChatLabel).filter(
        models.ChatLabel.client_id == client_id
    ).all()
    
    # Dicionário de deduplicação canônica (chave minúscula -> nome limpo)
    unique_map = {}
    for label in db_labels:
        if label.name and isinstance(label.name, str):
            clean = label.name.strip()
            if clean:
                key = clean.lower()
                if key not in unique_map:
                    unique_map[key] = clean
    
    # 2. Obter etiquetas legadas agregadas sem carregar conversas em memória
    _, canonical_names = _get_conversation_label_usage(db, client_id)
    for key, clean in canonical_names.items():
        if key not in unique_map:
            unique_map[key] = clean
                
    return sorted(list(unique_map.values()), key=lambda x: x.lower())

@router.get("/chat/labels/details", response_model=List[ChatLabelOut])
async def list_chat_labels_details(
    client_id: int = Depends(get_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if not client_id:
        raise HTTPException(status_code=400, detail="Client ID não fornecido.")
    _ensure_unified(db, client_id)

    # 1. Obter etiquetas definidas no banco
    db_labels = db.query(models.ChatLabel).filter(
        models.ChatLabel.client_id == client_id
    ).order_by(models.ChatLabel.created_at.desc(), models.ChatLabel.id.desc()).all()
    
    registered_names = {}
    db_labels_unique = []
    for label in db_labels:
        if not label.name:
            continue
        clean_name = label.name.strip()
        key = clean_name.lower()
        if key not in registered_names:
            registered_names[key] = label
            db_labels_unique.append(label)
    
    # 2. Obter contagem de uso agregada sem carregar conversas em memória
    usage_counts, canonical_names = _get_conversation_label_usage(db, client_id)
    legacy_labels = {}
    for name_lower, name_clean in canonical_names.items():
        if name_lower not in registered_names:
            legacy_labels[name_lower] = {
                "id": 0,  # ID 0 indica que é dinâmico/legacy
                "name": name_clean,
                "color": "#64748B",  # Cor cinza ardósia neutra
                "is_legacy": True,
                "usage_count": usage_counts.get(name_lower, 0)
            }
    
    # Cadastro único: quantos contatos têm a etiqueta e em quais configurações ativas ela aparece
    try:
        contact_counts = count_contacts_by_label(db, client_id)
        usages = collect_label_usages(db, client_id)
    except Exception as e:
        logger.error(f"❌ Erro ao levantar uso das etiquetas do cliente {client_id}: {e}")
        contact_counts, usages = {}, {}

    # Unificar a lista (cadastrados primeiro sem duplicatas, depois os dinâmicos/legacy)
    result = []
    for label in db_labels_unique:
        key = label_key(label.name)
        result.append({
            "id": label.id,
            "name": label.name.strip(),
            "color": label.color,
            "is_legacy": False,
            "usage_count": usage_counts.get(label.name.strip().lower(), 0),
            "contact_count": contact_counts.get(key, 0),
            "used_in": usages.get(key, []),
        })
    for name_lower, legacy in legacy_labels.items():
        key = label_key(legacy["name"])
        legacy["contact_count"] = contact_counts.get(key, 0)
        legacy["used_in"] = usages.get(key, [])
        result.append(legacy)
        
    return result

@router.post("/chat/labels", response_model=ChatLabelOut)
async def create_chat_label(
    payload: ChatLabelCreate,
    client_id: int = Depends(get_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if not client_id:
        raise HTTPException(status_code=400, detail="Client ID não fornecido.")
        
    label_name = payload.name.strip()
    if not label_name:
        raise HTTPException(status_code=400, detail="O nome do marcador não pode ser vazio.")
    if len(label_name) > 25:
        raise HTTPException(status_code=400, detail="O nome do marcador deve ter no máximo 25 caracteres.")
    
    # Verificar se etiqueta já existe com este nome para o cliente (case-insensitive)
    exists = db.query(models.ChatLabel).filter(
        models.ChatLabel.client_id == client_id,
        func.lower(models.ChatLabel.name) == label_name.lower()
    ).first()
    
    if exists:
        raise HTTPException(status_code=400, detail="Já existe um marcador com este nome.")
        
    try:
        db_label = models.ChatLabel(
            client_id=client_id,
            name=label_name,
            color=payload.color.strip()
        )
        db.add(db_label)
        db.commit()
        db.refresh(db_label)
        return db_label
    except Exception as e:
        db.rollback()
        logger.error(f"❌ Erro ao criar marcador: {e}")
        raise HTTPException(status_code=500, detail="Erro interno ao criar marcador.")

@router.put("/chat/labels/{label_id}", response_model=ChatLabelOut)
async def update_chat_label(
    label_id: int,
    payload: ChatLabelCreate,
    client_id: int = Depends(get_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if not client_id:
        raise HTTPException(status_code=400, detail="Client ID não fornecido.")
        
    label_name = payload.name.strip()
    if len(label_name) > 25:
        raise HTTPException(status_code=400, detail="O nome do marcador deve ter no máximo 25 caracteres.")
    
    # 1. Se label_id for 0 (dinâmico/legacy), convertemos em um novo registro salvo no banco
    if label_id == 0:
        # Verificar se já existe cadastrada com este nome (case-insensitive)
        exists = db.query(models.ChatLabel).filter(
            models.ChatLabel.client_id == client_id,
            func.lower(models.ChatLabel.name) == label_name.lower()
        ).first()
        if exists:
            # Se já existe, atualizamos apenas a cor
            exists.color = payload.color.strip()
            db.commit()
            db.refresh(exists)
            return exists
            
        db_label = models.ChatLabel(
            client_id=client_id,
            name=label_name,
            color=payload.color.strip()
        )
        db.add(db_label)
        db.commit()
        db.refresh(db_label)
        return db_label
        
    # 2. Se label_id > 0, atualizamos a etiqueta existente
    db_label = db.query(models.ChatLabel).filter(
        models.ChatLabel.id == label_id,
        models.ChatLabel.client_id == client_id
    ).first()
    
    if not db_label:
        raise HTTPException(status_code=404, detail="Marcador não encontrado.")
        
    # Verificar se novo nome está em uso por outro marcador (case-insensitive)
    duplicate = db.query(models.ChatLabel).filter(
        models.ChatLabel.client_id == client_id,
        func.lower(models.ChatLabel.name) == label_name.lower(),
        models.ChatLabel.id != label_id
    ).first()
    
    if duplicate:
        raise HTTPException(status_code=400, detail="Já existe outro marcador com este nome.")
        
    try:
        old_name = db_label.name
        updated_configs = 0
        if old_name.strip() != label_name:
            # Cadastro único: renomeia nas conversas, nos contatos e nas configurações ativas
            replace_label_everywhere(db, client_id, old_name, label_name)
            updated_configs = rename_label_in_configs(db, client_id, old_name, label_name)
            logger.info(f"🏷️ Etiqueta '{old_name}' renomeada para '{label_name}' em {updated_configs} configuração(ões) (cliente {client_id})")
        db_label.name = label_name
        db_label.color = payload.color.strip()
        db.commit()
        db.refresh(db_label)
        return {
            "id": db_label.id, "name": db_label.name, "color": db_label.color,
            "updated_configs": updated_configs,
        }
    except Exception as e:
        db.rollback()
        logger.error(f"❌ Erro ao atualizar marcador: {e}")
        raise HTTPException(status_code=500, detail="Erro interno ao atualizar marcador.")

@router.delete("/chat/labels/{label_id}")
async def delete_chat_label(
    label_id: int,
    name: Optional[str] = Query(None),
    client_id: int = Depends(get_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if not client_id:
        raise HTTPException(status_code=400, detail="Client ID não fornecido.")
        
    label_name_to_remove = None
    
    if label_id > 0:
        db_label = db.query(models.ChatLabel).filter(
            models.ChatLabel.id == label_id,
            models.ChatLabel.client_id == client_id
        ).first()
        
        if not db_label:
            raise HTTPException(status_code=404, detail="Marcador não encontrado.")
            
        label_name_to_remove = db_label.name
        try:
            db.query(models.LabelFolderItem).filter(models.LabelFolderItem.label_id == db_label.id).delete(synchronize_session=False)
            db.delete(db_label)
            db.commit()
        except Exception as e:
            db.rollback()
            logger.error(f"❌ Erro ao excluir marcador do banco: {e}")
            raise HTTPException(status_code=500, detail="Erro interno ao excluir marcador do banco.")
    else:
        # Exclusão de etiqueta legacy
        if not name:
            raise HTTPException(status_code=400, detail="Nome da etiqueta não fornecido para exclusão legacy.")
        label_name_to_remove = name.strip()
        
    # Cadastro único: limpar a etiqueta de todas as conversas e contatos do cliente
    if label_name_to_remove:
        try:
            replace_label_everywhere(db, client_id, label_name_to_remove, None)
            db.commit()
            return {"status": "ok", "message": f"Marcador '{label_name_to_remove}' removido do banco, das conversas e dos contatos."}
        except Exception as e:
            db.rollback()
            logger.error(f"❌ Erro ao remover marcador das conversas: {e}")
            raise HTTPException(status_code=500, detail="Erro interno ao desvincular marcador das conversas.")
            
    return {"status": "ok", "message": "Nenhuma ação realizada."}

class TransferChatLabelPayload(BaseModel):
    source_label: str = Field(..., min_length=1, max_length=100)
    target_label: str = Field(..., min_length=1, max_length=100)
    action: str = Field("move", description="'move' (substitui) ou 'copy' (adiciona mantendo a origem)")
    update_configs: bool = Field(False, description="Também trocar/adicionar a etiqueta nos lugares onde a origem é usada")

@router.post("/chat/labels/transfer")
async def transfer_chat_label(
    payload: TransferChatLabelPayload,
    client_id: int = Depends(get_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    if not client_id:
        raise HTTPException(status_code=400, detail="Client ID não fornecido.")
        
    source_name = payload.source_label.strip()
    target_name = payload.target_label.strip()
    action = payload.action.strip().lower()
    
    if not source_name or not target_name:
        raise HTTPException(status_code=400, detail="As etiquetas de origem e destino devem ser informadas.")
        
    if label_key(source_name) == label_key(target_name):
        raise HTTPException(status_code=400, detail="A etiqueta de destino deve ser diferente da etiqueta de origem.")
        
    if action not in ["move", "copy"]:
        raise HTTPException(status_code=400, detail="Ação inválida. Utilize 'move' ou 'copy'.")
        
    try:
        # 1. Garantir que a etiqueta de destino exista como ChatLabel (se não existir, cadastrar)
        target_exists = db.query(models.ChatLabel).filter(
            models.ChatLabel.client_id == client_id,
            models.ChatLabel.name.ilike(target_name)
        ).first()
        
        if not target_exists:
            # Pega a cor da origem caso exista
            source_exists = db.query(models.ChatLabel).filter(
                models.ChatLabel.client_id == client_id,
                models.ChatLabel.name.ilike(source_name)
            ).first()
            color = source_exists.color if source_exists else "#3B82F6"
            
            new_label = models.ChatLabel(
                client_id=client_id,
                name=target_name,
                color=color
            )
            db.add(new_label)
            db.flush()
            
        # 2. Conversas e contatos (inclusive contatos sem conversa no chat)
        result = replace_label_everywhere(
            db, client_id, source_name, target_name, keep_old=(action == "copy")
        )
        updated_convos_count = result["conversations"]
        updated_leads_count = result["leads"]

        # 3. Lugares onde a etiqueta é usada (configurações ativas), se o usuário pediu
        updated_configs = 0
        if payload.update_configs:
            updated_configs = apply_label_in_configs(
                db, client_id, source_name, target_name, "copy" if action == "copy" else "rename"
            )

        # 4. Mover: a etiqueta de origem fica sem contatos, então sai do cadastro
        source_deleted = False
        if action == "move":
            source_key = label_key(source_name)
            for lbl in db.query(models.ChatLabel).filter(models.ChatLabel.client_id == client_id).all():
                if label_key(lbl.name) == source_key:
                    # A etiqueta de destino herda as pastas da origem
                    _move_folder_items(db, client_id, lbl.id, target_name)
                    db.delete(lbl)
                    source_deleted = True

        db.commit()
        action_text = "transferidas" if action == "move" else "copiadas"
        logger.info(f"✅ [TRANSFER_LABELS] {updated_convos_count} conversas e {updated_leads_count} contatos tiveram a etiqueta '{source_name}' {action_text} para '{target_name}'; {updated_configs} configuração(ões) atualizada(s) (cliente {client_id})")
        
        return {
            "status": "ok",
            "message": f"Contatos atualizados com sucesso: {updated_leads_count} contatos e {updated_convos_count} conversas afetadas.",
            "updated_conversations": updated_convos_count,
            "updated_leads": updated_leads_count,
            "updated_configs": updated_configs,
            "source_deleted": source_deleted,
            "source_label": source_name,
            "target_label": target_name,
            "action": action
        }
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"❌ Erro ao transferir etiquetas: {e}")
        raise HTTPException(status_code=500, detail=f"Erro interno ao transferir etiquetas: {str(e)}")
