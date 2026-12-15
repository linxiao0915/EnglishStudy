"""REST API 路由与家庭口令鉴权模块。

提供档案、课包、按题累加进度、生词收藏与复习、私密录音及系统健康检查接口。
"""

from __future__ import annotations

import hashlib
import hmac
import sqlite3
import tempfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse

from app.config import AppSettings
from app.db.backup import create_full_backup
from app.api.library import library_router
from app.api.wordbooks import wordbook_router
from app.models.schemas import (
    AISpeakingPartnerRequest,
    AIWritingCoachRequest,
    AuthLoginRequest,
    CustomTextPackRequest,
    FsrsPrefsRequest,
    ItemCompletionRequest,
    KnownWordRequest,
    MissedWordsRequest,
    ProfileCreate,
    ProfilePermissionsUpdate,
    ProfilePinUpdateRequest,
    ProfilePinVerifyRequest,
    RecordingEvaluateRequest,
    ReviewSubmitRequest,
    VocabCollectRequest,
    VocabTsvImportRequest,
    WritingDraftRequest,
    WritingVersionRequest,
)
from app.services.ai_service import LocalOllamaAIService
from app.services.asr_service import OfflineASRService
from app.services.audio_utils import slice_audio_segment
from app.services.custom_pack_service import CustomPackService
from app.services.dictionary_service import DictionaryService
from app.services.ebook_import_service import parse_ebook_file
from app.services.lesson_service import LessonConflictError, LessonService
from app.services.profile_service import ProfileService
from app.api.admin import build_admin_router
from app.api.syntax import build_syntax_router
from app.api.quiz import build_quiz_router
from app.api.writing import build_writing_router
from app.services.passage_quiz_service import PassageQuizService
from app.services.recording_service import RecordingService
from app.services.stats_service import StatsService
from app.services.syntax_service import SyntaxService
from app.services.word_atlas_service import WordAtlasService
from app.services.tts_cache_service import TTSCacheService
from app.services.vocab_service import VocabService, normalize_word
from app.services.writing_service import WritingService

AUTH_COOKIE_NAME = "es_family_session"


def _make_token(passcode: str) -> str:
    """根据家庭访问口令生成确定性会话令牌。"""
    return hashlib.sha256(f"english-study::{passcode}".encode("utf-8")).hexdigest()


