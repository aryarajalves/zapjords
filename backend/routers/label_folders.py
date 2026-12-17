"""Pastas de etiquetas (um nível só; uma etiqueta pode estar em várias pastas)."""
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from core.deps import get_current_user, get_db
from core.logger import logger
import models
from routers.chat import get_client_id

router = APIRouter()

MAX_FOLDERS = 200


FOLDER_NAME_MAX = 25


class FolderPayload(BaseModel):
    name: str = Field(..., min_length=1, max_length=FOLDER_NAME_MAX)


class FolderLabelsPayload(BaseModel):
    label_ids: List[int] = Field(default_factory=list, max_length=5000)


class LabelFoldersPayload(BaseModel):
    folder_ids: List[int] = Field(default_factory=list, max_length=MAX_FOLDERS)


class ReorderPayload(BaseModel):
    folder_ids: List[int] = Field(..., max_length=MAX_FOLDERS)


def _require_client(client_id):
    if not client_id:
        raise HTTPException(status_code=400, detail="Client ID não fornecido.")


def _get_folder(db: Session, client_id: int, folder_id: int) -> models.LabelFolder:
    folder = db.query(models.LabelFolder).filter(
        models.LabelFolder.id == folder_id, models.LabelFolder.client_id == client_id
    ).first()
    if not folder:
        raise HTTPException(status_code=404, detail="Pasta não encontrada.")
    return folder


def _valid_label_ids(db: Session, client_id: int, label_ids: List[int]) -> List[int]:
    if not label_ids:
        return []
    rows = db.query(models.ChatLabel.id).filter(
        models.ChatLabel.client_id == client_id, models.ChatLabel.id.in_(set(label_ids))
    ).all()
    return [r[0] for r in rows]


def _check_name(db: Session, client_id: int, name: str, exclude_id: int = None) -> str:
    clean = " ".join(name.split())
    if not clean:
        raise HTTPException(status_code=400, detail="Informe o nome da pasta.")
    q = db.query(models.LabelFolder).filter(
        models.LabelFolder.client_id == client_id, func.lower(models.LabelFolder.name) == clean.lower()
    )
    if exclude_id:
        q = q.filter(models.LabelFolder.id != exclude_id)
    if q.first():
        raise HTTPException(status_code=400, detail="Já existe uma pasta com esse nome.")
    return clean


def list_folders_data(db: Session, client_id: int) -> List[dict]:
    """Pastas do cliente com as etiquetas (ids e nomes) de cada uma."""
    folders = db.query(models.LabelFolder).filter(
        models.LabelFolder.client_id == client_id
    ).order_by(models.LabelFolder.position, models.LabelFolder.id).all()
    items = db.query(models.LabelFolderItem.folder_id, models.ChatLabel.id, models.ChatLabel.name).join(
        models.ChatLabel, models.ChatLabel.id == models.LabelFolderItem.label_id
    ).filter(
        models.LabelFolderItem.client_id == client_id, models.ChatLabel.client_id == client_id
    ).order_by(models.ChatLabel.name).all()
    by_folder = {}
    for folder_id, label_id, label_name in items:
        bucket = by_folder.setdefault(folder_id, {"label_ids": [], "label_names": []})
        bucket["label_ids"].append(label_id)
        bucket["label_names"].append(label_name)
    return [
        {
            "id": f.id,
            "name": f.name,
            "position": f.position,
            "label_ids": by_folder.get(f.id, {}).get("label_ids", []),
            "label_names": by_folder.get(f.id, {}).get("label_names", []),
        }
        for f in folders
    ]


