"""词书接口。档案、文件解析和批量更新均在服务端校验。"""
from collections.abc import Callable
from contextlib import contextmanager
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from app.services.wordbook_io import export_words, parse_words
from app.services.wordbooks import Wordbooks


class Word(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    word: str = Field(min_length=1, max_length=150, pattern="[a-zA-Z]")
    phonetic: str = Field("", max_length=200)
    meaning: str = Field("", max_length=2000)
    example: str = Field("", max_length=600)


class EditBook(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=80)
    category: str = Field("", max_length=40)
    cover: Literal["blue","teal","amber","violet","rose"] = "blue"
    unit_size: int = Field(20, ge=1, le=200)
    daily_goal: int = Field(10, ge=1, le=200)
    revision: int = Field(0, ge=0)
    words: list[Word] = Field(min_length=1,max_length=10000)


class Trash(BaseModel):
    trashed: bool


class Attempt(BaseModel):
    entry: int = Field(gt=0)
    correct: bool
    rating: Literal["","again","hard","good","easy"] = ""
    submission_id: str = Field(min_length=1,max_length=120)


@contextmanager
def errors():
    try:
        yield
    except KeyError as exc:
        raise HTTPException(404, "该档案下未找到词书或词条。") from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(403, "当前档案无权限。") from exc


def wordbook_router(vocab, dictionary, atlas, require_profile: Callable):
    router = APIRouter(prefix="/wordbooks", dependencies=[Depends(require_profile)])
    books = Wordbooks(vocab)

    @router.post("/preview")
    def preview(file: UploadFile):
        with errors():
            return parse_words(file.file.read(10 * 1024**2 + 1), file.filename or "words.txt", dictionary, atlas)

    @router.get("")
    def catalog(profile_id: str):
        return books.read(profile_id)

    @router.get("/{book}")
    def get(profile_id: str, book: str):
        with errors():
            return books.read(profile_id, book)

    def save(profile, book, body):
        with errors():
            data = body.model_dump()
            words = data.pop("words")
            return books.save(profile, book, data, words)

    @router.post("")
    def create(profile_id: str, body: EditBook):
        return save(profile_id, "", body)

    @router.put("/{book}")
    def edit(profile_id: str, book: str, body: EditBook):
        return save(profile_id, book, body)

    @router.patch("/{book}")
    def trash(profile_id: str, book: str, body: Trash):
        with errors():
            return books.trash(profile_id, book, body.trashed)

    @router.get("/{book}/export")
    def export(profile_id: str, book: str):
        with errors():
            data = books.read(profile_id,book)
            name = quote(data["title"], safe="")
            return Response(export_words(data["words"]), media_type="text/tab-separated-values",
                            headers={"Content-Disposition": f"attachment; filename*=UTF-8''{name}.tsv"})

    @router.post("/{book}/answer")
    def answer(profile_id: str, book: str, body: Attempt):
        with errors():
            return books.answer(profile_id,book,**body.model_dump())

    return router
