"""Auth & RBAC Guard (FR-12): аутентификация по токену и проверка роли."""
from __future__ import annotations

from ..domain.errors import Forbidden, InvalidToken
from ..domain.models import Principal, Role
from ..domain.ports import TokenVerifier


class AuthGuard:
    def __init__(self, verifier: TokenVerifier) -> None:
        self._verifier = verifier

    def authenticate(self, authorization: str | None) -> Principal:
        scheme, _, token = (authorization or "").partition(" ")
        if scheme.lower() != "bearer" or not token:
            raise InvalidToken("missing bearer token")
        return self._verifier.verify(token)

    def require(self, principal: Principal, *allowed: Role) -> Principal:
        if principal.role not in allowed:
            raise Forbidden(f"role {principal.role} is not allowed")
        return principal
