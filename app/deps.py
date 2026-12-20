import hmac

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import Admin
from app.security import decode_access_token

bearer = HTTPBearer(auto_error=False)


def get_current_admin(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> Admin:
    unauthorized = HTTPException(
        status.HTTP_401_UNAUTHORIZED,
        "Not authenticated",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if creds is None:
        raise unauthorized
    admin_id = decode_access_token(creds.credentials)
    admin = db.get(Admin, admin_id) if admin_id else None
    if admin is None:
        raise unauthorized
    return admin


def verify_bot_key(x_bot_key: str | None = Header(default=None)) -> None:
    """Публичные эндпоинты для бота закрыты общим ключом (заголовок X-Bot-Key)."""
    if not x_bot_key or not hmac.compare_digest(x_bot_key, settings.bot_api_key):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid bot key")
