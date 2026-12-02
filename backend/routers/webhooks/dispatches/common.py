import uuid
from fastapi import HTTPException
from database import SessionLocal

META_CATEGORY_PRICES_BRL = {
    "marketing":      0.35,
    "utility":        0.07,
    "service":        0.00,
    "authentication": 0.15,
}


def get_db():
    """Fornece uma sessão do banco de dados por requisição."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def parse_integration_uuid(integration_id: str, detail: str = "Invalid UUID") -> uuid.UUID:
    """Converte string de integration_id para UUID ou lança HTTPException 400."""
    try:
        return uuid.UUID(integration_id)
    except ValueError:
        raise HTTPException(status_code=400, detail=detail)
