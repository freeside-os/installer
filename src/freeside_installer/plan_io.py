"""TOML serialization and deserialization for FreesideInstallation."""

from __future__ import annotations

import os
import tomllib
from pathlib import Path

import tomli_w

from freeside_installer.models import (
    CryptoConfig,
    IdentityConfig,
    FreesideInstallation,
    StorageConfig,
    UserConfig,
)

PLAN_HEADER = (
    "# FREESIDE SYSTEM CONSTRUCT DEPLOYMENT BLUEPRINT\n"
    "# Generated dynamically by freeside-install\n\n"
)


def _plan_to_dict(plan: FreesideInstallation) -> dict:
    """Convert a FreesideInstallation to a plain dict for TOML serialization."""
    return {
        "storage": {
            "efi_partition": plan.storage.efi_partition,
            "root_partition": plan.storage.root_partition,
            "format_efi": plan.storage.format_efi,
            "dedicated_home_partition": plan.storage.dedicated_home_partition,
            "create_btrfs_home_subvolume": plan.storage.create_btrfs_home_subvolume,
        },
        "crypto": {
            "tpm2_enroll": plan.crypto.tpm2_enroll,
        },
        "identity": {
            "profile": plan.identity.profile,
        },
        "user": {
            "username": plan.user.username,
            "password_hash": plan.user.password_hash,
            "home_dir": plan.user.home_dir,
            "shell": plan.user.shell,
        },
    }


def write_plan(plan: FreesideInstallation, path: Path) -> None:
    """Serialize a FreesideInstallation to a TOML file.

    Writes atomically via a temp file + rename to avoid partial writes.
    Prepends the FREESIDE BLUEPRINT header comment.
    """
    toml_bytes = tomli_w.dumps(_plan_to_dict(plan))
    content = PLAN_HEADER + toml_bytes

    tmp_path = path.with_suffix(".toml.tmp")
    fd = os.open(tmp_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
    tmp_path.replace(path)


def read_plan(path: Path) -> FreesideInstallation:
    """Deserialize a TOML file into a validated FreesideInstallation."""
    with open(path, "rb") as f:
        data = tomllib.load(f)

    storage_data = data.get("storage", {})
    crypto_data = data.get("crypto", {})
    identity_data = data.get("identity", {})
    user_data = data.get("user", {})

    plan = FreesideInstallation(
        storage=StorageConfig(
            efi_partition=storage_data.get("efi_partition", ""),
            root_partition=storage_data.get("root_partition", ""),
            format_efi=storage_data.get("format_efi", False),
            dedicated_home_partition=storage_data.get("dedicated_home_partition", ""),
            create_btrfs_home_subvolume=storage_data.get("create_btrfs_home_subvolume", False),
        ),
        crypto=CryptoConfig(
            tpm2_enroll=crypto_data.get("tpm2_enroll", True),
        ),
        identity=IdentityConfig(
            profile=identity_data.get("profile", "desktop"),
        ),
        user=UserConfig(
            username=user_data.get("username", ""),
            password_hash=user_data.get("password_hash", ""),
            home_dir=user_data.get("home_dir", ""),
            shell=user_data.get("shell", "/bin/fish"),
        ),
    )
    plan.validate()
    return plan
