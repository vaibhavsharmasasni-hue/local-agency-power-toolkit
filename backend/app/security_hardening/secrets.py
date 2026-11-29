"""
Secrets Management - Kilo Area 4
Provides secure secrets management with encryption and rotation.
"""

import os
import base64
import json
import uuid
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import logging

logger = logging.getLogger(__name__)


@dataclass
class Secret:
    """A secret value with metadata."""
    id: str
    name: str
    value: str
    description: str = ""
    tags: Dict[str, str] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: Optional[datetime] = None
    rotation_interval_days: Optional[int] = None
    last_rotated: Optional[datetime] = None
    version: int = 1

    def is_expired(self) -> bool:
        """Check if secret is expired."""
        if self.expires_at is None:
            return False
        return datetime.now(timezone.utc) > self.expires_at

    def needs_rotation(self) -> bool:
        """Check if secret needs rotation."""
        if self.rotation_interval_days is None:
            return False
        if self.last_rotated is None:
            return True
        return datetime.now(timezone.utc) > self.last_rotated + timedelta(days=self.rotation_interval_days)


class SecretsManager:
    """
    Secure secrets manager with encryption at rest.
    """

    def __init__(
        self,
        master_key: Optional[bytes] = None,
        storage_path: Optional[str] = None,
    ):
        """
        Initialize secrets manager.

        Args:
            master_key: Master encryption key (32 bytes). If None, derived from env.
            storage_path: Path to encrypted storage file.
        """
        self.storage_path = storage_path or os.path.join(
            os.path.dirname(__file__), "..", "..", "data", "secrets.enc"
        )

        # Derive or use master key
        if master_key:
            self._fernet = Fernet(master_key)
        else:
            self._fernet = self._get_or_create_master_key()

        # In-memory cache
        self._secrets: Dict[str, Secret] = {}
        self._loaded = False

    def _get_or_create_master_key(self) -> Fernet:
        """Get master key from environment or generate new."""
        key_env = os.environ.get("SECRETS_MASTER_KEY")
        if key_env:
            try:
                key_bytes = base64.urlsafe_b64decode(key_env)
                return Fernet(key_bytes)
            except Exception:
                pass

        # Generate new key (in production, this should be stored securely)
        key = Fernet.generate_key()
        logger.warning("Generated new master key - set SECRETS_MASTER_KEY env var for persistence")
        return Fernet(key)

    def _derive_key_from_password(self, password: str, salt: bytes = None) -> bytes:
        """Derive encryption key from password."""
        if salt is None:
            salt = os.urandom(16)

        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        return base64.urlsafe_b64encode(kdf.derive(password.encode()))

    def load(self) -> None:
        """Load secrets from encrypted storage."""
        if self._loaded:
            return

        if not os.path.exists(self.storage_path):
            self._loaded = True
            return

        try:
            with open(self.storage_path, "rb") as f:
                encrypted_data = f.read()

            decrypted = self._fernet.decrypt(encrypted_data)
            data = json.loads(decrypted.decode())

            for secret_data in data.get("secrets", []):
                secret = Secret(
                    id=secret_data["id"],
                    name=secret_data["name"],
                    value=secret_data["value"],
                    description=secret_data.get("description", ""),
                    tags=secret_data.get("tags", {}),
                    created_at=datetime.fromisoformat(secret_data["created_at"]),
                    updated_at=datetime.fromisoformat(secret_data["updated_at"]),
                    expires_at=datetime.fromisoformat(secret_data["expires_at"]) if secret_data.get("expires_at") else None,
                    rotation_interval_days=secret_data.get("rotation_interval_days"),
                    last_rotated=datetime.fromisoformat(secret_data["last_rotated"]) if secret_data.get("last_rotated") else None,
                    version=secret_data.get("version", 1),
                )
                self._secrets[secret.id] = secret

            self._loaded = True
            logger.info(f"Loaded {len(self._secrets)} secrets from storage")

        except Exception as e:
            logger.error(f"Failed to load secrets: {e}")
            self._loaded = True

    def save(self) -> None:
        """Save secrets to encrypted storage."""
        if not self._loaded:
            return

        try:
            # Ensure directory exists
            os.makedirs(os.path.dirname(self.storage_path), exist_ok=True)

            data = {
                "version": 1,
                "saved_at": datetime.now(timezone.utc).isoformat(),
                "secrets": [],
            }

            for secret in self._secrets.values():
                data["secrets"].append({
                    "id": secret.id,
                    "name": secret.name,
                    "value": secret.value,
                    "description": secret.description,
                    "tags": secret.tags,
                    "created_at": secret.created_at.isoformat(),
                    "updated_at": secret.updated_at.isoformat(),
                    "expires_at": secret.expires_at.isoformat() if secret.expires_at else None,
                    "rotation_interval_days": secret.rotation_interval_days,
                    "last_rotated": secret.last_rotated.isoformat() if secret.last_rotated else None,
                    "version": secret.version,
                })

            json_data = json.dumps(data).encode()
            encrypted = self._fernet.encrypt(json_data)

            with open(self.storage_path, "wb") as f:
                f.write(encrypted)

            logger.info(f"Saved {len(self._secrets)} secrets to storage")

        except Exception as e:
            logger.error(f"Failed to save secrets: {e}")

    def create_secret(
        self,
        name: str,
        value: str,
        description: str = "",
        tags: Dict[str, str] = None,
        expires_in_days: int = None,
        rotation_interval_days: int = None,
    ) -> Secret:
        """Create a new secret."""
        self.load()

        secret = Secret(
            id=str(uuid.uuid4()),
            name=name,
            value=value,
            description=description,
            tags=tags or {},
            expires_at=datetime.now(timezone.utc) + timedelta(days=expires_in_days) if expires_in_days else None,
            rotation_interval_days=rotation_interval_days,
        )

        self._secrets[secret.id] = secret
        self.save()

        logger.info(f"Created secret: {name} (ID: {secret.id})")
        return secret

    def get_secret(self, name: str) -> Optional[str]:
        """Get secret value by name."""
        self.load()

        for secret in self._secrets.values():
            if secret.name == name:
                if secret.is_expired():
                    logger.warning(f"Secret {name} is expired")
                    return None
                return secret.value

        return None

    def get_secret_by_id(self, secret_id: str) -> Optional[Secret]:
        """Get secret by ID."""
        self.load()
        return self._secrets.get(secret_id)

    def update_secret(self, secret_id: str, value: str = None, **kwargs) -> Optional[Secret]:
        """Update a secret."""
        self.load()

        secret = self._secrets.get(secret_id)
        if not secret:
            return None

        if value is not None:
            secret.value = value
            secret.version += 1
            secret.last_rotated = datetime.now(timezone.utc)

        for key, val in kwargs.items():
            if hasattr(secret, key):
                setattr(secret, key, val)

        secret.updated_at = datetime.now(timezone.utc)
        self.save()

        logger.info(f"Updated secret: {secret.name} (ID: {secret_id})")
        return secret

    def delete_secret(self, secret_id: str) -> bool:
        """Delete a secret."""
        self.load()

        if secret_id in self._secrets:
            name = self._secrets[secret_id].name
            del self._secrets[secret_id]
            self.save()
            logger.info(f"Deleted secret: {name} (ID: {secret_id})")
            return True

        return False

    def list_secrets(
        self,
        include_values: bool = False,
        filter_tags: Dict[str, str] = None,
    ) -> List[Dict[str, Any]]:
        """List all secrets."""
        self.load()

        secrets = []
        for secret in self._secrets.values():
            # Filter by tags
            if filter_tags:
                match = all(secret.tags.get(k) == v for k, v in filter_tags.items())
                if not match:
                    continue

            secret_dict = {
                "id": secret.id,
                "name": secret.name,
                "description": secret.description,
                "tags": secret.tags,
                "created_at": secret.created_at.isoformat(),
                "updated_at": secret.updated_at.isoformat(),
                "expires_at": secret.expires_at.isoformat() if secret.expires_at else None,
                "rotation_interval_days": secret.rotation_interval_days,
                "last_rotated": secret.last_rotated.isoformat() if secret.last_rotated else None,
                "version": secret.version,
                "expired": secret.is_expired(),
                "needs_rotation": secret.needs_rotation(),
            }

            if include_values:
                secret_dict["value"] = secret.value

            secrets.append(secret_dict)

        return secrets

    def rotate_secret(self, secret_id: str, new_value: str = None) -> Optional[Secret]:
        """Rotate a secret (generate new value if not provided)."""
        self.load()

        secret = self._secrets.get(secret_id)
        if not secret:
            return None

        if new_value is None:
            # Generate random secret
            import secrets
            new_value = secrets.token_urlsafe(32)

        secret.value = new_value
        secret.version += 1
        secret.last_rotated = datetime.now(timezone.utc)
        secret.updated_at = datetime.now(timezone.utc)

        self.save()
        logger.info(f"Rotated secret: {secret.name} (ID: {secret_id}, version: {secret.version})")
        return secret

    def get_secrets_needing_rotation(self) -> List[Secret]:
        """Get all secrets that need rotation."""
        self.load()
        return [s for s in self._secrets.values() if s.needs_rotation()]

    def get_expired_secrets(self) -> List[Secret]:
        """Get all expired secrets."""
        self.load()
        return [s for s in self._secrets.values() if s.is_expired()]


