from dataclasses import dataclass
from functools import lru_cache
from typing import Any
from uuid import UUID

import jwt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient

from app.core.config import Settings, get_settings

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(slots=True)
class AuthPrincipal:
    user_id: UUID
    claims: dict[str, Any]
    auth_method: str


class TokenVerifier:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._jwk_client: PyJWKClient | None = None

    @property
    def jwk_client(self) -> PyJWKClient:
        if self._jwk_client is None:
            if not self.settings.supabase_jwks_url:
                raise RuntimeError("Supabase JWKS URL is not configured.")
            self._jwk_client = PyJWKClient(self.settings.supabase_jwks_url)
        return self._jwk_client

    def verify(self, token: str) -> dict[str, Any]:
        decode_kwargs: dict[str, Any] = {
            "algorithms": ["HS256", "RS256"],
            "options": {"verify_aud": bool(self.settings.supabase_jwt_audience)},
        }
        if self.settings.supabase_jwt_audience:
            decode_kwargs["audience"] = self.settings.supabase_jwt_audience

        if self.settings.supabase_jwt_secret:
            return jwt.decode(token, self.settings.supabase_jwt_secret, **decode_kwargs)

        signing_key = self.jwk_client.get_signing_key_from_jwt(token)
        return jwt.decode(token, signing_key.key, **decode_kwargs)


@lru_cache
def get_token_verifier() -> TokenVerifier:
    return TokenVerifier(get_settings())


async def get_current_principal(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    x_debug_user_id: str | None = Header(default=None, alias="X-Debug-User-Id"),
    x_debug_user_email: str | None = Header(default=None, alias="X-Debug-User-Email"),
    x_debug_full_name: str | None = Header(default=None, alias="X-Debug-Full-Name"),
    x_debug_phone: str | None = Header(default=None, alias="X-Debug-Phone"),
    x_debug_city_id: str | None = Header(default=None, alias="X-Debug-City-Id"),
    x_debug_society_id: str | None = Header(default=None, alias="X-Debug-Society-Id"),
    x_debug_primary_role: str | None = Header(default=None, alias="X-Debug-Primary-Role"),
) -> AuthPrincipal:
    settings = get_settings()

    if settings.auth_bypass_enabled and x_debug_user_id:
        try:
            claims: dict[str, Any] = {"sub": x_debug_user_id}
            if x_debug_user_email:
                claims["email"] = x_debug_user_email
            user_metadata: dict[str, Any] = {}
            if x_debug_full_name:
                user_metadata["full_name"] = x_debug_full_name
            if x_debug_phone:
                user_metadata["phone"] = x_debug_phone
            if x_debug_city_id:
                user_metadata["city_id"] = x_debug_city_id
            if x_debug_society_id:
                user_metadata["society_id"] = x_debug_society_id
            if user_metadata:
                claims["user_metadata"] = user_metadata
            if x_debug_primary_role:
                claims["app_metadata"] = {
                    "primary_role": x_debug_primary_role,
                    "roles": [x_debug_primary_role],
                }
            return AuthPrincipal(
                user_id=UUID(x_debug_user_id),
                claims=claims,
                auth_method="debug-header",
            )
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid X-Debug-User-Id header.") from exc

    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token.")
    if not settings.supabase_jwt_secret and not settings.supabase_jwks_url:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Token verification is not configured.")

    try:
        claims = get_token_verifier().verify(credentials.credentials)
        subject = claims.get("sub")
        if not subject:
            raise ValueError("Missing token subject.")
        return AuthPrincipal(
            user_id=UUID(subject),
            claims=claims,
            auth_method="bearer",
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid bearer token.",
        ) from exc


async def require_internal_access(x_internal_token: str | None = Header(default=None, alias="X-Internal-Token")) -> None:
    settings = get_settings()
    if not settings.internal_api_token:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal API token is not configured.")
    if x_internal_token != settings.internal_api_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid internal API token.")
