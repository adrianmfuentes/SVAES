from shared.domain.exceptions import ValidationError


class AccountTokenExpired(ValidationError):
    pass
