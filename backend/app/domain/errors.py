class DomainError(Exception):
    code = "domain/error"

    def __init__(self, message: str, detail: str | None = None) -> None:
        self.message = message
        self.detail = detail
        super().__init__(message)


class NotFound(DomainError):
    def __init__(self, resource_type: str = "item", detail: str | None = None) -> None:
        friendly = resource_type.replace("_", " ").capitalize()
        self.resource_type = resource_type
        self.code = f"resource/{resource_type}_not_found"
        super().__init__(f"{friendly} not found", detail)


class Conflict(DomainError):
    code = "resource/conflict"

    def __init__(
        self,
        message: str = "A resource with these details already exists",
        detail: str | None = None,
    ) -> None:
        super().__init__(message, detail)


class RuleViolation(DomainError):
    def __init__(self, code: str, message: str, detail: str | None = None) -> None:
        self.code = code
        super().__init__(message, detail)


class Unauthenticated(DomainError):
    code = "auth/unauthenticated"


class InvalidCredentials(Unauthenticated):
    code = "auth/invalid_credentials"

    def __init__(self, detail: str | None = None) -> None:
        super().__init__("Invalid email or password", detail)


class InvalidToken(Unauthenticated):
    code = "auth/invalid_token"

    def __init__(self, detail: str | None = None) -> None:
        super().__init__("Your session has expired. Please log in again", detail)


class UserNotFound(Unauthenticated):
    code = "auth/user_not_found"

    def __init__(self, detail: str | None = None) -> None:
        super().__init__("Account not found", detail)


class InvalidRefreshToken(Unauthenticated):
    code = "auth/invalid_refresh_token"

    def __init__(self, detail: str | None = None) -> None:
        super().__init__("Invalid or expired refresh token", detail)


class OAuthFailed(DomainError):
    code = "auth/oauth_failed"

    def __init__(self, detail: str | None = None) -> None:
        super().__init__("OAuth authentication failed", detail)


class EmailTaken(DomainError):
    code = "auth/email_taken"

    def __init__(self, detail: str | None = None) -> None:
        super().__init__("This email is already registered", detail)


class WeakPassword(RuleViolation):
    def __init__(self, violations: list[str]) -> None:
        super().__init__(
            code="auth/weak_password",
            message="Password does not meet security requirements",
            detail="; ".join(violations),
        )


class CurrencyMismatch(RuleViolation):
    def __init__(self) -> None:
        super().__init__(
            code="transaction/currency_mismatch",
            message="Transaction currency must match the storage account currency.",
        )


class ExpenseNotAllowed(RuleViolation):
    def __init__(self) -> None:
        super().__init__(
            code="transaction/expense_not_allowed",
            message=(
                "Expense transactions are not supported. "
                "Record balance snapshots instead."
            ),
        )


class ConversionTargetRequired(RuleViolation):
    def __init__(self) -> None:
        super().__init__(
            code="analytics/currency_required",
            message=(
                "Amounts are held in several currencies. Pass convert_to or "
                "currency_id, or set a base currency in your preferences."
            ),
        )


class UnknownCurrency(RuleViolation):
    def __init__(self, code_: str) -> None:
        super().__init__(
            code="validation/invalid_input",
            message=f"Currency '{code_}' is not in your currencies",
        )
