from dataclasses import dataclass


@dataclass(frozen=True)
class OAuthProfile:
    subject: str | int
    email: str


def may_adopt_email(email_already_registered: bool) -> bool:
    return not email_already_registered
