"""Verified PostgreSQL archives. Credentials stay in the caller's execution environment."""

import hashlib
import json
import os
import subprocess
import tempfile
from datetime import UTC, datetime
from pathlib import Path


def verify_archive(path):
    path = Path(path)
    manifest = json.loads(path.with_suffix(path.suffix + ".json").read_text())
    with path.open("rb") as archive:
        if archive.read(5) != b"PGDMP":
            raise ValueError("Not a PostgreSQL custom-format archive")
        archive.seek(0)
        digest = hashlib.file_digest(archive, "sha256").hexdigest()
    if (
        manifest.get("format_version") != 1
        or manifest.get("sha256") != digest
        or manifest.get("bytes") != path.stat().st_size
    ):
        raise ValueError("Backup size or checksum does not match its manifest")
    return manifest


def create_archive(path, command_prefix, database="start", user="start_owner", snapshot=None):
    """command_prefix is a trusted argv prefix such as docker compose exec -T db."""
    path = Path(path)
    manifest_path = path.with_suffix(path.suffix + ".json")
    if path.exists() or manifest_path.exists():
        raise FileExistsError("Backup or manifest already exists; no file was replaced")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".backup-", suffix=".partial", dir=path.parent)
    published = False
    manifest_created = False
    try:
        with os.fdopen(descriptor, "wb") as output:
            args = [*command_prefix, "pg_dump", "-U", user, "-d", database, "--format=custom"]
            if snapshot is not None:
                args += ["--snapshot", snapshot]
            result = subprocess.run(args, stdout=output, stderr=subprocess.PIPE, timeout=300)
            output.flush()
            os.fsync(output.fileno())
        if result.returncode:
            raise RuntimeError("pg_dump failed; no backup was published")
        with Path(temporary).open("rb") as archive:
            if archive.read(5) != b"PGDMP":
                raise ValueError("pg_dump did not produce a custom-format archive")
            archive.seek(0)
            digest = hashlib.file_digest(archive, "sha256").hexdigest()
            archive.seek(0)
            result = subprocess.run(
                [*command_prefix, "pg_restore", "--list"],
                stdin=archive,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                timeout=300,
            )
        if result.returncode:
            raise RuntimeError("Archive listing failed; no backup was published")
        manifest = {
            "format_version": 1,
            "created_at": datetime.now(UTC).isoformat(),
            "bytes": Path(temporary).stat().st_size,
            "sha256": digest,
            "archive_listing": "passed",
        }
        # Exclusive hard-link publication prevents replacement on Windows and Linux.
        os.link(temporary, path)
        published = True
        fd = os.open(manifest_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        manifest_created = True
        with os.fdopen(fd, "w") as output:
            output.write(json.dumps(manifest, indent=2) + "\n")
            output.flush()
            os.fsync(output.fileno())
        verify_archive(path)
        return manifest
    except Exception:
        if published:
            path.unlink(missing_ok=True)
        if manifest_created:
            manifest_path.unlink(missing_ok=True)
        raise
    finally:
        Path(temporary).unlink(missing_ok=True)
