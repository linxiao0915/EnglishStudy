"""请求与响应 Pydantic 模型定义。

定义档案、课包完成提交、生词收藏、幂等复习提交及录音记录的数据契约。
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


StageName = Literal["kids", "primary", "junior", "senior", "cet4", "cet6", "ielts", "toefl"]
ModuleName = Literal["phonetics", "vocabulary", "grammar", "reading", "listening", "speaking"]


class ProfileCreate(BaseModel):
    """创建学习档案的请求体。"""

    id: str = Field(..., min_length=2, max_length=40, pattern=r"^[a-zA-Z0-9_-]+$")
    name: str = Field(..., min_length=1, max_length=50)
    stage: StageName = "kids"
    allowed_stages: list[StageName] | None = None


class ProfilePermissionsUpdate(BaseModel):
    """更新档案允许访问学段列表的请求体。"""

    allowed_stages: list[StageName] = Field(..., min_length=1)


class ProfilePinVerifyRequest(BaseModel):
    """校验档案家长锁 PIN 码的请求体。"""

    pin: str = Field(..., min_length=4, max_length=12)


class ProfilePinUpdateRequest(BaseModel):
    """设置、修改或清除档案家长锁 PIN 码的请求体（new_pin 为空表示清除）。"""

    current_pin: str = Field(default="", max_length=12)
    new_pin: str = Field(default="", max_length=12)


class ProfileOut(BaseModel):
    """学习档案响应模型。"""

    id: str
    name: str
    stage: str
    allowed_stages: list[str]
    has_pin: bool = False
    created_at: str


class ItemCompletionRequest(BaseModel):
    """单题完成提交请求体（服务端按题累加，不覆盖整课）。"""

    profile_id: str = Field(..., min_length=1)
    event_key: str | None = Field(default=None, min_length=1, max_length=100)
    elapsed_ms: int = Field(default=0, ge=0, le=86400000)
    answer: dict[str, Any] = Field(default_factory=dict)


class VocabCollectRequest(BaseModel):
    """收藏生词请求体（按档案去重并保留多来源句）。"""

    profile_id: str = Field(..., min_length=1)
    word: str = Field(..., min_length=1, max_length=80)
    phonetic: str = Field(default="", max_length=80)
    meaning: str = Field(..., min_length=1, max_length=300)
    lesson_id: str = Field(..., min_length=1, max_length=80)
    item_id: str = Field(..., min_length=1, max_length=80)
    source_sentence: str = Field(default="", max_length=500)


class KnownWordRequest(BaseModel):
    """将单词标记为熟词（不再于阅读中高亮提示）或取消标记的请求体。"""

    profile_id: str = Field(..., min_length=1)
    word: str = Field(..., min_length=1, max_length=80)
    known: bool = True


class FsrsPrefsRequest(BaseModel):
    """FSRS 目标保留率与每日复习上限配置请求体。"""

    profile_id: str = Field(..., min_length=1)
    desired_retention: float = Field(default=0.90, ge=0.70, le=0.97)
    daily_review_limit: int = Field(default=100, ge=1, le=1000)


class MissedWordItem(BaseModel):
    """跨模块错词回流单条请求（听写/口语/阅读/写作错词一键入 FSRS）。"""

    word: str = Field(..., min_length=1, max_length=80)
    phonetic: str = Field(default="", max_length=80)
    meaning: str = Field(default="", max_length=300)
    source_sentence: str = Field(default="", max_length=500)


class MissedWordsRequest(BaseModel):
    """跨模块错词回流请求体。"""

    profile_id: str = Field(..., min_length=1)
    lesson_id: str = Field(default="missed-words", max_length=80)
    items: list[MissedWordItem] = Field(..., min_length=1, max_length=200)


ReviewRating = Literal["forgot", "remembered", "again", "hard", "good", "easy"]


class ReviewSubmitRequest(BaseModel):
    """幂等复习提交请求体（FSRS 四档 again/hard/good/easy，兼容 forgot/remembered）。"""

    submission_id: str = Field(..., min_length=8, max_length=100)
    profile_id: str = Field(..., min_length=1)
    vocab_id: int = Field(..., ge=1)
    rating: ReviewRating


class AuthLoginRequest(BaseModel):
    """局域网模式家庭访问口令登录请求。"""

    passcode: str = Field(..., min_length=1, max_length=128)


class RecordingEvaluateRequest(BaseModel):
    """本地离线口语录音转写与目标句词级比对请求体。"""

    profile_id: str = Field(..., min_length=1)
    expected_text: str = Field(..., min_length=1, max_length=500)


class CustomTextPackRequest(BaseModel):
    """粘贴英文文章一键生成精读与听写课包请求体。"""

    profile_id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1, max_length=120)
    stage: StageName
    text: str = Field(..., min_length=1, max_length=150000)


class VocabTsvImportRequest(BaseModel):
    """批量导入 Anki TSV/CSV 生词本请求体。"""

    profile_id: str = Field(..., min_length=1)
    tsv_text: str = Field(..., min_length=2, max_length=200000)


class AIWritingCoachRequest(BaseModel):
    """本地私密 Ollama 作文润色点评请求体。"""

    essay: str = Field(..., min_length=10, max_length=6000)
    stage_label: str = Field(default="四六级 / 雅思托福", max_length=60)
    model: str | None = None


class AISpeakingPartnerRequest(BaseModel):
    """本地私密 Ollama 口语考官追问陪练请求体。"""

    topic: str = Field(..., min_length=2, max_length=200)
    user_speech: str = Field(..., min_length=2, max_length=1500)
    stage_label: str = Field(default="四六级 / 雅思托福", max_length=60)
    model: str | None = None


class WritingDraftRequest(BaseModel):
    """保存作文草稿到 SQLite 的请求体（按 profile + prompt 幂等覆盖）。"""

    profile_id: str = Field(..., min_length=1)
    prompt_id: str = Field(..., min_length=1, max_length=80)
    essay_text: str = Field(default="", max_length=60000)


class WritingVersionRequest(BaseModel):
    """保存作文历史版本到 SQLite 的请求体。"""

    profile_id: str = Field(..., min_length=1)
    prompt_id: str = Field(..., min_length=1, max_length=80)
    essay_text: str = Field(..., min_length=1, max_length=60000)
    word_count: int = Field(default=0, ge=0, le=100000)
    issue_count: int = Field(default=0, ge=0, le=10000)
    saved_at_ms: int | None = Field(default=None, ge=0)
