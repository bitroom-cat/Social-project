"""In-memory store for connected social accounts with encrypted token storage."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from uuid import uuid4

from pydantic import BaseModel, Field

from social_hub.core.schemas import PlatformId
from social_hub.core.token_vault import TokenVault, get_token_vault


class AccountStatus(str, Enum):
    ACTIVE = "ACTIVE"
    NEEDS_REAUTH = "NEEDS_REAUTH"
    REVOKED = "REVOKED"


class SocialAccount(BaseModel):
    """Internal account record holding encrypted tokens only."""

    account_id: str
    platform: PlatformId
    external_account_id: str
    display_name: str
    status: AccountStatus = AccountStatus.ACTIVE
    encrypted_access_token: str
    encrypted_refresh_token: str | None = None
    expires_at: datetime | None = None
    scopes: list[str] = Field(default_factory=list)
    connected_at: datetime
    updated_at: datetime

    def to_public(self) -> SocialAccountOut:
        """Project to a safe API response schema with all tokens omitted."""
        return SocialAccountOut(
            account_id=self.account_id,
            platform=self.platform,
            external_account_id=self.external_account_id,
            display_name=self.display_name,
            status=self.status,
            expires_at=self.expires_at,
            scopes=list(self.scopes),
            connected_at=self.connected_at,
            updated_at=self.updated_at,
        )


class SocialAccountOut(BaseModel):
    """Public account schema safe to return in API responses (no tokens)."""

    account_id: str
    platform: PlatformId
    external_account_id: str
    display_name: str
    status: AccountStatus
    expires_at: datetime | None = None
    scopes: list[str] = Field(default_factory=list)
    connected_at: datetime
    updated_at: datetime


class AccountStore:
    """In-memory repository for connected social accounts."""

    def __init__(self, vault: TokenVault | None = None) -> None:
        self._vault = vault
        self._accounts: dict[str, SocialAccount] = {}

    def _get_vault(self) -> TokenVault:
        return self._vault if self._vault is not None else get_token_vault()

    def connect_account(
        self,
        *,
        platform: PlatformId,
        external_account_id: str,
        display_name: str,
        access_token: str,
        refresh_token: str | None = None,
        expires_at: datetime | None = None,
        scopes: list[str] | None = None,
        status: AccountStatus = AccountStatus.ACTIVE,
        account_id: str | None = None,
    ) -> SocialAccountOut:
        """Encrypt tokens and store (or update) a connected social account."""
        now = datetime.now(timezone.utc)
        vault = self._get_vault()
        encrypted_access = vault.encrypt(access_token)
        encrypted_refresh = vault.encrypt(refresh_token) if refresh_token else None

        existing_id = account_id
        if existing_id is None:
            for acc in self._accounts.values():
                if acc.platform == platform and acc.external_account_id == external_account_id:
                    existing_id = acc.account_id
                    break

        record_id = existing_id or f"acc_{uuid4().hex[:10]}"
        connected_at = self._accounts[record_id].connected_at if record_id in self._accounts else now

        record = SocialAccount(
            account_id=record_id,
            platform=platform,
            external_account_id=external_account_id,
            display_name=display_name,
            status=status,
            encrypted_access_token=encrypted_access,
            encrypted_refresh_token=encrypted_refresh,
            expires_at=expires_at,
            scopes=list(scopes or []),
            connected_at=connected_at,
            updated_at=now,
        )
        self._accounts[record_id] = record
        return record.to_public()

    def list_accounts(self, platform: PlatformId | None = None) -> list[SocialAccountOut]:
        """Return safe public representations of all connected accounts."""
        records = self._accounts.values()
        if platform is not None:
            records = (r for r in records if r.platform == platform)
        return [r.to_public() for r in records]

    def get_account(self, account_id: str) -> SocialAccount | None:
        """Return the internal record (with encrypted tokens) for service use."""
        return self._accounts.get(account_id)

    def get_account_public(self, account_id: str) -> SocialAccountOut | None:
        """Return the safe public representation for an account."""
        record = self._accounts.get(account_id)
        return record.to_public() if record else None

    def get_decrypted_access_token(self, account_id: str) -> str | None:
        """Decrypt and return the access token for internal publisher use only."""
        record = self._accounts.get(account_id)
        if not record:
            return None
        return self._get_vault().decrypt(record.encrypted_access_token)

    def get_decrypted_refresh_token(self, account_id: str) -> str | None:
        """Decrypt and return the refresh token for internal renewal use only."""
        record = self._accounts.get(account_id)
        if not record or not record.encrypted_refresh_token:
            return None
        return self._get_vault().decrypt(record.encrypted_refresh_token)

    def update_status(self, account_id: str, status: AccountStatus) -> SocialAccountOut | None:
        """Update an account's connection status."""
        record = self._accounts.get(account_id)
        if not record:
            return None
        updated = record.model_copy(
            update={"status": status, "updated_at": datetime.now(timezone.utc)}
        )
        self._accounts[account_id] = updated
        return updated.to_public()

    def delete_account(self, account_id: str) -> bool:
        """Remove a connected account from the store."""
        return self._accounts.pop(account_id, None) is not None

    def clear(self) -> None:
        """Clear all accounts (intended for tests)."""
        self._accounts.clear()


account_store = AccountStore()
