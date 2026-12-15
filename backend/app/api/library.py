"""自制教材按学段共享，书架与续学记录按档案隔离。"""
from collections.abc import Callable
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from app.services.custom_pack_service import CustomPackService
from app.services.profile_service import utc_now_iso


class Organization(BaseModel):
    favorite: bool | None = None
    trashed: bool | None = None
    folder: str | None = Field(None, max_length=60)


class Bookmark(BaseModel):
    position: int = Field(ge=0, le=10_000_000)
    mode: Literal["read", "listen", "dictation", "shadow", "words", "quiz"]
    session_id: str = Field(min_length=1, max_length=100)


class Line(BaseModel):
    text: str = Field(min_length=1)
    translation: str = ""


class Revision(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    lines: list[Line] = Field(min_length=1)
    revision: str


@contextmanager
def pack_errors():
    try:
        yield
    except PermissionError as exc:
        raise HTTPException(403, "当前档案无权访问该学段") from exc
    except KeyError as exc:
        raise HTTPException(404, "未找到教材") from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


def library_router(packs: CustomPackService, require_profile: Callable) -> APIRouter:
    router = APIRouter(prefix="/library")
    lessons = packs.lesson_service
    db = lessons.db

    def access(lesson_id: str, profile_id: str) -> list[str]:
        stages = require_profile(profile_id)["allowed_stages"]
        if not lesson_id.startswith(("custom-text-", "custom-audio-")):
            raise HTTPException(404, "仅支持自制教材")
        with pack_errors():
            lessons.assert_lesson_access(lesson_id, stages)
        return stages

    @router.get("")
    def catalog(profile_id: str):
        stages = require_profile(profile_id)["allowed_stages"]
        with db.transaction() as conn:
            rows = conn.execute("""
                SELECT l.id, l.stage, l.title, l.content_hash revision, l.item_count,
                       json_array_length(l.payload_json, '$.items[0].sentences') sentence_count,
                       (SELECT count(*) FROM lesson_item_completions c
                        WHERE c.profile_id=? AND c.lesson_id=l.id) done,
                       coalesce(s.folder,'') folder, coalesce(s.favorite,0) favorite,
                       coalesce(s.trashed,0) trashed, coalesce(s.position,0) position,
                       coalesce(s.mode,'') mode, coalesce(s.visits,0) visits,
                       coalesce(s.opened_at,'') opened_at
                FROM lessons l LEFT JOIN textbook_state s ON s.lesson_id=l.id AND s.profile_id=?
                WHERE l.id GLOB 'custom-text-*' OR l.id GLOB 'custom-audio-*'
                ORDER BY favorite DESC, opened_at DESC, l.updated_at DESC, l.id
            """, (profile_id, profile_id)).fetchall()
        result = []
        for row in rows:
            if row["stage"] in stages:
                result.append(dict(row) | {
                    "favorite": bool(row["favorite"]), "trashed": bool(row["trashed"]),
                    "position": min(row["position"], max(0, row["sentence_count"] - 1)),
                    "audio": row["id"].startswith("custom-audio-"),
                })
        return result

    @router.post("/import")
    def import_book(profile_id: str, archive: UploadFile):
        stages = require_profile(profile_id)["allowed_stages"]
        with pack_errors():
            return packs.import_archive(archive.file, stages)

    @router.get("/{lesson_id}/export")
    def export_book(lesson_id: str, stages: list[str] = Depends(access)):
        with NamedTemporaryFile(delete=False, suffix=".zip") as temp:
            path = Path(temp.name)
        try:
            with pack_errors():
                packs.export_pack(lesson_id, stages, path)
            return FileResponse(path, filename=f"{lesson_id}.zip", media_type="application/zip",
                                background=BackgroundTask(path.unlink, missing_ok=True))
        except Exception:
            path.unlink(missing_ok=True)
            raise

    @router.put("/{lesson_id}")
    def edit(lesson_id: str, body: Revision, stages: list[str] = Depends(access)):
        with pack_errors():
            return packs.edit_pack(lesson_id, stages, body.title,
                                   [line.model_dump() for line in body.lines], body.revision)

    @router.patch("/{lesson_id}", dependencies=[Depends(access)])
    def organize(lesson_id: str, profile_id: str, body: Organization):
        with db.transaction() as conn:
            conn.execute("INSERT OR IGNORE INTO textbook_state(profile_id,lesson_id) VALUES (?,?)",
                         (profile_id, lesson_id))
            conn.execute("""UPDATE textbook_state SET favorite=coalesce(?,favorite),
                            trashed=coalesce(?,trashed), folder=coalesce(?,folder)
                            WHERE profile_id=? AND lesson_id=?""",
                         (body.favorite, body.trashed, body.folder.strip() if body.folder is not None else None,
                          profile_id, lesson_id))
        return {"ok": True}

    @router.get("/{lesson_id}/position", dependencies=[Depends(access)])
    def position(lesson_id: str, profile_id: str):
        with db.transaction() as conn:
            row = conn.execute("SELECT mode, position FROM textbook_state WHERE profile_id=? AND lesson_id=?",
                               (profile_id, lesson_id)).fetchone()
        return dict(row) if row else {"mode": "", "position": 0}

    @router.put("/{lesson_id}/position", dependencies=[Depends(access)])
    def bookmark(lesson_id: str, profile_id: str, body: Bookmark):
        with db.transaction() as conn:
            conn.execute("""
                INSERT INTO textbook_state(profile_id,lesson_id,mode,position,session_id,visits,opened_at)
                VALUES (?,?,?,?,?,1,?)
                ON CONFLICT(profile_id,lesson_id) DO UPDATE SET
                    mode=excluded.mode, position=excluded.position, opened_at=excluded.opened_at,
                    visits=visits+(session_id<>excluded.session_id), session_id=excluded.session_id
            """, (profile_id, lesson_id, body.mode, body.position, body.session_id, utc_now_iso()))
        return {"ok": True}

    return router
