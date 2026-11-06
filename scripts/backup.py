"""Create an exclusive, checksum-verified archive through the local Compose database."""

import argparse
from datetime import UTC, datetime
from pathlib import Path

from start_api.backup import create_archive, verify_archive


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    parser.add_argument("--verify", type=Path, help="Verify an existing archive against its manifest")
    args = parser.parse_args()
    if args.verify:
        verify_archive(args.verify)
        print("Archive checksum and format verified")
        return
    root = Path(__file__).resolve().parents[1]
    output = args.output or root / ".private/backups" / (
        "start-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ") + ".dump"
    )
    create_archive(output, ["docker", "compose", "-f", str(root / "compose.yaml"), "exec", "-T", "db"])
    print("Verified archive and checksum manifest written:", output)


if __name__ == "__main__":
    main()
