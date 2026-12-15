"""篇章智能完形填空与语法结构填空 REST API 路由模块。"""

from __future__ import annotations

from typing import Any, Callable

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.services.passage_quiz_service import PassageQuizService


class PassageQuizRequest(BaseModel):
    """生成篇章完形/语法填空请求体。"""

    mode: str = Field(default="vocab", pattern=r"^(vocab|grammar)$")
    sentences: list[dict[str, Any]] = Field(..., min_length=1, max_length=250)


def build_quiz_router(
    quiz_service: PassageQuizService,
    require_family_auth: Callable[..., None],
) -> APIRouter:
    """构建 /api/quiz 子路由。"""
    router = APIRouter(prefix="/quiz", tags=["quiz"])

    @router.post("/passage", dependencies=[Depends(require_family_auth)])
    def generate_passage_quiz(body: PassageQuizRequest) -> dict[str, Any]:
        """利用本地 spaCy 与 ECDICT 为篇章生成考纲实词完形或语法虚词填空题。"""
        if not body.sentences:
            raise HTTPException(status_code=400, detail="请提供至少一句英文正文。")
        return quiz_service.generate(body.sentences, mode=body.mode)

    return router
