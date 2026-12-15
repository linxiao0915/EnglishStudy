"""备份与恢复命令行入口（供 PowerShell 脚本调用，复用后端 backup 模块）。"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT_DIR / "backend"))

from app.config import load_settings  # noqa: E402
from app.db.backup import BackupValidationError, create_full_backup, restore_full_backup  # noqa: E402


def main() -> None:
    """解析 backup / restore 子命令并执行。"""
    parser = argparse.ArgumentParser(description="EnglishStudy backup & restore CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_bak = sub.add_parser("backup", help="Create a full backup zip")
    p_bak.add_argument("--output", default="", help="Optional output zip path")

    p_res = sub.add_parser("restore", help="Validate and restore from a backup zip")
    p_res.add_argument("archive", help="Path to backup zip archive")

    args = parser.parse_args()
    settings = load_settings()

    if args.cmd == "backup":
        if args.output:
            out_zip = Path(args.output).resolve()
        else:
            stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
            out_zip = settings.backups_dir / f"backup_{stamp}.zip"
        result = create_full_backup(
            db_path=settings.db_path,
            recordings_dir=settings.recordings_dir,
            packs_dir=settings.packs_dir,
            output_zip=out_zip,
        )
        print(json.dumps(result, ensure_ascii=False))
        return

    try:
        result = restore_full_backup(
            backup_zip=Path(args.archive).resolve(),
            db_path=settings.db_path,
            recordings_dir=settings.recordings_dir,
            packs_dir=settings.packs_dir,
        )
        print(json.dumps(result, ensure_ascii=False))
    except BackupValidationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
