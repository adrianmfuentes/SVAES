from shared.domain.enums import UserRole
from shared.domain.exceptions import ValidationError


def ensure_organization_role(role: UserRole) -> None:
    """El rol de plataforma no se concede desde una organización."""
    if role == UserRole.U3:
        raise ValidationError("El rol ADMIN es de plataforma y no se asigna desde una organización")
