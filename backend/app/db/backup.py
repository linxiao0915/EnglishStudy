"""停写/停机一致性备份与校验恢复模块。

设计约束：
1. 必须在服务停写/停机状态下执行，确保 SQLite、recordings 与已安装课包三者原子一致。
2. 备份包内置 manifest.json，记录全部文件的相对路径与 SHA256 校验和。
3. 恢复时先在临时目录完整解包并逐项校验 SHA256 与 SQLite integrity_check；
   任何损坏、缺项或非法路径均直接拒绝，绝不改动现有数据。
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class BackupValidationError(ValueError):
    """备份归档损坏、缺失清单或校验失败时抛出的异常。"""


def sha256_file(path: Path) -> str:
    """计算单个文件的 SHA256 十六进制摘要。"""
    digest = hashlib.sha256()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _collect_tree_files(base_dir: Path, prefix: str) -> list[tuple[str, Path]]:
    """递归收集目录下所有普通文件及其归档内相对路径。"""
    if not base_dir.exists():
        return []
    items: list[tuple[str, Path]] = []
    for path in sorted(base_dir.rglob("*")):
        if path.is_file():
            arc_name = f"{prefix}/{path.relative_to(base_dir).as_posix()}"
            items.append((arc_name, path))
    return items


def create_full_backup(
    db_path: Path,
    recordings_dir: Path,
    packs_dir: Path,
    output_zip: Path,
    only_custom_packs: bool = False,
) -> dict[str, Any]:
    """创建包含数据库、录音目录、课包与 SHA256 清单的备份包（支持轻量仅含自制教材或全量）。"""
    if not db_path.exists():
        raise FileNotFoundError(f"Database file not found: {db_path}")

    output_zip.parent.mkdir(parents=True, exist_ok=True)
    files_to_pack: list[tuple[str, Path]] = [("db/english_study.db", db_path)]
    files_to_pack.extend(_collect_tree_files(recordings_dir, "recordings"))
    if only_custom_packs:
        if packs_dir.exists():
            for child in sorted(packs_dir.iterdir()):
                if child.is_dir() and child.name.startswith("custom-"):
                    files_to_pack.extend(_collect_tree_files(child, f"packs/{child.name}"))
    else:
        files_to_pack.extend(_collect_tree_files(packs_dir, "packs"))

    manifest_files: dict[str, str] = {}
    with zipfile.ZipFile(output_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arc_name, src_path in files_to_pack:
            manifest_files[arc_name] = sha256_file(src_path)
            zf.write(src_path, arcname=arc_name)

        manifest = {
            "format_version": "1",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "files": manifest_files,
        }
        zf.writestr(
            "manifest.json",
            json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"),
        )

    return {
        "backup_path": str(output_zip),
        "file_count": len(manifest_files),
        "created_at": manifest["created_at"],
    }


def _validate_archive_to_staging(backup_zip: Path, staging_dir: Path) -> dict[str, Any]:
    """在临时目录解包并严格校验路径安全、SHA256 与 SQLite 完整性。"""
    if not backup_zip.exists():
        raise BackupValidationError(f"Backup file does not exist: {backup_zip}")

    try:
        with zipfile.ZipFile(backup_zip, "r") as zf:
            names = zf.namelist()
            if "manifest.json" not in names:
                raise BackupValidationError("Backup archive is missing manifest.json.")

            for member in names:
                target = (staging_dir / member).resolve()
                if staging_dir.resolve() not in target.parents and target != staging_dir.resolve():
                    raise BackupValidationError(f"Unsafe archive member path: {member}")
            zf.extractall(staging_dir)
    except zipfile.BadZipFile as exc:
        raise BackupValidationError("Backup archive is not a valid zip file.") from exc

    manifest_path = staging_dir / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        file_hashes: dict[str, str] = manifest["files"]
    except Exception as exc:
        raise BackupValidationError("Invalid manifest.json format.") from exc

    if "db/english_study.db" not in file_hashes:
        raise BackupValidationError("Manifest does not contain db/english_study.db.")

    for rel_path, expected_hash in file_hashes.items():
        extracted = staging_dir / rel_path
        if not extracted.is_file():
            raise BackupValidationError(f"Missing file in archive: {rel_path}")
        actual_hash = sha256_file(extracted)
        if actual_hash != expected_hash:
            raise BackupValidationError(f"Checksum mismatch for {rel_path}.")

    staged_db = staging_dir / "db" / "english_study.db"
    conn = sqlite3.connect(str(staged_db))
    try:
        check_res = conn.execute("PRAGMA integrity_check;").fetchone()
        if not check_res or check_res[0] != "ok":
            raise BackupValidationError("SQLite integrity_check failed on staged backup.")
    except sqlite3.DatabaseError as exc:
        raise BackupValidationError("Corrupted SQLite database in backup.") from exc
    finally:
        conn.close()

    return manifest


def restore_full_backup(
    backup_zip: Path,
    db_path: Path,
    recordings_dir: Path,
    packs_dir: Path,
) -> dict[str, Any]:
    """校验备份包后原子替换目标数据；坏包直接报错且不修改现有数据。"""
    with tempfile.TemporaryDirectory(prefix="es_restore_") as tmp:
        staging = Path(tmp)
        manifest = _validate_archive_to_staging(backup_zip, staging)

        # 清理可能残留的 WAL/SHM 辅助文件，避免与恢复后的主库冲突
        db_path.parent.mkdir(parents=True, exist_ok=True)
        for suffix in ("-wal", "-shm"):
            Path(f"{db_path}{suffix}").unlink(missing_ok=True)

        rollback_dir = db_path.parent / f".rollback_{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
        rollback_dir.mkdir(parents=True, exist_ok=True)
        try:
            if db_path.exists():
                shutil.copy2(db_path, rollback_dir / "english_study.db")
            shutil.copy2(staging / "db" / "english_study.db", db_path)

            if recordings_dir.exists():
                shutil.move(str(recordings_dir), str(rollback_dir / "recordings"))
            staged_rec = staging / "recordings"
            if staged_rec.exists():
                shutil.copytree(staged_rec, recordings_dir)
            else:
                recordings_dir.mkdir(parents=True, exist_ok=True)

            if packs_dir.exists():
                shutil.move(str(packs_dir), str(rollback_dir / "packs"))
            staged_packs = staging / "packs"
            if staged_packs.exists():
                shutil.copytree(staged_packs, packs_dir)
            else:
                packs_dir.mkdir(parents=True, exist_ok=True)
        except Exception:
            # 发生磁盘异常时尽量从回滚目录恢复现场
            if (rollback_dir / "english_study.db").exists():
                shutil.copy2(rollback_dir / "english_study.db", db_path)
            if (rollback_dir / "recordings").exists():
                if recordings_dir.exists():
                    shutil.rmtree(recordings_dir, ignore_errors=True)
                shutil.move(str(rollback_dir / "recordings"), str(recordings_dir))
            if (rollback_dir / "packs").exists():
                if packs_dir.exists():
                    shutil.rmtree(packs_dir, ignore_errors=True)
                shutil.move(str(rollback_dir / "packs"), str(packs_dir))
            raise
        else:
            shutil.rmtree(rollback_dir, ignore_errors=True)

    return {
        "restored_from": str(backup_zip),
        "file_count": len(manifest["files"]),
        "backup_created_at": manifest.get("created_at", ""),
    }