def build_api_router(
    settings: AppSettings,
    profile_service: ProfileService,
    lesson_service: LessonService,
    vocab_service: VocabService,
    recording_service: RecordingService,
    dictionary_service: DictionaryService,
    stats_service: StatsService,
    asr_service: OfflineASRService,
    custom_pack_service: CustomPackService,
    ai_service: LocalOllamaAIService,
    models_dir: Path,
) -> APIRouter:
    """组装业务 API 路由并绑定领域服务。"""
    router = APIRouter(prefix="/api")

    def require_family_auth(request: Request) -> None:
        """局域网模式且配置了家庭口令时校验访问凭证。"""
        if not settings.lan_mode or not settings.family_passcode:
            return
        expected = _make_token(settings.family_passcode)
        cookie_val = request.cookies.get(AUTH_COOKIE_NAME, "")
        header_pass = request.headers.get("X-Family-Passcode", "")
        ok_cookie = hmac.compare_digest(cookie_val, expected)
        ok_header = bool(header_pass) and hmac.compare_digest(header_pass, settings.family_passcode)
        if not (ok_cookie or ok_header):
            raise HTTPException(status_code=401, detail="Family passcode required.")

    def require_profile(profile_id: str) -> dict[str, Any]:
        """确认目标档案存在，否则返回 404。"""
        profile = profile_service.get_profile(profile_id)
        if not profile:
            raise HTTPException(status_code=404, detail=f"Profile '{profile_id}' not found.")
        return profile

    router.include_router(library_router(custom_pack_service, require_profile),
                          dependencies=[Depends(require_family_auth)])
    atlas = WordAtlasService(settings.root_dir / "content" / "word-atlas", dictionary_service)
    router.include_router(wordbook_router(vocab_service, dictionary_service, atlas, require_profile),
                          dependencies=[Depends(require_family_auth)])
    syntax_service = SyntaxService(vocab_service.db, dictionary_service, models_dir)
    router.include_router(build_syntax_router(syntax_service, ai_service, require_family_auth, require_profile))
    quiz_service = PassageQuizService(syntax_service, dictionary_service)
    router.include_router(build_quiz_router(quiz_service, require_family_auth))
    writing_service = WritingService(vocab_service.db)
    router.include_router(build_writing_router(writing_service, require_family_auth, require_profile))

    @router.get("/word-atlas/image/{image_id}", dependencies=[Depends(require_family_auth)])
    def atlas_image(image_id: str) -> FileResponse:
        path = atlas.image_path(image_id)
        if not path:
            raise HTTPException(status_code=404, detail="Image unavailable")
        return FileResponse(path)

    tts_cache = TTSCacheService(settings.data_dir / "audio_cache", models_dir=models_dir)
    tts_cache.start_background_warmup()
    router.include_router(build_admin_router(settings, tts_cache, require_family_auth))

    @router.get("/health")
    def health() -> dict[str, Any]:
        """系统状态、安全模式、双音色离线 TTS/ASR 与 77 万词 ECDICT 就绪状态查询。"""
        accents = tts_cache.available_offline_accents()
        return {
            "status": "ok",
            "lan_mode": settings.lan_mode,
            "passcode_required": bool(settings.lan_mode and settings.family_passcode),
            "offline_tts_ready": len(accents) > 0,
            "offline_accents": accents,
            "offline_asr_ready": asr_service.is_available(),
            "ecdict_ready": dictionary_service.is_ecdict_ready(),
            "syntax_ready": syntax_service.is_ready(),
        }

    @router.post("/auth/login")
    def auth_login(body: AuthLoginRequest, response: Response) -> dict[str, Any]:
        """校验家庭访问口令并签发 HttpOnly Cookie。"""
        if not settings.lan_mode or not settings.family_passcode:
            return {"authenticated": True}
        if not hmac.compare_digest(body.passcode, settings.family_passcode):
            raise HTTPException(status_code=401, detail="Invalid family passcode.")
        response.set_cookie(
            key=AUTH_COOKIE_NAME,
            value=_make_token(settings.family_passcode),
            httponly=True,
            samesite="lax",
            max_age=60 * 60 * 24 * 30,
        )
        return {"authenticated": True}

    @router.get("/profiles", dependencies=[Depends(require_family_auth)])
    def list_profiles() -> list[dict[str, Any]]:
        """获取全部学习档案。"""
        return profile_service.list_profiles()

    @router.post("/profiles", dependencies=[Depends(require_family_auth)])
    def create_profile(body: ProfileCreate) -> dict[str, Any]:
        """创建新学习档案（含允许学段配置）。"""
        try:
            return profile_service.create_profile(
                body.id, body.name, body.stage, body.allowed_stages
            )
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.patch("/profiles/{profile_id}/permissions", dependencies=[Depends(require_family_auth)])
    def update_profile_permissions(
        profile_id: str, body: ProfilePermissionsUpdate
    ) -> dict[str, Any]:
        """更新指定档案允许访问的学段范围。"""
        try:
            return profile_service.update_allowed_stages(profile_id, body.allowed_stages)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/profiles/{profile_id}/verify-pin", dependencies=[Depends(require_family_auth)])
    def verify_profile_pin(profile_id: str, body: ProfilePinVerifyRequest) -> dict[str, Any]:
        """校验档案家长锁 PIN 码。"""
        try:
            ok = profile_service.verify_pin(profile_id, body.pin)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        if not ok:
            raise HTTPException(status_code=403, detail="PIN 码不正确")
        return {"verified": True}

    @router.put("/profiles/{profile_id}/pin", dependencies=[Depends(require_family_auth)])
    def update_profile_pin(profile_id: str, body: ProfilePinUpdateRequest) -> dict[str, Any]:
        """设置、修改或清除档案家长锁 PIN 码。"""
        try:
            return profile_service.set_pin(profile_id, body.current_pin, body.new_pin)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/learning-path", dependencies=[Depends(require_family_auth)])
    def get_learning_path(profile_id: str) -> dict[str, Any]:
        """返回当前档案按六大能力模块组织的系统学习路径与进度。"""
        profile = require_profile(profile_id)
        return lesson_service.get_learning_path(profile_id, allowed_stages=profile["allowed_stages"])

    @router.get("/lessons", dependencies=[Depends(require_family_auth)])
    def list_lessons(profile_id: str, module: str | None = None) -> list[dict[str, Any]]:
        """仅列出当前档案学段权限（及指定能力模块）允许访问的课包及进度。"""
        profile = require_profile(profile_id)
        return lesson_service.list_lessons(
            profile_id, allowed_stages=profile["allowed_stages"], module=module
        )

    @router.post("/lessons/import", dependencies=[Depends(require_family_auth)])
    def import_lessons() -> list[dict[str, Any]]:
        """触发扫描课包目录并执行带版本保护的导入。"""
        try:
            return lesson_service.import_all_packs()
        except LessonConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.get("/lessons/{lesson_id}", dependencies=[Depends(require_family_auth)])
    def get_lesson(lesson_id: str, profile_id: str) -> dict[str, Any]:
        """获取课包详情与当前档案各题完成状态（越级访问返回 403）。"""
        profile = require_profile(profile_id)
        try:
            detail = lesson_service.get_lesson_detail(
                lesson_id, profile_id, allowed_stages=profile["allowed_stages"]
            )
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        if not detail:
            raise HTTPException(status_code=404, detail=f"Lesson '{lesson_id}' not found.")
        return atlas.enrich(detail)

    @router.post(
        "/lessons/{lesson_id}/items/{item_id}/complete",
        dependencies=[Depends(require_family_auth)],
    )
    def complete_item(
        lesson_id: str, item_id: str, body: ItemCompletionRequest
    ) -> dict[str, Any]:
        """按题提交完成记录（服务端校验学段权限并按题累加）。"""
        profile = require_profile(body.profile_id)
        try:
            return lesson_service.complete_item(
                body.profile_id,
                lesson_id,
                item_id,
                body.answer,
                event_key=body.event_key, elapsed_ms=body.elapsed_ms,
                allowed_stages=profile["allowed_stages"],
            )
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @router.get("/packs/{pack_dir}/{asset_path:path}", dependencies=[Depends(require_family_auth)])
    def get_pack_asset(pack_dir: str, asset_path: str) -> FileResponse:
        """安全读取课包离线音频或 SVG 插图资源。"""
        base = (settings.packs_dir / pack_dir).resolve()
        target = (base / asset_path).resolve()
        if settings.packs_dir.resolve() not in base.parents or base not in target.parents:
            raise HTTPException(status_code=403, detail="Forbidden asset path.")
        if not target.is_file():
            raise HTTPException(status_code=404, detail="Pack asset not found.")
        return FileResponse(path=target)

    @router.get("/audio/segment", dependencies=[Depends(require_family_auth)])
    def get_audio_segment(pack_dir: str, asset_path: str, start_ms: int, end_ms: int) -> Response:
        """按时间轴截取课包原声片段（供真原声跟读波形 AB 对比使用）。"""
        base = (settings.packs_dir / pack_dir).resolve()
        target = (base / asset_path).resolve()
        if settings.packs_dir.resolve() not in base.parents or base not in target.parents:
            raise HTTPException(status_code=403, detail="Forbidden asset path.")
        if not target.is_file():
            raise HTTPException(status_code=404, detail="Pack asset not found.")
        try:
            data, media_type = slice_audio_segment(target, start_ms, end_ms)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return Response(content=data, media_type=media_type)

    @router.get("/tts/speak", dependencies=[Depends(require_family_auth)])
    async def speak_text(text: str, accent: str = "us", engine: str = "auto") -> FileResponse:
        """支持美音/英音及广播音质(auto)/极速响应(fast)切换的离线语音合成与缓存。"""
        try:
            audio_path, media_type = await tts_cache.get_or_synthesize(text, accent=accent, engine=engine)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=503, detail=f"TTS synthesis unavailable: {exc}") from exc
        return FileResponse(path=audio_path, media_type=media_type)

    @router.get("/dictionary/lookup", dependencies=[Depends(require_family_auth)])
    def lookup_dictionary(word: str) -> dict[str, Any]:
        """离线英汉词典即时查词（自动将复数/过去式/分词还原为词根）。"""
        return dictionary_service.lookup(word)

    @router.get("/stats/overview", dependencies=[Depends(require_family_auth)])
    def get_stats_overview(profile_id: str) -> dict[str, Any]:
        """获取指定档案的 90 天打卡热力图、连续天数、FSRS 词卡成熟度与易错词本。"""
        profile = require_profile(profile_id)
        return stats_service.get_overview(profile_id, allowed_stages=profile["allowed_stages"])

    @router.get("/vocab", dependencies=[Depends(require_family_auth)])
    def list_vocab(profile_id: str, due_only: bool = False, with_practice: bool = False) -> list[dict[str, Any]]:
        """列出当前档案生词本或到期复习队列。"""
        require_profile(profile_id)
        return vocab_service.list_vocab(profile_id, due_only=due_only, with_practice=with_practice)

    @router.post("/vocab", dependencies=[Depends(require_family_auth)])
    def collect_vocab(body: VocabCollectRequest) -> dict[str, Any]:
        """收藏生词（校验来源课包学段权限、按档案去重并保留不同课文来源句）。"""
        profile = require_profile(body.profile_id)
        try:
            lesson_service.assert_lesson_access(body.lesson_id, profile["allowed_stages"])
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except KeyError:
            pass
        try:
            return vocab_service.collect_word(
                profile_id=body.profile_id,
                word=body.word,
                phonetic=body.phonetic,
                meaning=body.meaning,
                lesson_id=body.lesson_id,
                item_id=body.item_id,
                source_sentence=body.source_sentence,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/vocab/familiarity", dependencies=[Depends(require_family_auth)])
    def get_familiarity_sets(profile_id: str) -> dict[str, list[str]]:
        """返回当前档案的熟词 / 在学 / 已掌握词集合，供阅读点词熟悉度染色。"""
        require_profile(profile_id)
        return vocab_service.get_familiarity_sets(profile_id)

    @router.post("/vocab/known", dependencies=[Depends(require_family_auth)])
    def set_known_word(body: KnownWordRequest) -> dict[str, Any]:
        """将单词标记为熟词（不再于阅读中高亮）或取消标记。"""
        require_profile(body.profile_id)
        try:
            return vocab_service.set_known_word(body.profile_id, body.word, body.known)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/vocab/fsrs-prefs", dependencies=[Depends(require_family_auth)])
    def get_fsrs_prefs(profile_id: str) -> dict[str, Any]:
        """读取当前档案的 FSRS 目标保留率与每日复习上限。"""
        require_profile(profile_id)
        return vocab_service.get_fsrs_prefs(profile_id)

    @router.put("/vocab/fsrs-prefs", dependencies=[Depends(require_family_auth)])
    def set_fsrs_prefs(body: FsrsPrefsRequest) -> dict[str, Any]:
        """设置当前档案的 FSRS 目标保留率与每日复习上限。"""
        require_profile(body.profile_id)
        try:
            return vocab_service.set_fsrs_prefs(
                body.profile_id, body.desired_retention, body.daily_review_limit
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/vocab/missed", dependencies=[Depends(require_family_auth)])
    def collect_missed_words(body: MissedWordsRequest) -> dict[str, Any]:
        """跨模块错词回流：听写/口语/阅读/写作错词一键汇入 FSRS 复习队列（自动补释义）。"""
        require_profile(body.profile_id)
        collected = 0
        merged = 0
        for item in body.items:
            meaning = item.meaning.strip()
            phonetic = item.phonetic.strip()
            if not meaning:
                hit = dictionary_service.lookup(item.word)
                if not phonetic:
                    phonetic = str(hit.get("phonetic") or "")
                meaning = str(hit.get("meaning") or "（错词回流）")
            res = vocab_service.collect_word(
                profile_id=body.profile_id,
                word=item.word,
                phonetic=phonetic,
                meaning=meaning[:280] or "（错词回流）",
                lesson_id=body.lesson_id,
                item_id=f"missed-{normalize_word(item.word)[:40]}",
                source_sentence=item.source_sentence[:450],
            )
            if res["created"]:
                collected += 1
            else:
                merged += 1
        return {"collected": collected, "merged": merged}

    @router.post("/review/submit", dependencies=[Depends(require_family_auth)])
    def submit_review(body: ReviewSubmitRequest) -> dict[str, Any]:
        """幂等提交一次两档复习评分（forgot / remembered）。"""
        require_profile(body.profile_id)
        try:
            return vocab_service.submit_review(
                submission_id=body.submission_id,
                profile_id=body.profile_id,
                vocab_id=body.vocab_id,
                rating=body.rating,
            )
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @router.get("/recordings", dependencies=[Depends(require_family_auth)])
    def list_recordings(
        profile_id: str, lesson_id: str, item_id: str | None = None
    ) -> list[dict[str, Any]]:
        """列出当前档案在某课包下的录音列表。"""
        require_profile(profile_id)
        return recording_service.list_recordings(profile_id, lesson_id, item_id)

    @router.post("/recordings", dependencies=[Depends(require_family_auth)])
    async def upload_recording(
        profile_id: str = Form(...),
        lesson_id: str = Form(...),
        item_id: str = Form(...),
        duration_ms: int = Form(0),
        audio: UploadFile = File(...),
    ) -> dict[str, Any]:
        """上传并本地私密保存一条跟读录音（校验学段权限）。"""
        profile = require_profile(profile_id)
        try:
            lesson_service.assert_lesson_access(lesson_id, profile["allowed_stages"])
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        data = await audio.read()
        mime_type = audio.content_type or "audio/webm"
        try:
            return recording_service.save_recording(
                profile_id=profile_id,
                lesson_id=lesson_id,
                item_id=item_id,
                mime_type=mime_type,
                content=data,
                duration_ms=duration_ms,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/recordings/{rec_id}/audio", dependencies=[Depends(require_family_auth)])
    def stream_recording(rec_id: str, profile_id: str) -> FileResponse:
        """校验档案归属后流式返回私密录音文件。"""
        require_profile(profile_id)
        try:
            path, mime_type = recording_service.resolve_recording_file(rec_id, profile_id)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except (KeyError, FileNotFoundError) as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return FileResponse(path=path, media_type=mime_type)

    @router.post("/recordings/{rec_id}/evaluate", dependencies=[Depends(require_family_auth)])
    def evaluate_recording(rec_id: str, body: RecordingEvaluateRequest) -> dict[str, Any]:
        """校验档案归属后，调用本地离线 faster-whisper 模型转写录音并与目标句逐词比对。"""
        require_profile(body.profile_id)
        try:
            audio_path, _ = recording_service.resolve_recording_file(rec_id, body.profile_id)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except (KeyError, FileNotFoundError) as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

        try:
            return asr_service.evaluate_audio_file(audio_path, body.expected_text)
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except Exception as exc:
            raise HTTPException(status_code=422, detail=f"离线语音评测解析失败: {exc}") from exc

    @router.delete("/recordings/{rec_id}", dependencies=[Depends(require_family_auth)])
    def delete_recording(rec_id: str, profile_id: str) -> dict[str, Any]:
        """校验档案归属后删除一条录音。"""
        require_profile(profile_id)
        try:
            deleted = recording_service.delete_recording(rec_id, profile_id)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        if not deleted:
            raise HTTPException(status_code=404, detail="Recording not found.")
        return {"deleted": True, "id": rec_id}

    @router.get("/vocab/export-tsv", dependencies=[Depends(require_family_auth)])
    def export_vocab_tsv(profile_id: str) -> PlainTextResponse:
        """导出当前档案生词本为标准 Anki TSV 文件。"""
        require_profile(profile_id)
        content = vocab_service.export_anki_tsv(profile_id)
        return PlainTextResponse(
            content=content,
            media_type="text/tab-separated-values; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="vocab_{profile_id}.tsv"'},
        )

    @router.post("/vocab/import-tsv", dependencies=[Depends(require_family_auth)])
    def import_vocab_tsv(body: VocabTsvImportRequest) -> dict[str, int]:
        """批量导入 Anki TSV/CSV 生词到当前档案 FSRS 队列。"""
        require_profile(body.profile_id)
        return vocab_service.import_anki_tsv(body.profile_id, body.tsv_text)

    @router.post("/custom-packs/text", dependencies=[Depends(require_family_auth)])
    def create_custom_text_pack(body: CustomTextPackRequest) -> dict[str, Any]:
        """从粘贴的英文文章一键创建三阶精读/精听与听写课包。"""
        profile = require_profile(body.profile_id)
        try:
            return custom_pack_service.create_from_text(
                title=body.title,
                stage=body.stage,
                text=body.text,
                allowed_stages=profile["allowed_stages"],
            )
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/custom-packs/audio", dependencies=[Depends(require_family_auth)])
    def create_custom_audio_pack(
        profile_id: str = Form(...),
        title: str = Form(...),
        stage: str = Form(...),
        srt_text: str = Form(""),
        audio: UploadFile = File(...),
    ) -> dict[str, Any]:
        """上传音频（有 SRT 用 SRT，无 SRT 自动由本地 faster-whisper 离线转写）生成精听课包。"""
        profile = require_profile(profile_id)
        try:
            return custom_pack_service.create_from_audio(
                title=title,
                stage=stage,
                audio_filename=audio.filename or "audio.wav",
                audio_bytes=audio.file,
                srt_text=srt_text,
                allowed_stages=profile["allowed_stages"],
            )
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @router.post("/custom-packs/ebook/preview", dependencies=[Depends(require_family_auth)])
    async def preview_ebook(
        profile_id: str = Form(...),
        file: UploadFile = File(...),
    ) -> dict[str, Any]:
        """解析上传的 .epub/.txt/.md 电子书，返回分章预览（不含正文，供选章建课）。"""
        require_profile(profile_id)
        data = await file.read()
        try:
            chapters = parse_ebook_file(file.filename or "ebook", data)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        previews = [
            {"index": c["index"], "title": c["title"], "char_count": c["char_count"], "preview": c["preview"]}
            for c in chapters
        ]
        return {"chapters": previews}

    @router.post("/custom-packs/ebook/import", dependencies=[Depends(require_family_auth)])
    async def import_ebook_chapter(
        profile_id: str = Form(...),
        title: str = Form(...),
        stage: str = Form(...),
        chapter_index: int = Form(...),
        file: UploadFile = File(...),
    ) -> dict[str, Any]:
        """将电子书指定章节一键生成精读/精听与听写课包（复用文章建课管线）。"""
        profile = require_profile(profile_id)
        data = await file.read()
        try:
            chapters = parse_ebook_file(file.filename or "ebook", data)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        target = next((c for c in chapters if c["index"] == chapter_index), None)
        if target is None:
            raise HTTPException(status_code=404, detail=f"章节 {chapter_index} 不存在。")
        try:
            return custom_pack_service.create_from_text(
                title=title,
                stage=stage,
                text=str(target["text"]),
                allowed_stages=profile["allowed_stages"],
            )
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/ai/status", dependencies=[Depends(require_family_auth)])
    def get_ai_status() -> dict[str, Any]:
        """探测本机回环 Ollama 服务是否在线及可用模型。"""
        return ai_service.get_status()

    @router.post("/ai/writing-coach", dependencies=[Depends(require_family_auth)])
    def ai_writing_coach(body: AIWritingCoachRequest) -> dict[str, Any]:
        """调用本机私密 Ollama 模型进行作文评分与高分升格改写。"""
        try:
            return ai_service.coach_writing(body.essay, body.stage_label, body.model)
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @router.post("/ai/speaking-partner", dependencies=[Depends(require_family_auth)])
    def ai_speaking_partner(body: AISpeakingPartnerRequest) -> dict[str, Any]:
        """调用本机私密 Ollama 模型进行口语点评与考官追问。"""
        try:
            return ai_service.speaking_partner(
                body.topic, body.user_speech, body.stage_label, body.model
            )
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    return router
