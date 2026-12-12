from __future__ import annotations

from tiddl.core.model import TidalModel


class AuthData(TidalModel):
    token: str | None = None
    refresh_token: str | None = None
    expires_at: int = 0
    user_id: str | None = None
    country_code: str | None = None
    client_id: str | None = None  # stored to use correct credentials on refresh
