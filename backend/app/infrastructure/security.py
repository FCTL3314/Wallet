from app.core.password_policy import validate_password
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)


class BcryptPasswordHasher:
    def hash(self, password: str) -> str:
        return hash_password(password)

    def verify(self, password: str, password_hash: str) -> bool:
        return verify_password(password, password_hash)


class JwtTokenFactory:
    def access_token(self, user_id: int) -> str:
        return create_access_token(user_id)

    def refresh_token(self) -> tuple[str, str]:
        return create_refresh_token()

    def hash_refresh_token(self, raw: str) -> str:
        return hash_refresh_token(raw)


class ConfiguredPasswordPolicy:
    def violations(self, password: str) -> list[str]:
        return validate_password(password)
