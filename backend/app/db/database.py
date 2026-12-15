"""SQLite 数据库连接与表结构初始化模块。

负责建表、外键约束开启及事务上下文管理。
"""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS profiles (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    stage TEXT NOT NULL,
    allowed_stages TEXT NOT NULL DEFAULT '',
    pin_hash TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lessons (
    id TEXT PRIMARY KEY,
    version TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    title TEXT NOT NULL,
    subtitle TEXT NOT NULL DEFAULT '',
    book TEXT NOT NULL DEFAULT '',
    stage TEXT NOT NULL,
    module TEXT NOT NULL DEFAULT 'listening',
    unit_order INTEGER NOT NULL DEFAULT 1,
    item_count INTEGER NOT NULL DEFAULT 0,
    file_mtime_ns INTEGER NOT NULL DEFAULT 0,
    file_size INTEGER NOT NULL DEFAULT 0,
    pack_dir TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS textbook_state (
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    lesson_id TEXT NOT NULL REFERENCES lessons(id) ON DELETE CASCADE,
    favorite INTEGER NOT NULL DEFAULT 0,
    trashed INTEGER NOT NULL DEFAULT 0,
    folder TEXT NOT NULL DEFAULT '',
    mode TEXT NOT NULL DEFAULT '',
    position INTEGER NOT NULL DEFAULT 0,
    session_id TEXT NOT NULL DEFAULT '',
    visits INTEGER NOT NULL DEFAULT 0,
    opened_at TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (profile_id, lesson_id)
);

CREATE TABLE IF NOT EXISTS lesson_item_completions (
    profile_id TEXT NOT NULL,
    lesson_id TEXT NOT NULL,
    lesson_version TEXT NOT NULL,
    item_id TEXT NOT NULL,
    answer_json TEXT NOT NULL,
    completed_at TEXT NOT NULL,
    PRIMARY KEY (profile_id, lesson_id, item_id),
    FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE CASCADE,
    FOREIGN KEY (lesson_id) REFERENCES lessons(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS learning_events (
    id INTEGER PRIMARY KEY,
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    lesson_id TEXT NOT NULL,
    lesson_version TEXT NOT NULL,
    item_id TEXT NOT NULL,
    answer_json TEXT NOT NULL,
    completed_at TEXT NOT NULL,
    elapsed_ms INTEGER NOT NULL DEFAULT 0,
    event_key TEXT,
    UNIQUE (profile_id, event_key)
);
CREATE INDEX IF NOT EXISTS learning_by_day ON learning_events(profile_id, completed_at);
CREATE TABLE IF NOT EXISTS study_migrations (name TEXT PRIMARY KEY);

CREATE TABLE IF NOT EXISTS vocab_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id TEXT NOT NULL,
    word TEXT NOT NULL,
    normalized_word TEXT NOT NULL,
    phonetic TEXT NOT NULL DEFAULT '',
    interval_days INTEGER NOT NULL DEFAULT 0,
    step_index INTEGER NOT NULL DEFAULT 0,
    fsrs_state_json TEXT NOT NULL DEFAULT '',
    next_review_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (profile_id, normalized_word),
    FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS vocab_sources (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    vocab_id INTEGER NOT NULL,
    lesson_id TEXT NOT NULL,
    item_id TEXT NOT NULL,
    meaning TEXT NOT NULL,
    source_sentence TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    UNIQUE (vocab_id, lesson_id, item_id),
    FOREIGN KEY (vocab_id) REFERENCES vocab_items(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS review_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    submission_id TEXT NOT NULL UNIQUE,
    profile_id TEXT NOT NULL,
    vocab_id INTEGER NOT NULL,
    rating TEXT NOT NULL,
    algorithm_version TEXT NOT NULL,
    prev_interval_days INTEGER NOT NULL,
    next_interval_days INTEGER NOT NULL,
    reviewed_at TEXT NOT NULL,
    FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE CASCADE,
    FOREIGN KEY (vocab_id) REFERENCES vocab_items(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS wordbooks (
    id TEXT PRIMARY KEY,
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    cover TEXT NOT NULL,
    unit_size INTEGER NOT NULL,
    daily_goal INTEGER NOT NULL,
    revision INTEGER NOT NULL DEFAULT 1,
    trashed INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS wordbook_owner ON wordbooks(profile_id, updated_at);
CREATE TABLE IF NOT EXISTS wordbook_entries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id TEXT NOT NULL REFERENCES wordbooks(id) ON DELETE CASCADE,
    normalized_word TEXT NOT NULL,
    word TEXT NOT NULL,
    phonetic TEXT NOT NULL,
    meaning TEXT NOT NULL,
    example TEXT NOT NULL,
    ordinal INTEGER NOT NULL,
    learned_at TEXT,
    wrong INTEGER NOT NULL DEFAULT 0,
    UNIQUE(book_id, normalized_word)
);
CREATE TABLE IF NOT EXISTS wordbook_attempts (
    submission_id TEXT PRIMARY KEY,
    entry_id INTEGER NOT NULL REFERENCES wordbook_entries(id) ON DELETE CASCADE,
    correct INTEGER NOT NULL,
    rating TEXT NOT NULL,
    answered_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS recordings (
    id TEXT PRIMARY KEY,
    profile_id TEXT NOT NULL,
    lesson_id TEXT NOT NULL,
    item_id TEXT NOT NULL,
    file_path TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    duration_ms INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (profile_id) REFERENCES profiles(id) ON DELETE CASCADE,
    FOREIGN KEY (lesson_id) REFERENCES lessons(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_vocab_due ON vocab_items(profile_id, next_review_at);
CREATE INDEX IF NOT EXISTS idx_rec_lookup ON recordings(profile_id, lesson_id, item_id);

CREATE TABLE IF NOT EXISTS dictionary_entries (
    word_lower TEXT PRIMARY KEY,
    word TEXT NOT NULL,
    phonetic TEXT NOT NULL DEFAULT '',
    pos TEXT NOT NULL DEFAULT '',
    meaning TEXT NOT NULL,
    tag TEXT NOT NULL DEFAULT '',
    example TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS saved_sentences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    sentence_text TEXT NOT NULL,
    pattern_name TEXT NOT NULL DEFAULT '',
    skeleton_text TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '',
    source_title TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    UNIQUE (profile_id, sentence_text)
);
CREATE INDEX IF NOT EXISTS idx_saved_sent_profile ON saved_sentences(profile_id, created_at);

CREATE TABLE IF NOT EXISTS known_words (
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    normalized_word TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (profile_id, normalized_word)
);

CREATE TABLE IF NOT EXISTS profile_fsrs_prefs (
    profile_id TEXT PRIMARY KEY REFERENCES profiles(id) ON DELETE CASCADE,
    desired_retention REAL NOT NULL DEFAULT 0.90,
    daily_review_limit INTEGER NOT NULL DEFAULT 100,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS writing_drafts (
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    prompt_id TEXT NOT NULL,
    essay_text TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL,
    PRIMARY KEY (profile_id, prompt_id)
);

CREATE TABLE IF NOT EXISTS writing_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    profile_id TEXT NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    prompt_id TEXT NOT NULL,
    essay_text TEXT NOT NULL,
    word_count INTEGER NOT NULL DEFAULT 0,
    issue_count INTEGER NOT NULL DEFAULT 0,
    saved_at_ms INTEGER NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_writing_ver_lookup ON writing_versions(profile_id, prompt_id, saved_at_ms DESC);
"""


class Database:
    """SQLite 数据库封装类，提供连接与事务上下文。"""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    def connect(self) -> sqlite3.Connection:
        """创建并配置启用外键和行字典访问的 SQLite 连接。"""
        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        return conn

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """事务上下文管理器：正常退出提交，异常回滚。"""
        conn = self.connect()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_schema(self) -> None:
        """初始化所有数据表与索引，并对旧库执行幂等列迁移。"""
        with self.transaction() as conn:
            conn.executescript(SCHEMA_SQL)
            # 旧库仅保存每题的最后一次作答，只回填一次，保留真实时间。
            marker = conn.execute("INSERT OR IGNORE INTO study_migrations VALUES ('events-v1')")
            if marker.rowcount:
                conn.execute("""
                    INSERT INTO learning_events
                    (profile_id, lesson_id, lesson_version, item_id, answer_json, completed_at)
                    SELECT profile_id, lesson_id, lesson_version, item_id, answer_json, completed_at
                    FROM lesson_item_completions
                """)
            profile_cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(profiles)").fetchall()
            }
            if "allowed_stages" not in profile_cols:
                conn.execute(
                    "ALTER TABLE profiles ADD COLUMN allowed_stages TEXT NOT NULL DEFAULT ''"
                )
            if "pin_hash" not in profile_cols:
                conn.execute(
                    "ALTER TABLE profiles ADD COLUMN pin_hash TEXT NOT NULL DEFAULT ''"
                )
            lesson_cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(lessons)").fetchall()
            }
            if "module" not in lesson_cols:
                conn.execute(
                    "ALTER TABLE lessons ADD COLUMN module TEXT NOT NULL DEFAULT 'listening'"
                )
            if "unit_order" not in lesson_cols:
                conn.execute(
                    "ALTER TABLE lessons ADD COLUMN unit_order INTEGER NOT NULL DEFAULT 1"
                )
            if "subtitle" not in lesson_cols:
                conn.execute(
                    "ALTER TABLE lessons ADD COLUMN subtitle TEXT NOT NULL DEFAULT ''"
                )
            if "book" not in lesson_cols:
                conn.execute(
                    "ALTER TABLE lessons ADD COLUMN book TEXT NOT NULL DEFAULT ''"
                )
            if "item_count" not in lesson_cols:
                conn.execute(
                    "ALTER TABLE lessons ADD COLUMN item_count INTEGER NOT NULL DEFAULT 0"
                )
            if "file_mtime_ns" not in lesson_cols:
                conn.execute(
                    "ALTER TABLE lessons ADD COLUMN file_mtime_ns INTEGER NOT NULL DEFAULT 0"
                )
            if "file_size" not in lesson_cols:
                conn.execute(
                    "ALTER TABLE lessons ADD COLUMN file_size INTEGER NOT NULL DEFAULT 0"
                )
            vocab_cols = {
                row["name"]
                for row in conn.execute("PRAGMA table_info(vocab_items)").fetchall()
            }
            if "fsrs_state_json" not in vocab_cols:
                conn.execute(
                    "ALTER TABLE vocab_items ADD COLUMN fsrs_state_json TEXT NOT NULL DEFAULT ''"
                )
