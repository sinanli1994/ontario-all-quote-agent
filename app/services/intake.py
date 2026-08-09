from datetime import datetime, timezone

from cryptography.fernet import Fernet, InvalidToken

from app.database.repositories import Repository
from app.models.privacy import PrivateProfile, ProfileStatus


class IntakeService:
    def __init__(self, repository: Repository, encryption_key: str):
        try:
            self.fernet = Fernet(encryption_key.encode("ascii"))
        except (ValueError, TypeError) as exc:
            raise RuntimeError("PROFILE_ENCRYPTION_KEY is not a valid Fernet key") from exc
        self.repository = repository

    def save_profile(self, profile: PrivateProfile) -> ProfileStatus:
        serialized = profile.model_dump_json().encode("utf-8")
        ciphertext = self.fernet.encrypt(serialized)
        updated_at = datetime.now(timezone.utc)
        self.repository.save_profile(ciphertext, updated_at)
        return ProfileStatus(configured=True, updated_at=updated_at)

    def status(self) -> ProfileStatus:
        row = self.repository.get_profile_row()
        if row is None:
            return ProfileStatus(configured=False)
        return ProfileStatus(
            configured=True, updated_at=datetime.fromisoformat(row["updated_at"])
        )

    def require_profile(self) -> PrivateProfile:
        row = self.repository.get_profile_row()
        if row is None:
            raise LookupError("private profile is not configured")
        try:
            plaintext = self.fernet.decrypt(row["ciphertext"])
        except InvalidToken as exc:
            raise RuntimeError("private profile cannot be decrypted with the configured key") from exc
        return PrivateProfile.model_validate_json(plaintext)

    def delete_profile(self) -> bool:
        return self.repository.delete_profile()