# Environment variable integration
class EnvSecretsManager:
    """
    Manages secrets from environment variables with optional encryption.
    """

    def __init__(self, prefix: str = "APP_SECRET_"):
        self.prefix = prefix
        self._cache: Dict[str, str] = {}

    def get(self, name: str, default: str = None) -> Optional[str]:
        """Get secret from environment."""
        env_name = f"{self.prefix}{name.upper()}"
        return os.environ.get(env_name, default)

    def get_required(self, name: str) -> str:
        """Get required secret from environment."""
        value = self.get(name)
        if value is None:
            raise ValueError(f"Required secret not found: {self.prefix}{name.upper()}")
        return value

    def set(self, name: str, value: str) -> None:
        """Set secret in environment (current process only)."""
        env_name = f"{self.prefix}{name.upper()}"
        os.environ[env_name] = value
        self._cache[name] = value

    def load_from_file(self, file_path: str) -> None:
        """Load secrets from .env file."""
        if not os.path.exists(file_path):
            return

        with open(file_path, "r") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, value = line.split("=", 1)
                    if key.startswith(self.prefix):
                        name = key[len(self.prefix):].lower()
                        self._cache[name] = value
                        os.environ[key] = value

    def list_secrets(self) -> List[str]:
        """List all secret names."""
        return [
            key[len(self.prefix):].lower()
            for key in os.environ
            if key.startswith(self.prefix)
        ]


# Global instances
_secrets_manager: Optional[SecretsManager] = None
_env_secrets: Optional[EnvSecretsManager] = None


def get_secrets_manager() -> SecretsManager:
    """Get the global secrets manager."""
    global _secrets_manager
    if _secrets_manager is None:
        _secrets_manager = SecretsManager()
    return _secrets_manager


def get_env_secrets() -> EnvSecretsManager:
    """Get the global environment secrets manager."""
    global _env_secrets
    if _env_secrets is None:
        _env_secrets = EnvSecretsManager()
    return _env_secrets


def set_secrets_manager(manager: SecretsManager) -> None:
    """Set the global secrets manager."""
    global _secrets_manager
    _secrets_manager = manager