@router.get("/chat/label-folders")
def list_label_folders(
    client_id: int = Depends(get_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    _require_client(client_id)
    return list_folders_data(db, client_id)


@router.post("/chat/label-folders")
def create_label_folder(
    payload: FolderPayload,
    client_id: int = Depends(get_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    _require_client(client_id)
    name = _check_name(db, client_id, payload.name)
    total = db.query(func.count(models.LabelFolder.id)).filter(models.LabelFolder.client_id == client_id).scalar() or 0
    if total >= MAX_FOLDERS:
        raise HTTPException(status_code=400, detail=f"Limite de {MAX_FOLDERS} pastas atingido.")
    folder = models.LabelFolder(client_id=client_id, name=name, position=total)
    db.add(folder)
    db.commit()
    db.refresh(folder)
    logger.info(f"📁 [PASTAS_ETIQUETAS] Pasta '{name}' criada (cliente {client_id})")
    return {"id": folder.id, "name": folder.name, "position": folder.position, "label_ids": [], "label_names": []}


@router.put("/chat/label-folders/reorder")
def reorder_label_folders(
    payload: ReorderPayload,
    client_id: int = Depends(get_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    _require_client(client_id)
    folders = {f.id: f for f in db.query(models.LabelFolder).filter(models.LabelFolder.client_id == client_id).all()}
    for position, folder_id in enumerate(payload.folder_ids):
        if folder_id in folders:
            folders[folder_id].position = position
    db.commit()
    return {"status": "ok"}


@router.put("/chat/label-folders/{folder_id}")
def rename_label_folder(
    folder_id: int,
    payload: FolderPayload,
    client_id: int = Depends(get_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    _require_client(client_id)
    folder = _get_folder(db, client_id, folder_id)
    folder.name = _check_name(db, client_id, payload.name, exclude_id=folder.id)
    db.commit()
    return {"id": folder.id, "name": folder.name}


@router.delete("/chat/label-folders/{folder_id}")
def delete_label_folder(
    folder_id: int,
    client_id: int = Depends(get_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Exclui só a pasta: as etiquetas continuam no cadastro."""
    _require_client(client_id)
    folder = _get_folder(db, client_id, folder_id)
    db.query(models.LabelFolderItem).filter(models.LabelFolderItem.folder_id == folder.id).delete(synchronize_session=False)
    db.delete(folder)
    db.commit()
    logger.info(f"📁 [PASTAS_ETIQUETAS] Pasta '{folder.name}' excluída (cliente {client_id})")
    return {"status": "ok"}


@router.post("/chat/label-folders/{folder_id}/labels")
def add_labels_to_folder(
    folder_id: int,
    payload: FolderLabelsPayload,
    client_id: int = Depends(get_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Adiciona etiquetas à pasta (sem tirá-las de outras pastas)."""
    _require_client(client_id)
    folder = _get_folder(db, client_id, folder_id)
    current = {
        lid for (lid,) in db.query(models.LabelFolderItem.label_id).filter(
            models.LabelFolderItem.folder_id == folder.id
        ).all()
    }
    added = 0
    for label_id in _valid_label_ids(db, client_id, payload.label_ids):
        if label_id not in current:
            db.add(models.LabelFolderItem(client_id=client_id, folder_id=folder.id, label_id=label_id))
            current.add(label_id)
            added += 1
    db.commit()
    return {"status": "ok", "added": added}


@router.delete("/chat/label-folders/{folder_id}/labels/{label_id}")
def remove_label_from_folder(
    folder_id: int,
    label_id: int,
    client_id: int = Depends(get_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    _require_client(client_id)
    folder = _get_folder(db, client_id, folder_id)
    db.query(models.LabelFolderItem).filter(
        models.LabelFolderItem.folder_id == folder.id, models.LabelFolderItem.label_id == label_id
    ).delete(synchronize_session=False)
    db.commit()
    return {"status": "ok"}


@router.put("/chat/labels/{label_id}/folders")
def set_label_folders(
    label_id: int,
    payload: LabelFoldersPayload,
    client_id: int = Depends(get_client_id),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Define em quais pastas a etiqueta fica (substitui a lista atual)."""
    _require_client(client_id)
    if not _valid_label_ids(db, client_id, [label_id]):
        raise HTTPException(status_code=404, detail="Marcador não encontrado.")
    wanted = {
        f.id for f in db.query(models.LabelFolder).filter(
            models.LabelFolder.client_id == client_id, models.LabelFolder.id.in_(set(payload.folder_ids) or {0})
        ).all()
    }
    existing = db.query(models.LabelFolderItem).filter(
        models.LabelFolderItem.client_id == client_id, models.LabelFolderItem.label_id == label_id
    ).all()
    for item in existing:
        if item.folder_id not in wanted:
            db.delete(item)
    have = {item.folder_id for item in existing}
    for folder_id in wanted - have:
        db.add(models.LabelFolderItem(client_id=client_id, folder_id=folder_id, label_id=label_id))
    db.commit()
    return {"status": "ok", "folder_ids": sorted(wanted)}
