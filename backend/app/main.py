"""FastAPI 应用装配入口。

负责初始化 SQLite、种子档案、幂等导入课包、挂载 API 与编译后的前端 SPA 静态资源。
注意：绝不将 data/recordings 挂载为公开静态目录。
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import build_api_router
from app.config import AppSettings, load_settings
from app.db.database import Database
from app.services.ai_service import LocalOllamaAIService
from app.services.asr_service import OfflineASRService
from app.services.custom_pack_service import CustomPackService
from app.services.dictionary_service import DictionaryService
from app.services.lesson_service import LessonService
from app.services.profile_service import ProfileService
from app.services.recording_service import RecordingService
from app.services.stats_service import StatsService
from app.services.vocab_service import VocabService


def create_app(custom_settings: AppSettings | None = None) -> FastAPI:
    """创建并装配 FastAPI 应用实例（支持测试注入自定义隔离目录）。"""
    settings = custom_settings or load_settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.recordings_dir.mkdir(parents=True, exist_ok=True)
    settings.backups_dir.mkdir(parents=True, exist_ok=True)

    db = Database(settings.db_path)
    profile_service = ProfileService(db)
    lesson_service = LessonService(db, settings.packs_dir)
    vocab_service = VocabService(db)
    recording_service = RecordingService(db, settings.recordings_dir)
    local_models_dir = settings.data_dir / "models"
    fallback_models_dir = settings.root_dir / "data" / "models"
    models_dir = local_models_dir if local_models_dir.exists() else fallback_models_dir

    dictionary_service = DictionaryService(db, settings.packs_dir, models_dir=models_dir)
    stats_service = StatsService(db)
    asr_service = OfflineASRService(models_dir)
    custom_pack_service = CustomPackService(
        settings.packs_dir, lesson_service, dictionary_service, asr_service
    )
    ai_service = LocalOllamaAIService()

    profile_service.ensure_default_profiles()
    lesson_service.import_all_packs()
    dictionary_service.ensure_indexed()

    app = FastAPI(title="EnglishStudy Local Platform", version="1.0.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(
        build_api_router(
            settings=settings,
            profile_service=profile_service,
            lesson_service=lesson_service,
            vocab_service=vocab_service,
            recording_service=recording_service,
            dictionary_service=dictionary_service,
            stats_service=stats_service,
            asr_service=asr_service,
            custom_pack_service=custom_pack_service,
            ai_service=ai_service,
            models_dir=models_dir,
        )
    )

    # 托管编译后的前端 SPA（单端口运行，避免局域网多端口跨域问题）
    dist_dir = settings.frontend_dist_dir
    if dist_dir.exists() and (dist_dir / "index.html").exists():
        assets_dir = dist_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

        @app.get("/{full_path:path}")
        def serve_spa(full_path: str) -> FileResponse:
            """回退返回 index.html 以支持前端路由。"""
            candidate = (dist_dir / full_path).resolve()
            if full_path and dist_dir.resolve() in candidate.parents and candidate.is_file():
                return FileResponse(path=candidate)
            return FileResponse(path=dist_dir / "index.html")

    return app


app = create_app()
