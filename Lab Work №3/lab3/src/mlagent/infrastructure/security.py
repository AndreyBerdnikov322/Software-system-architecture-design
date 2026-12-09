"""Проверка JWT от корпоративного OIDC-провайдера (RS256). Собственных паролей нет (WN-03)."""
from __future__ import annotations

import jwt

from ..domain.errors import InvalidToken
from ..domain.models import Principal, Role


class JwtTokenVerifier:
    def __init__(self, public_key: str, issuer: str, audience: str) -> None:
        self._key = public_key
        self._issuer = issuer
        self._audience = audience

    def verify(self, token: str) -> Principal:
        try:
            claims = jwt.decode(token, self._key, algorithms=["RS256"], issuer=self._issuer,
                                audience=self._audience, options={"require": ["exp", "sub"]})
            return Principal(subject=claims["sub"], role=Role(claims["role"]))
        except (jwt.PyJWTError, KeyError, ValueError) as exc:
            raise InvalidToken("invalid or expired token") from exc
