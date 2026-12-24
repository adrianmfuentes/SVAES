from uuid import UUID
from dataclasses import dataclass

from features.identity.application.ports.i_totp_authenticator import IQrRenderer, ITotpAuthenticator
from features.identity.application.ports.i_user_repository import IUserRepository
from shared.domain.exceptions import ValidationError


@dataclass
class TotpSetupResult:
    totp_uri: str
    secret: str
    qr_data_url: str


class SetupTotp:
    """Genera el secreto y el QR para activar el 2FA."""

    def __init__(
        self,
        user_repository: IUserRepository,
        *,
        totp_service: ITotpAuthenticator,
        qr_renderer: IQrRenderer,
    ) -> None:
        self._user_repo = user_repository
        self._totp = totp_service
        self._qr = qr_renderer

    async def execute(self, user_id: UUID) -> TotpSetupResult:

        user = await self._user_repo.get_by_id(user_id)
        if not user:
            raise ValidationError("Usuario no encontrado")

        if user.totp_enabled:
            # El 2FA ya está activo: regenerar el secreto aquí lo invalidaría
            # silenciosamente sin exigir ningún código de confirmación, dejando
            # a un atacante con acceso breve al token plantar un secreto propio
            # (ver disable_totp, que sí exige un código válido para desactivar).
            raise ValidationError("El 2FA ya está activado. Desactívalo primero para reconfigurarlo.")

        secret = user.totp_secret or self._totp.generate_secret()
        uri = self._totp.provisioning_uri(secret, user.email)
        qr_data_url = self._qr.render_data_url(uri)

        user.totp_secret = secret
        await self._user_repo.update(user)

        return TotpSetupResult(totp_uri=uri, secret=secret, qr_data_url=qr_data_url)
