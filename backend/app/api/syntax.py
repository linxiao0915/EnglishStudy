"""英语长难句词法/句法精析与个人难句收藏库 REST API 路由模块。"""

from __future__ import annotations

from typing import Any, Callable

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.services.ai_service import LocalOllamaAIService
from app.services.syntax_service import SyntaxService


class SyntaxAnalyzeRequest(BaseModel):
    """输入英文句子或段落执行词法与句法结构精析的请求体。"""

    text: str = Field(..., min_length=2, max_length=8000)


class SaveSentenceRequest(BaseModel):
    """收藏长难句到个人句库的请求体。"""

    profile_id: str = Field(..., min_length=1)
    sentence_text: str = Field(..., min_length=3, max_length=1500)
    pattern_name: str = Field(default="", max_length=80)
    skeleton_text: str = Field(default="", max_length=1000)
    note: str = Field(default="", max_length=600)
    source_title: str = Field(default="", max_length=160)


class AISyntaxExplainRequest(BaseModel):
    """调用本机 Ollama 对单句生成直译/意译/仿写精讲的请求体。"""

    sentence: str = Field(..., min_length=3, max_length=1500)
    skeleton: str = Field(default="", max_length=800)
    pattern: str = Field(default="", max_length=80)
    stage_label: str = Field(default="四六级 / 雅思托福", max_length=60)
    model: str | None = None


def build_syntax_router(
    syntax_service: SyntaxService,
    ai_service: LocalOllamaAIService,
    require_family_auth: Callable[..., None],
    require_profile: Callable[[str], dict[str, Any]],
) -> APIRouter:
    """构建 /api/syntax 子路由。"""
    router = APIRouter(prefix="/syntax", dependencies=[Depends(require_family_auth)])

    @router.post("/analyze")
    def analyze_syntax(body: SyntaxAnalyzeRequest) -> dict[str, Any]:
        """离线执行英文段落分句、词法标注、成分着色、主干提取与句法结构树构建。"""
        try:
            return syntax_service.analyze_text(body.text)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @router.get("/saved")
    def list_saved(profile_id: str) -> list[dict[str, Any]]:
        """获取当前档案收藏的全部长难句列表。"""
        require_profile(profile_id)
        return syntax_service.list_saved_sentences(profile_id)

    @router.post("/saved")
    def save_sentence(body: SaveSentenceRequest) -> dict[str, Any]:
        """保存一条长难句到当前档案收藏库。"""
        require_profile(body.profile_id)
        try:
            return syntax_service.save_sentence(
                profile_id=body.profile_id,
                sentence_text=body.sentence_text,
                pattern_name=body.pattern_name,
                skeleton_text=body.skeleton_text,
                note=body.note,
                source_title=body.source_title,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.delete("/saved/{saved_id}")
    def remove_saved(saved_id: int, profile_id: str) -> dict[str, Any]:
        """删除当前档案收藏的一条长难句。"""
        require_profile(profile_id)
        deleted = syntax_service.delete_saved_sentence(profile_id, saved_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Saved sentence not found.")
        return {"deleted": True, "id": saved_id}

    @router.post("/ai-explain")
    def ai_explain(body: AISyntaxExplainRequest) -> dict[str, Any]:
        """调用本机私密 Ollama 对长难句生成直译、意译与仿写解析。"""
        try:
            return ai_service.explain_syntax_sentence(
                sentence=body.sentence,
                skeleton=body.skeleton,
                pattern=body.pattern,
                stage_label=body.stage_label,
                model=body.model,
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    return router
