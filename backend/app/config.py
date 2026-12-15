"""应用配置模块。

集中管理项目根目录、数据目录、课包目录、监听地址、HTTPS 证书及家庭访问口令配置。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppSettings:
    """应用运行时配置对象。"""

    root_dir: Path
    data_dir: Path
    db_path: Path
    recordings_dir: Path
    backups_dir: Path
    packs_dir: Path
    frontend_dist_dir: Path
    host: str
    port: int
    lan_mode: bool
    family_passcode: str


def load_settings() -> AppSettings:
    """从环境变量加载配置，未设置时使用相对仓库根目录的默认路径。"""
    default_root = Path(__file__).resolve().parents[2]
    root_dir = Path(os.getenv("ENGLISH_STUDY_ROOT", str(default_root))).resolve()
    data_dir = Path(os.getenv("ENGLISH_STUDY_DATA_DIR", str(root_dir / "data"))).resolve()
    packs_dir = Path(os.getenv("ENGLISH_STUDY_PACKS_DIR", str(root_dir / "content" / "packs"))).resolve()
    frontend_dist_dir = Path(
        os.getenv("ENGLISH_STUDY_FRONTEND_DIST", str(root_dir / "frontend" / "dist"))
    ).resolve()

    lan_mode = os.getenv("ENGLISH_STUDY_LAN_MODE", "0") == "1"
    default_host = "0.0.0.0" if lan_mode else "127.0.0.1"
    host = os.getenv("ENGLISH_STUDY_HOST", default_host)
    port = int(os.getenv("ENGLISH_STUDY_PORT", "8000"))
    family_passcode = os.getenv("ENGLISH_STUDY_PASSCODE", "").strip()

    return AppSettings(
        root_dir=root_dir,
        data_dir=data_dir,
        db_path=data_dir / "english_study.db",
        recordings_dir=data_dir / "recordings",
        backups_dir=data_dir / "backups",
        packs_dir=packs_dir,
        frontend_dist_dir=frontend_dist_dir,
        host=host,
        port=port,
        lan_mode=lan_mode,
        family_passcode=family_passcode,
    )
