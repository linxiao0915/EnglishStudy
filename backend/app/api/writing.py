"""作文草稿与历史版本 SQLite 持久化子路由模块。"""

from __future__ import annotations

from typing import Any, Callable

from fastapi import APIRouter, Depends

from app.models.schemas import WritingDraftRequest, WritingVersionRequest
from app.services.writing_service import WritingService


def build_writing_router(
    writing_service: WritingService,
    require_family_auth: Callable[..., None],
    require_profile: Callable[[str], dict[str, Any]],
) -> APIRouter:
    """构建 /api/writing 子路由，统一管理草稿自动保存与历史版本快照。"""
    router = APIRouter(prefix="/writing", tags=["writing"])

    @router.get("/draft", dependencies=[Depends(require_family_auth)])
    def get_writing_draft(profile_id: str, prompt_id: str) -> dict[str, Any]:
        """读取指定档案在某作文题下的草稿。"""
        require_profile(profile_id)
        return writing_service.get_draft(profile_id, prompt_id)

    @router.put("/draft", dependencies=[Depends(require_family_auth)])
    def save_writing_draft(body: WritingDraftRequest) -> dict[str, Any]:
        """自动保存作文草稿到 SQLite（纳入停写备份）。"""
        require_profile(body.profile_id)
        return writing_service.save_draft(body.profile_id, body.prompt_id, body.essay_text)

    @router.get("/versions", dependencies=[Depends(require_family_auth)])
    def list_writing_versions(profile_id: str, prompt_id: str) -> list[dict[str, Any]]:
        """读取指定档案在某作文题下的全部历史版本。"""
        require_profile(profile_id)
        return writing_service.list_versions(profile_id, prompt_id)

    @router.post("/versions", dependencies=[Depends(require_family_auth)])
    def save_writing_version(body: WritingVersionRequest) -> dict[str, Any]:
        """保存一个作文历史版本到 SQLite。"""
        require_profile(body.profile_id)
        return writing_service.save_version(
            body.profile_id,
            body.prompt_id,
            body.essay_text,
            word_count=body.word_count,
            issue_count=body.issue_count,
            saved_at_ms=body.saved_at_ms,
        )

    return router
