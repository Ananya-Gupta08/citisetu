from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import AuthPrincipal, get_current_principal, require_internal_access
from app.db.session import get_db_session


DBSession = Annotated[AsyncSession, Depends(get_db_session)]
CurrentPrincipal = Annotated[AuthPrincipal, Depends(get_current_principal)]
InternalAccess = Annotated[None, Depends(require_internal_access)]
