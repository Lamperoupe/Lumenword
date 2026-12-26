"""SQLite vocabulary storage with deduplication, encounter tracking, and export."""

from __future__ import annotations

import csv
import json
import re
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Iterator

from lumenword.config import get_data_dir
from lumenword.i18n import tr
from lumenword.lemmatizer import clean_text, lemmatize_word, normalize_key


@dataclass
class ExampleEntry:
    id: int
    word_id: int
    sentence: str
    translation: str = ""
    context_meaning: str = ""
    source: str = ""
    created_at: str = ""


@dataclass
class WordEntry:
    id: int
    word: str
    lemma: str
    phonetic_us: str = ""
    phonetic_uk: str = ""
    definitions: list[dict[str, str]] = field(default_factory=list)
    summary: str = ""
    academic_note: str = ""
    encounter_count: int = 1
    mastered: bool = False
    sources: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    created_at: str = ""
    last_seen_at: str = ""
    examples: list[ExampleEntry] = field(default_factory=list)
    # SM-2 Spaced Repetition fields
    sr_interval: float = 0.0
    sr_ease: float = 2.5
    sr_reps: int = 0
    next_review_at: str = ""

    def formatted_definitions(self) -> str:
        if self.definitions:
            parts = []
            for d in self.definitions:
                pos = d.get("pos", "").strip()
                meaning = d.get("meaning", "").strip()
                if pos and meaning:
                    parts.append(f"{pos} {meaning}")
                elif meaning:
                    parts.append(meaning)
            if parts:
                return "；".join(parts)
        return self.summary


def _now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _compute_sm2_next(
    interval: float,
    ease: float,
    reps: int,
    rating: str,
) -> tuple[float, float, int, bool, datetime]:
    """Standard SM-2 transition for 3-tier ratings: 'again', 'hard', 'good'."""
    now = datetime.now()
    ease = max(1.3, float(ease or 2.5))
    reps = max(0, int(reps or 0))
    interval = max(0.0, float(interval or 0.0))

    if rating == "again":
        new_reps = 0
        new_interval = 0.007  # ~10 minutes
        new_ease = max(1.3, round(ease - 0.2, 2))
        next_dt = now + timedelta(minutes=10)
        return new_interval, new_ease, new_reps, False, next_dt

    if rating == "hard":
        new_reps = max(1, reps)
        new_interval = 1.0 if interval < 1.0 else round(interval * 1.2, 1)
        new_ease = max(1.3, round(ease - 0.15, 2))
        next_dt = now + timedelta(days=new_interval)
        return new_interval, new_ease, new_reps, False, next_dt

    # rating == "good"
    new_reps = reps + 1
    if new_reps == 1:
        new_interval = 1.0
    elif new_reps == 2:
        new_interval = 6.0
    else:
        new_interval = round(max(1.0, interval) * ease, 1)
    new_ease = min(3.0, round(ease + 0.05, 2))
    graduated = new_reps >= 3 and new_interval >= 14.0
    next_dt = now + timedelta(days=new_interval)
    return new_interval, new_ease, new_reps, graduated, next_dt


def preview_sm2_intervals(entry: WordEntry, ui_lang: str = "zh") -> dict[str, str]:
    """Return human-readable next-interval labels for 'again', 'hard', 'good'."""
    out: dict[str, str] = {}
    for rating in ("again", "hard", "good"):
        iv, _, _, _, _ = _compute_sm2_next(entry.sr_interval, entry.sr_ease, entry.sr_reps, rating)
        if iv < 0.1:
            out[rating] = tr("interval_min", ui_lang, n=10)
        else:
            days = max(1, int(round(iv)))
            out[rating] = tr("interval_day", ui_lang, n=days)
    return out


class VocabStorage:
    """Thread-safe-per-call SQLite manager for LumenWord vocabulary."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = db_path or (get_data_dir() / "vocab.db")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._mem_dict: dict[str, dict[str, Any]] = {}
        self._mem_loaded: bool = False
        self._mem_vocab_keys: set[str] = set()
        self._init_db()
        self._reload_local_dict_memory()
        self._reload_vocab_keys_memory()

    def _reload_vocab_keys_memory(self) -> None:
        """Keep a tiny set of saved word/lemma keys in RAM to avoid SQLite I/O on non-saved words."""
        keys: set[str] = set()
        try:
            with self._connect() as conn:
                rows = conn.execute("SELECT LOWER(word) AS wl, lemma FROM words").fetchall()
            for r in rows:
                if r["wl"]:
                    keys.add(str(r["wl"]))
                if r["lemma"]:
                    keys.add(str(r["lemma"]))
        except Exception:
            pass
        self._mem_vocab_keys = keys

    def _reload_local_dict_memory(self) -> None:
        """Warm an in-memory dict index for local_dict so lookups take < 0.05ms."""
        mem: dict[str, dict[str, Any]] = {}
        try:
            with self._connect() as conn:
                rows = conn.execute(
                    "SELECT dict_name, word, word_lower, lemma, phonetic_us, phonetic_uk, "
                    "definitions_json, summary, example_sentence, example_translation FROM local_dict"
                ).fetchall()
            for r in rows:
                item = {
                    "dict_name": r["dict_name"],
                    "word": r["word"],
                    "lemma": r["lemma"],
                    "phonetic_us": r["phonetic_us"] or "",
                    "phonetic_uk": r["phonetic_uk"] or "",
                    "definitions_json": r["definitions_json"] or "[]",
                    "summary": r["summary"] or "",
                    "example_sentence": r["example_sentence"] or "",
                    "example_translation": r["example_translation"] or "",
                }
                wl = r["word_lower"]
                lm = r["lemma"]
                if wl and wl not in mem:
                    mem[wl] = item
                if lm and lm not in mem:
                    mem[lm] = item
        except Exception:
            pass
        self._mem_dict = mem
        self._mem_loaded = True

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS words (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    word TEXT NOT NULL,
                    lemma TEXT NOT NULL UNIQUE,
                    phonetic_us TEXT DEFAULT '',
                    phonetic_uk TEXT DEFAULT '',
                    definitions_json TEXT DEFAULT '[]',
                    summary TEXT DEFAULT '',
                    academic_note TEXT DEFAULT '',
                    encounter_count INTEGER NOT NULL DEFAULT 1,
                    mastered INTEGER NOT NULL DEFAULT 0,
                    sources_json TEXT DEFAULT '[]',
                    tags_json TEXT DEFAULT '[]',
                    created_at TEXT NOT NULL,
                    last_seen_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS examples (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    word_id INTEGER NOT NULL,
                    sentence TEXT NOT NULL,
                    translation TEXT DEFAULT '',
                    context_meaning TEXT DEFAULT '',
                    source TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (word_id) REFERENCES words(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS local_dict (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    dict_name TEXT NOT NULL,
                    word TEXT NOT NULL,
                    word_lower TEXT NOT NULL,
                    lemma TEXT NOT NULL,
                    phonetic_us TEXT DEFAULT '',
                    phonetic_uk TEXT DEFAULT '',
                    definitions_json TEXT DEFAULT '[]',
                    summary TEXT DEFAULT '',
                    example_sentence TEXT DEFAULT '',
                    example_translation TEXT DEFAULT '',
                    UNIQUE(dict_name, word_lower)
                );

                CREATE TABLE IF NOT EXISTS lookup_cache (
                    query_lower TEXT PRIMARY KEY,
                    headword TEXT NOT NULL,
                    lemma TEXT NOT NULL,
                    phonetic_us TEXT DEFAULT '',
                    phonetic_uk TEXT DEFAULT '',
                    definitions_json TEXT DEFAULT '[]',
                    summary TEXT DEFAULT '',
                    academic_note TEXT DEFAULT '',
                    examples_json TEXT DEFAULT '[]',
                    updated_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_words_lemma ON words(lemma);
                CREATE INDEX IF NOT EXISTS idx_words_last_seen ON words(last_seen_at DESC);
                CREATE INDEX IF NOT EXISTS idx_examples_word_id ON examples(word_id);
                CREATE INDEX IF NOT EXISTS idx_local_dict_word ON local_dict(word_lower);
                CREATE INDEX IF NOT EXISTS idx_local_dict_lemma ON local_dict(lemma);
                CREATE INDEX IF NOT EXISTS idx_local_dict_name ON local_dict(dict_name);
                CREATE INDEX IF NOT EXISTS idx_lookup_cache_lemma ON lookup_cache(lemma);
                """
            )
            # Non-destructive schema migration for existing user databases
            cols = {
                r["name"] for r in conn.execute("PRAGMA table_info(examples)").fetchall()
            }
            if "context_meaning" not in cols:
                conn.execute("ALTER TABLE examples ADD COLUMN context_meaning TEXT DEFAULT ''")

            wcols = {
                r["name"] for r in conn.execute("PRAGMA table_info(words)").fetchall()
            }
            if "sr_interval" not in wcols:
                conn.execute("ALTER TABLE words ADD COLUMN sr_interval REAL NOT NULL DEFAULT 0")
            if "sr_ease" not in wcols:
                conn.execute("ALTER TABLE words ADD COLUMN sr_ease REAL NOT NULL DEFAULT 2.5")
            if "sr_reps" not in wcols:
                conn.execute("ALTER TABLE words ADD COLUMN sr_reps INTEGER NOT NULL DEFAULT 0")
            if "next_review_at" not in wcols:
                conn.execute("ALTER TABLE words ADD COLUMN next_review_at TEXT NOT NULL DEFAULT ''")

    def _row_to_entry(self, conn: sqlite3.Connection, row: sqlite3.Row) -> WordEntry:
        ex_rows = conn.execute(
            "SELECT * FROM examples WHERE word_id = ? ORDER BY id DESC",
            (row["id"],),
        ).fetchall()
        examples = [
            ExampleEntry(
                id=er["id"],
                word_id=er["word_id"],
                sentence=er["sentence"],
                translation=er["translation"] or "",
                context_meaning=(er["context_meaning"] if "context_meaning" in er.keys() else "") or "",
                source=er["source"] or "",
                created_at=er["created_at"] or "",
            )
            for er in ex_rows
        ]
        try:
            defs = json.loads(row["definitions_json"] or "[]")
        except Exception:
            defs = []
        try:
            sources = json.loads(row["sources_json"] or "[]")
        except Exception:
            sources = []
        try:
            tags = json.loads(row["tags_json"] or "[]")
        except Exception:
            tags = []

        keys = set(row.keys())
        return WordEntry(
            id=row["id"],
            word=row["word"],
            lemma=row["lemma"],
            phonetic_us=row["phonetic_us"] or "",
            phonetic_uk=row["phonetic_uk"] or "",
            definitions=defs,
            summary=row["summary"] or "",
            academic_note=row["academic_note"] or "",
            encounter_count=int(row["encounter_count"] or 1),
            mastered=bool(row["mastered"]),
            sources=sources,
            tags=tags,
            created_at=row["created_at"] or "",
            last_seen_at=row["last_seen_at"] or "",
            examples=examples,
            sr_interval=float(row["sr_interval"] or 0.0) if "sr_interval" in keys else 0.0,
            sr_ease=float(row["sr_ease"] or 2.5) if "sr_ease" in keys else 2.5,
            sr_reps=int(row["sr_reps"] or 0) if "sr_reps" in keys else 0,
            next_review_at=str(row["next_review_at"] or "") if "next_review_at" in keys else "",
        )

    def find_existing(self, word: str, lemma: str | None = None) -> WordEntry | None:
        """Find existing vocabulary entry by exact word or lemmatized form."""
        norm = normalize_key(word)
        if not norm:
            return None
        candidates: list[str] = [norm]
        if lemma:
            l_norm = normalize_key(lemma)
            if l_norm and l_norm not in candidates:
                candidates.append(l_norm)
        auto_lemma = lemmatize_word(norm)
        if auto_lemma and auto_lemma not in candidates:
            candidates.append(auto_lemma)

        # Fast RAM reject: if none of the candidate keys exist in personal vocab, skip SQLite I/O!
        if not any(c in self._mem_vocab_keys for c in candidates):
            return None

        placeholders = ",".join("?" for _ in candidates)
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT * FROM words WHERE lemma IN ({placeholders}) OR LOWER(word) IN ({placeholders}) LIMIT 1",
                candidates + candidates,
            ).fetchone()
            if row is None:
                return None
            return self._row_to_entry(conn, row)

    def get_word(self, word_id: int) -> WordEntry | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM words WHERE id = ?", (word_id,)).fetchone()
            return self._row_to_entry(conn, row) if row else None

    def record_encounter(self, word_id: int, source: str = "") -> WordEntry | None:
        """Increment encounter count when the user looks up an already-saved word."""
        now = _now_iso()
        source = source.strip()
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM words WHERE id = ?", (word_id,)).fetchone()
            if not row:
                return None
            try:
                sources: list[str] = json.loads(row["sources_json"] or "[]")
            except Exception:
                sources = []
            if source and source not in sources:
                sources.insert(0, source)
                sources = sources[:15]
            conn.execute(
                """
                UPDATE words
                SET encounter_count = encounter_count + 1,
                    last_seen_at = ?,
                    sources_json = ?
                WHERE id = ?
                """,
                (now, json.dumps(sources, ensure_ascii=False), word_id),
            )
            updated = conn.execute("SELECT * FROM words WHERE id = ?", (word_id,)).fetchone()
            return self._row_to_entry(conn, updated)

    def add_or_update_word(
        self,
        word: str,
        lemma: str = "",
        phonetic_us: str = "",
        phonetic_uk: str = "",
        definitions: list[dict[str, str]] | None = None,
        summary: str = "",
        academic_note: str = "",
        example_sentence: str = "",
        example_translation: str = "",
        example_context_meaning: str = "",
        source: str = "",
        tags: list[str] | None = None,
    ) -> tuple[WordEntry, bool, bool]:
        """Add a word if absent, or enrich existing word without creating a duplicate.

        Returns:
            (entry, is_new_word, added_new_example)
        """
        cleaned_word = clean_text(word)
        canonical_lemma = normalize_key(lemma) if lemma else lemmatize_word(cleaned_word)
        if not canonical_lemma:
            canonical_lemma = normalize_key(cleaned_word)
        # Prefer storing the lemma as the headword when single inflected word was selected
        display_word = canonical_lemma if (" " not in cleaned_word and cleaned_word.islower()) else cleaned_word
        if lemma and " " not in lemma and " " not in cleaned_word:
            display_word = lemma.strip()

        source = source.strip()
        example_sentence = example_sentence.strip()
        example_translation = example_translation.strip()
        example_context_meaning = example_context_meaning.strip()
        clean_tags = [t.strip() for t in (tags or []) if t.strip()]

        existing = self.find_existing(cleaned_word, canonical_lemma)
        now = _now_iso()

        if existing is not None:
            added_example = False
            with self._connect() as conn:
                sources = list(existing.sources)
                if source and source not in sources:
                    sources.insert(0, source)
                merged_tags = list(existing.tags)
                for t in clean_tags:
                    if t not in merged_tags:
                        merged_tags.append(t)

                new_note = academic_note.strip() or existing.academic_note
                conn.execute(
                    """
                    UPDATE words
                    SET last_seen_at = ?,
                        sources_json = ?,
                        tags_json = ?,
                        academic_note = ?
                    WHERE id = ?
                    """,
                    (
                        now,
                        json.dumps(sources[:20], ensure_ascii=False),
                        json.dumps(merged_tags, ensure_ascii=False),
                        new_note,
                        existing.id,
                    ),
                )

                if example_sentence:
                    dup_ex = conn.execute(
                        "SELECT id FROM examples WHERE word_id = ? AND LOWER(TRIM(sentence)) = LOWER(TRIM(?))",
                        (existing.id, example_sentence),
                    ).fetchone()
                    if dup_ex is None:
                        conn.execute(
                            """
                            INSERT INTO examples (word_id, sentence, translation, context_meaning, source, created_at)
                            VALUES (?, ?, ?, ?, ?, ?)
                            """,
                            (
                                existing.id,
                                example_sentence,
                                example_translation,
                                example_context_meaning,
                                source,
                                now,
                            ),
                        )
                        added_example = True
                    else:
                        if example_translation:
                            conn.execute(
                                "UPDATE examples SET translation = ? WHERE id = ? AND (translation IS NULL OR translation = '')",
                                (example_translation, dup_ex["id"]),
                            )
                        if example_context_meaning:
                            conn.execute(
                                "UPDATE examples SET context_meaning = ? WHERE id = ?",
                                (example_context_meaning, dup_ex["id"]),
                            )
                            added_example = True

                row = conn.execute("SELECT * FROM words WHERE id = ?", (existing.id,)).fetchone()
                return self._row_to_entry(conn, row), False, added_example

        sources = [source] if source else []
        defs = definitions or []
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO words (
                    word, lemma, phonetic_us, phonetic_uk, definitions_json,
                    summary, academic_note, encounter_count, mastered,
                    sources_json, tags_json, created_at, last_seen_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, 1, 0, ?, ?, ?, ?)
                """,
                (
                    display_word,
                    canonical_lemma,
                    phonetic_us.strip(),
                    phonetic_uk.strip(),
                    json.dumps(defs, ensure_ascii=False),
                    summary.strip(),
                    academic_note.strip(),
                    json.dumps(sources, ensure_ascii=False),
                    json.dumps(clean_tags, ensure_ascii=False),
                    now,
                    now,
                ),
            )
            word_id = cur.lastrowid
            added_example = False
            if example_sentence:
                conn.execute(
                    """
                    INSERT INTO examples (word_id, sentence, translation, context_meaning, source, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        word_id,
                        example_sentence,
                        example_translation,
                        example_context_meaning,
                        source,
                        now,
                    ),
                )
                added_example = True
            row = conn.execute("SELECT * FROM words WHERE id = ?", (word_id,)).fetchone()
            entry = self._row_to_entry(conn, row)
            self._mem_vocab_keys.add(normalize_key(display_word))
            self._mem_vocab_keys.add(canonical_lemma)
            return entry, True, added_example

    def add_example(
        self,
        word_id: int,
        sentence: str,
        translation: str = "",
        context_meaning: str = "",
        source: str = "",
    ) -> ExampleEntry | None:
        sentence = sentence.strip()
        if not sentence:
            return None
        source = source.strip()
        now = _now_iso()
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO examples (word_id, sentence, translation, context_meaning, source, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (word_id, sentence, translation.strip(), context_meaning.strip(), source, now),
            )
            if source:
                wrow = conn.execute("SELECT sources_json FROM words WHERE id = ?", (word_id,)).fetchone()
                if wrow:
                    try:
                        sources: list[str] = json.loads(wrow["sources_json"] or "[]")
                    except Exception:
                        sources = []
                    if source not in sources:
                        sources.insert(0, source)
                        conn.execute(
                            "UPDATE words SET sources_json = ? WHERE id = ?",
                            (json.dumps(sources[:20], ensure_ascii=False), word_id),
                        )
            row = conn.execute("SELECT * FROM examples WHERE id = ?", (cur.lastrowid,)).fetchone()
            return ExampleEntry(
                id=row["id"],
                word_id=row["word_id"],
                sentence=row["sentence"],
                translation=row["translation"] or "",
                context_meaning=row["context_meaning"] or "",
                source=row["source"] or "",
                created_at=row["created_at"] or "",
            )

    def update_example_context(
        self,
        example_id: int,
        translation: str | None = None,
        context_meaning: str | None = None,
    ) -> None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM examples WHERE id = ?", (example_id,)).fetchone()
            if not row:
                return
            new_tr = row["translation"] if translation is None else translation.strip()
            new_cm = row["context_meaning"] if context_meaning is None else context_meaning.strip()
            conn.execute(
                "UPDATE examples SET translation = ?, context_meaning = ? WHERE id = ?",
                (new_tr, new_cm, example_id),
            )

    def update_word_sources(self, word_id: int, sources: list[str]) -> WordEntry | None:
        cleaned = list(dict.fromkeys(s.strip() for s in sources if s.strip()))
        with self._connect() as conn:
            conn.execute(
                "UPDATE words SET sources_json = ? WHERE id = ?",
                (json.dumps(cleaned[:25], ensure_ascii=False), word_id),
            )
            row = conn.execute("SELECT * FROM words WHERE id = ?", (word_id,)).fetchone()
            return self._row_to_entry(conn, row) if row else None

    def delete_example(self, example_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM examples WHERE id = ?", (example_id,))

    def update_word_details(
        self,
        word_id: int,
        summary: str | None = None,
        academic_note: str | None = None,
        tags: list[str] | None = None,
        mastered: bool | None = None,
    ) -> WordEntry | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM words WHERE id = ?", (word_id,)).fetchone()
            if not row:
                return None
            new_summary = row["summary"] if summary is None else summary.strip()
            new_note = row["academic_note"] if academic_note is None else academic_note.strip()
            new_tags = row["tags_json"] if tags is None else json.dumps([t.strip() for t in tags if t.strip()], ensure_ascii=False)
            new_mastered = row["mastered"] if mastered is None else (1 if mastered else 0)
            conn.execute(
                """
                UPDATE words
                SET summary = ?, academic_note = ?, tags_json = ?, mastered = ?
                WHERE id = ?
                """,
                (new_summary, new_note, new_tags, new_mastered, word_id),
            )
            updated = conn.execute("SELECT * FROM words WHERE id = ?", (word_id,)).fetchone()
            return self._row_to_entry(conn, updated)

    def set_mastered(self, word_id: int, mastered: bool) -> None:
        with self._connect() as conn:
            conn.execute("UPDATE words SET mastered = ? WHERE id = ?", (1 if mastered else 0, word_id))

    def review_word(self, word_id: int, rating: str) -> WordEntry | None:
        """Apply SM-2 spaced repetition rating ('again' | 'hard' | 'good') and persist next_review_at."""
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM words WHERE id = ?", (word_id,)).fetchone()
            if not row:
                return None
            keys = set(row.keys())
            cur_iv = float(row["sr_interval"] or 0.0) if "sr_interval" in keys else 0.0
            cur_ease = float(row["sr_ease"] or 2.5) if "sr_ease" in keys else 2.5
            cur_reps = int(row["sr_reps"] or 0) if "sr_reps" in keys else 0

            new_iv, new_ease, new_reps, graduated, next_dt = _compute_sm2_next(
                cur_iv, cur_ease, cur_reps, rating
            )
            next_iso = next_dt.strftime("%Y-%m-%d %H:%M:%S")
            now_iso = _now_iso()
            conn.execute(
                """
                UPDATE words
                SET sr_interval = ?,
                    sr_ease = ?,
                    sr_reps = ?,
                    next_review_at = ?,
                    mastered = ?,
                    last_seen_at = ?
                WHERE id = ?
                """,
                (new_iv, new_ease, new_reps, next_iso, 1 if graduated else 0, now_iso, word_id),
            )
            updated = conn.execute("SELECT * FROM words WHERE id = ?", (word_id,)).fetchone()
            return self._row_to_entry(conn, updated) if updated else None

    def get_due_review_count(self) -> int:
        now = _now_iso()
        with self._connect() as conn:
            cnt = conn.execute(
                "SELECT COUNT(*) FROM words WHERE mastered = 0 AND (next_review_at = '' OR next_review_at <= ?)",
                (now,),
            ).fetchone()[0]
        return int(cnt)

    def delete_word(self, word_id: int) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM words WHERE id = ?", (word_id,))
        self._reload_vocab_keys_memory()

    def list_words(
        self,
        search: str = "",
        filter_mode: str = "all",
        source_filter: str = "",
        tag_filter: str = "",
        sort_by: str = "last_seen",
    ) -> list[WordEntry]:
        order_map = {
            "last_seen": "last_seen_at DESC, id DESC",
            "encounters": "encounter_count DESC, last_seen_at DESC",
            "created": "created_at DESC, id DESC",
            "alpha": "LOWER(word) ASC",
        }
        order_sql = order_map.get(sort_by, order_map["last_seen"])

        where: list[str] = []
        params: list[Any] = []
        if filter_mode == "unmastered":
            where.append("mastered = 0")
        elif filter_mode == "mastered":
            where.append("mastered = 1")
        elif filter_mode == "frequent":
            where.append("encounter_count >= 2")

        if search.strip():
            q = f"%{search.strip()}%"
            where.append("(word LIKE ? OR lemma LIKE ? OR summary LIKE ? OR definitions_json LIKE ? OR academic_note LIKE ?)")
            params.extend([q, q, q, q, q])

        sql = "SELECT * FROM words"
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += f" ORDER BY {order_sql}"

        with self._connect() as conn:
            rows = conn.execute(sql, params).fetchall()
            entries = [self._row_to_entry(conn, r) for r in rows]

        if source_filter:
            entries = [e for e in entries if source_filter in e.sources]
        if tag_filter:
            entries = [e for e in entries if tag_filter in e.tags]
        return entries

    def get_all_sources(self) -> list[str]:
        with self._connect() as conn:
            rows = conn.execute("SELECT sources_json FROM words").fetchall()
        seen: dict[str, int] = {}
        for r in rows:
            try:
                for s in json.loads(r["sources_json"] or "[]"):
                    if s:
                        seen[s] = seen.get(s, 0) + 1
            except Exception:
                continue
        return [k for k, _ in sorted(seen.items(), key=lambda kv: (-kv[1], kv[0]))]

    def get_all_tags(self) -> list[str]:
        with self._connect() as conn:
            rows = conn.execute("SELECT tags_json FROM words").fetchall()
        seen: set[str] = set()
        for r in rows:
            try:
                for t in json.loads(r["tags_json"] or "[]"):
                    if t:
                        seen.add(t)
            except Exception:
                continue
        return sorted(seen)

    def get_stats(self) -> dict[str, int]:
        now = _now_iso()
        with self._connect() as conn:
            total = conn.execute("SELECT COUNT(*) FROM words").fetchone()[0]
            mastered = conn.execute("SELECT COUNT(*) FROM words WHERE mastered = 1").fetchone()[0]
            frequent = conn.execute("SELECT COUNT(*) FROM words WHERE encounter_count >= 2").fetchone()[0]
            examples = conn.execute("SELECT COUNT(*) FROM examples").fetchone()[0]
            due = conn.execute(
                "SELECT COUNT(*) FROM words WHERE mastered = 0 AND (next_review_at = '' OR next_review_at <= ?)",
                (now,),
            ).fetchone()[0]
        return {
            "total": total,
            "mastered": mastered,
            "unmastered": total - mastered,
            "frequent": frequent,
            "examples": examples,
            "due": int(due),
        }

    # --- Local fast dictionary, cache & multi-format importer ---

    def lookup_local_fast(self, query: str, lang_pair: str = "en>zh-CN") -> dict[str, Any] | None:
        """Zero-I/O RAM-first lookup across personal vocab book, imported local dicts, and pair-isolated cache."""
        norm = normalize_key(query)
        if not norm:
            return None

        # Non en->zh-CN pairs use pair-isolated lookup_cache so switching target language never returns stale ZH defs
        if lang_pair != "en>zh-CN":
            cache_key = f"{lang_pair}::{norm}"
            with self._connect() as conn:
                crow = conn.execute(
                    "SELECT * FROM lookup_cache WHERE query_lower = ? LIMIT 1",
                    (cache_key,),
                ).fetchone()
                if crow is not None:
                    try:
                        defs = json.loads(crow["definitions_json"] or "[]")
                    except Exception:
                        defs = []
                    try:
                        exs = [tuple(x) for x in json.loads(crow["examples_json"] or "[]") if len(x) >= 2]
                    except Exception:
                        exs = []
                    if defs or crow["summary"]:
                        return {
                            "headword": crow["headword"],
                            "lemma": crow["lemma"],
                            "phonetic_us": crow["phonetic_us"] or "",
                            "phonetic_uk": crow["phonetic_uk"] or "",
                            "definitions": defs,
                            "summary": crow["summary"] or "",
                            "academic_note": crow["academic_note"] or "",
                            "extra_examples": exs,
                            "engine": "local_cache",
                        }
            return None

        auto_lemma = lemmatize_word(norm)
        cands = [norm] if auto_lemma == norm else [norm, auto_lemma]
        ph = ",".join("?" for _ in cands)

        in_vocab = any(c in self._mem_vocab_keys for c in cands)

        # 1. Pure-RAM fast path: if not in personal vocab and present in _mem_dict -> ZERO SQLite I/O (< 0.02ms)!
        if not in_vocab and self._mem_loaded and self._mem_dict:
            hit_row = None
            for cand in cands:
                if cand in self._mem_dict:
                    hit_row = self._mem_dict[cand]
                    break
            if hit_row is not None:
                try:
                    defs = json.loads(hit_row["definitions_json"] or "[]")
                except Exception:
                    defs = []
                summary = hit_row["summary"] or ""
                if not defs and summary:
                    defs = [{"pos": "", "meaning": summary}]
                extra_ex = []
                if hit_row["example_sentence"]:
                    extra_ex.append((hit_row["example_sentence"], hit_row["example_translation"] or ""))
                return {
                    "headword": hit_row["word"],
                    "lemma": hit_row["lemma"],
                    "phonetic_us": hit_row["phonetic_us"] or "",
                    "phonetic_uk": hit_row["phonetic_uk"] or "",
                    "definitions": defs,
                    "summary": summary,
                    "academic_note": "",
                    "extra_examples": extra_ex,
                    "engine": f"local_dict:{hit_row['dict_name']}",
                }

        with self._connect() as conn:
            # 2. Check user's own vocabulary book first when key is present (already curated!)
            if in_vocab:
                wrow = conn.execute(
                    f"SELECT * FROM words WHERE LOWER(word) IN ({ph}) OR lemma IN ({ph}) LIMIT 1",
                    cands + cands,
                ).fetchone()
                if wrow is not None:
                    entry = self._row_to_entry(conn, wrow)
                    if entry.definitions or entry.summary:
                        extra_ex = [(e.sentence, e.translation) for e in entry.examples]
                        return {
                            "headword": entry.word,
                            "lemma": entry.lemma,
                            "phonetic_us": entry.phonetic_us,
                            "phonetic_uk": entry.phonetic_uk,
                            "definitions": entry.definitions or [{"pos": "", "meaning": entry.summary}],
                            "summary": entry.summary,
                            "academic_note": entry.academic_note,
                            "extra_examples": extra_ex,
                            "engine": "local_vocab",
                        }

            # 3. Check imported local dictionaries (RAM index fallback if word was in vocab without defs)
            if self._mem_loaded and self._mem_dict:
                hit_row = None
                for cand in cands:
                    if cand in self._mem_dict:
                        hit_row = self._mem_dict[cand]
                        break
                if hit_row is not None:
                    try:
                        defs = json.loads(hit_row["definitions_json"] or "[]")
                    except Exception:
                        defs = []
                    summary = hit_row["summary"] or ""
                    if not defs and summary:
                        defs = [{"pos": "", "meaning": summary}]
                    extra_ex = []
                    if hit_row["example_sentence"]:
                        extra_ex.append((hit_row["example_sentence"], hit_row["example_translation"] or ""))
                    return {
                        "headword": hit_row["word"],
                        "lemma": hit_row["lemma"],
                        "phonetic_us": hit_row["phonetic_us"] or "",
                        "phonetic_uk": hit_row["phonetic_uk"] or "",
                        "definitions": defs,
                        "summary": summary,
                        "academic_note": "",
                        "extra_examples": extra_ex,
                        "engine": f"local_dict:{hit_row['dict_name']}",
                    }
            elif not self._mem_loaded:
                drow = conn.execute(
                    f"SELECT * FROM local_dict WHERE word_lower IN ({ph}) OR lemma IN ({ph}) LIMIT 1",
                    cands + cands,
                ).fetchone()
                if drow is not None:
                    try:
                        defs = json.loads(drow["definitions_json"] or "[]")
                    except Exception:
                        defs = []
                    summary = drow["summary"] or ""
                    if not defs and summary:
                        defs = [{"pos": "", "meaning": summary}]
                    extra_ex = []
                    if drow["example_sentence"]:
                        extra_ex.append((drow["example_sentence"], drow["example_translation"] or ""))
                    return {
                        "headword": drow["word"],
                        "lemma": drow["lemma"],
                        "phonetic_us": drow["phonetic_us"] or "",
                        "phonetic_uk": drow["phonetic_uk"] or "",
                        "definitions": defs,
                        "summary": summary,
                        "academic_note": "",
                        "extra_examples": extra_ex,
                        "engine": f"local_dict:{drow['dict_name']}",
                    }

            # 4. Check automatic online lookup cache
            crow = conn.execute(
                f"SELECT * FROM lookup_cache WHERE query_lower IN ({ph}) OR lemma IN ({ph}) LIMIT 1",
                cands + cands,
            ).fetchone()
            if crow is not None:
                try:
                    defs = json.loads(crow["definitions_json"] or "[]")
                except Exception:
                    defs = []
                try:
                    exs = [tuple(x) for x in json.loads(crow["examples_json"] or "[]") if len(x) >= 2]
                except Exception:
                    exs = []
                if defs or crow["summary"]:
                    return {
                        "headword": crow["headword"],
                        "lemma": crow["lemma"],
                        "phonetic_us": crow["phonetic_us"] or "",
                        "phonetic_uk": crow["phonetic_uk"] or "",
                        "definitions": defs,
                        "summary": crow["summary"] or "",
                        "academic_note": crow["academic_note"] or "",
                        "extra_examples": exs,
                        "engine": "local_cache",
                    }
        return None

    def save_lookup_cache(
        self,
        query: str,
        headword: str,
        lemma: str,
        phonetic_us: str,
        phonetic_uk: str,
        definitions: list[dict[str, str]],
        summary: str,
        academic_note: str,
        extra_examples: list[tuple[str, str]],
        lang_pair: str = "en>zh-CN",
    ) -> None:
        q_norm = normalize_key(query)
        if not q_norm or not (definitions or summary):
            return
        cache_key = q_norm if lang_pair == "en>zh-CN" else f"{lang_pair}::{q_norm}"
        now = _now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO lookup_cache (
                    query_lower, headword, lemma, phonetic_us, phonetic_uk,
                    definitions_json, summary, academic_note, examples_json, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(query_lower) DO UPDATE SET
                    headword=excluded.headword,
                    lemma=excluded.lemma,
                    phonetic_us=excluded.phonetic_us,
                    phonetic_uk=excluded.phonetic_uk,
                    definitions_json=excluded.definitions_json,
                    summary=excluded.summary,
                    academic_note=excluded.academic_note,
                    examples_json=excluded.examples_json,
                    updated_at=excluded.updated_at
                """,
                (
                    cache_key,
                    headword or query,
                    lemma or lemmatize_word(q_norm),
                    phonetic_us or "",
                    phonetic_uk or "",
                    json.dumps(definitions or [], ensure_ascii=False),
                    summary or "",
                    academic_note or "",
                    json.dumps([[a, b] for a, b in (extra_examples or [])[:4]], ensure_ascii=False),
                    now,
                ),
            )

    def import_to_local_dict(self, records: list[dict[str, Any]], dict_name: str) -> tuple[int, int]:
        """Batch-import parsed wordbook records into local_dict for sub-ms offline lookup."""
        name = (dict_name or "自定义词库").strip()
        rows: list[tuple[Any, ...]] = []
        skipped = 0
        for rec in records:
            word = clean_text(str(rec.get("word") or ""))
            if not word:
                skipped += 1
                continue
            w_lower = normalize_key(word)
            lemma = normalize_key(str(rec.get("lemma") or "")) or lemmatize_word(w_lower)
            defs = rec.get("definitions") or []
            summary = str(rec.get("summary") or rec.get("meaning") or "").strip()
            if not defs and summary:
                defs = _split_pos_definitions(summary)
            if not summary and defs:
                summary = "；".join(f"{d.get('pos', '')} {d.get('meaning', '')}".strip() for d in defs[:3])
            if not defs and not summary:
                skipped += 1
                continue
            rows.append((
                name,
                word,
                w_lower,
                lemma,
                str(rec.get("phonetic_us") or rec.get("phonetic") or "").strip().strip("/"),
                str(rec.get("phonetic_uk") or "").strip().strip("/"),
                json.dumps(defs, ensure_ascii=False),
                summary,
                str(rec.get("example_sentence") or "").strip(),
                str(rec.get("example_translation") or "").strip(),
            ))

        if rows:
            with self._connect() as conn:
                conn.executemany(
                    """
                    INSERT INTO local_dict (
                        dict_name, word, word_lower, lemma, phonetic_us, phonetic_uk,
                        definitions_json, summary, example_sentence, example_translation
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(dict_name, word_lower) DO UPDATE SET
                        word=excluded.word,
                        lemma=excluded.lemma,
                        phonetic_us=excluded.phonetic_us,
                        phonetic_uk=excluded.phonetic_uk,
                        definitions_json=excluded.definitions_json,
                        summary=excluded.summary,
                        example_sentence=excluded.example_sentence,
                        example_translation=excluded.example_translation
                    """,
                    rows,
                )
            self._reload_local_dict_memory()
        return len(rows), skipped

    def import_to_vocab_book(
        self,
        records: list[dict[str, Any]],
        default_source: str = "",
    ) -> tuple[int, int, int]:
        """Import parsed records into user's personal vocabulary book with automatic deduplication."""
        added = 0
        merged = 0
        skipped = 0
        for rec in records:
            word = clean_text(str(rec.get("word") or ""))
            if not word:
                skipped += 1
                continue
            defs = rec.get("definitions") or []
            summary = str(rec.get("summary") or rec.get("meaning") or "").strip()
            if not defs and summary:
                defs = _split_pos_definitions(summary)
            if not summary and defs:
                summary = "；".join(f"{d.get('pos', '')} {d.get('meaning', '')}".strip() for d in defs[:3])
            tags = rec.get("tags") or []
            if isinstance(tags, str):
                tags = [t.strip() for t in tags.replace("，", ",").split(",") if t.strip()]
            source = str(rec.get("source") or default_source or "").strip()
            _, is_new, _ = self.add_or_update_word(
                word=word,
                lemma=str(rec.get("lemma") or ""),
                phonetic_us=str(rec.get("phonetic_us") or rec.get("phonetic") or "").strip().strip("/"),
                phonetic_uk=str(rec.get("phonetic_uk") or "").strip().strip("/"),
                definitions=defs,
                summary=summary,
                academic_note=str(rec.get("academic_note") or "").strip(),
                example_sentence=str(rec.get("example_sentence") or "").strip(),
                example_translation=str(rec.get("example_translation") or "").strip(),
                example_context_meaning=str(rec.get("example_context_meaning") or "").strip(),
                source=source,
                tags=tags,
            )
            if is_new:
                added += 1
            else:
                merged += 1
        return added, merged, skipped

    def list_local_dicts(self) -> list[tuple[str, int]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT dict_name, COUNT(*) AS cnt FROM local_dict GROUP BY dict_name ORDER BY cnt DESC, dict_name ASC"
            ).fetchall()
        return [(str(r["dict_name"]), int(r["cnt"])) for r in rows]

    def delete_local_dict(self, dict_name: str) -> None:
        with self._connect() as conn:
            conn.execute("DELETE FROM local_dict WHERE dict_name = ?", (dict_name,))
        self._reload_local_dict_memory()

    def get_local_dict_total(self) -> int:
        with self._connect() as conn:
            d_cnt = conn.execute("SELECT COUNT(*) FROM local_dict").fetchone()[0]
            c_cnt = conn.execute("SELECT COUNT(*) FROM lookup_cache").fetchone()[0]
        return int(d_cnt) + int(c_cnt)

    # --- Export helpers ---

    @staticmethod
    def export_csv(path: Path, words: list[WordEntry]) -> None:
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "单词", "词元", "美式音标", "英式音标", "释义", "学术笔记",
                "例句", "例句翻译", "句中语境释义", "遇词次数", "状态", "来源文献", "标签", "添加时间", "最近遇到"
            ])
            for w in words:
                ex_sent = " | ".join(e.sentence for e in w.examples)
                ex_tran = " | ".join(e.translation for e in w.examples if e.translation)
                ex_ctx = " | ".join(e.context_meaning for e in w.examples if e.context_meaning)
                writer.writerow([
                    w.word,
                    w.lemma,
                    f"/{w.phonetic_us}/" if w.phonetic_us else "",
                    f"/{w.phonetic_uk}/" if w.phonetic_uk else "",
                    w.formatted_definitions(),
                    w.academic_note,
                    ex_sent,
                    ex_tran,
                    ex_ctx,
                    w.encounter_count,
                    "已掌握" if w.mastered else "学习中",
                    " ; ".join(w.sources),
                    ", ".join(w.tags),
                    w.created_at,
                    w.last_seen_at,
                ])

    @staticmethod
    def export_anki_tsv(path: Path, words: list[WordEntry]) -> None:
        """Export tab-separated file compatible with Anki import (HTML enabled)."""
        with open(path, "w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f, delimiter="\t")
            for w in words:
                phon = ""
                if w.phonetic_us:
                    phon = f" <span style='color:#666'>/{w.phonetic_us}/</span>"
                elif w.phonetic_uk:
                    phon = f" <span style='color:#666'>/{w.phonetic_uk}/</span>"
                front = f"<b>{w.word}</b>{phon}"

                back_parts = [w.formatted_definitions()]
                if w.academic_note:
                    back_parts.append(f"<i>学术笔记：{w.academic_note}</i>")
                if w.examples:
                    ex = w.examples[0]
                    ex_html = f"<br><br><b>例句：</b>{ex.sentence}"
                    if ex.translation:
                        ex_html += f"<br><span style='color:#555'>{ex.translation}</span>"
                    if ex.context_meaning:
                        ex_html += f"<br><span style='color:#4338CA'><i>句中释义：{ex.context_meaning}</i></span>"
                    back_parts.append(ex_html)
                if w.sources:
                    back_parts.append(f"<br><small style='color:#888'>来源：{w.sources[0]}</small>")
                back = "<br>".join(back_parts)

                anki_tags = " ".join(
                    t.replace(" ", "_") for t in (w.tags + ["LumenWord"]) if t.strip()
                )
                writer.writerow([front, back, anki_tags])

    @staticmethod
    def export_markdown(path: Path, words: list[WordEntry]) -> None:
        lines = [
            f"# LumenWord 文献单词本 ({len(words)} 词)",
            f"> 导出时间：{_now_iso()}",
            "",
        ]
        for w in words:
            phon = f" `/{w.phonetic_us}/`" if w.phonetic_us else (f" `/{w.phonetic_uk}/`" if w.phonetic_uk else "")
            status = " ✅" if w.mastered else ""
            freq = f" · 遇词 {w.encounter_count} 次" if w.encounter_count > 1 else ""
            lines.append(f"## {w.word}{phon}{status}")
            lines.append(f"- **释义**：{w.formatted_definitions()}{freq}")
            if w.academic_note:
                lines.append(f"- **学术语境**：{w.academic_note}")
            if w.sources:
                lines.append(f"- **来源文献**：{' / '.join(w.sources)}")
            if w.tags:
                lines.append(f"- **标签**：{' '.join('#' + t for t in w.tags)}")
            for ex in w.examples:
                lines.append(f"- **例句**：{ex.sentence}")
                if ex.translation:
                    lines.append(f"  - *译文*：{ex.translation}")
                if ex.context_meaning:
                    lines.append(f"  - *句中释义*：{ex.context_meaning}")
            lines.append("")
        path.write_text("\n".join(lines), encoding="utf-8")


_POS_SPLIT_RE = re.compile(
    r"(?:^|[;\n；])\s*(n\.|v\.|vt\.|vi\.|adj\.|adv\.|prep\.|conj\.|pron\.|art\.|num\.|int\.|abbr\.)\s*",
    re.IGNORECASE,
)


def _split_pos_definitions(text: str) -> list[dict[str, str]]:
    """Split compact strings like 'v. 抑制; adj. 受抑制的' into structured POS entries."""
    raw = (text or "").strip()
    if not raw:
        return []
    matches = list(_POS_SPLIT_RE.finditer(raw))
    if not matches:
        return [{"pos": "", "meaning": raw}]
    defs: list[dict[str, str]] = []
    for i, m in enumerate(matches):
        pos = m.group(1).strip()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(raw)
        meaning = raw[start:end].strip(" ;；\n\r")
        if meaning:
            defs.append({"pos": pos, "meaning": meaning})
    return defs or [{"pos": "", "meaning": raw}]


def parse_wordbook_file(path: Path) -> list[dict[str, Any]]:
    """Parse .txt, .json, .csv, or .tsv wordbooks/dictionaries into normalized records."""
    suffix = path.suffix.lower()
    raw_bytes = path.read_bytes()
    text = ""
    for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            text = raw_bytes.decode(enc)
            break
        except UnicodeDecodeError:
            continue

    if suffix == ".json":
        return _parse_json_wordbook(text)
    if suffix in (".csv", ".tsv"):
        return _parse_delimited_wordbook(text, delimiter="\t" if suffix == ".tsv" else ",")
    # Default: .txt (auto-detect JSON inside .txt if starts with [ or {)
    stripped = text.lstrip()
    if stripped.startswith(("[", "{")):
        try:
            return _parse_json_wordbook(text)
        except Exception:
            pass
    return _parse_txt_wordbook(text)


def _normalize_record_dict(obj: dict[str, Any]) -> dict[str, Any] | None:
    # Case-insensitive key lookup supporting common Chinese/English/Youdao/Eudic/ECDICT schemas
    lower_map = {str(k).strip().lower(): v for k, v in obj.items()}

    def _pick(*keys: str) -> Any:
        for k in keys:
            if k in lower_map and lower_map[k] not in (None, ""):
                return lower_map[k]
        return ""

    word = str(_pick("word", "headword", "term", "name", "单词", "词汇", "entry")).strip()
    if not word:
        return None

    defs_raw = _pick("definitions", "trans", "trs", "meanings")
    defs: list[dict[str, str]] = []
    if isinstance(defs_raw, list):
        for item in defs_raw:
            if isinstance(item, dict):
                pos = str(item.get("pos") or "").strip()
                m = str(item.get("meaning") or item.get("tran") or item.get("tranCn") or item.get("cn") or "").strip()
                if m:
                    defs.append({"pos": pos, "meaning": m})
            elif isinstance(item, str) and item.strip():
                defs.extend(_split_pos_definitions(item))

    meaning = str(
        _pick("meaning", "translation", "definition", "explain", "summary", "cn", "zh", "释义", "翻译", "中文")
    ).strip()
    if not defs and meaning:
        defs = _split_pos_definitions(meaning)

    phon_us = str(_pick("phonetic_us", "usphone", "phonetic", "ipa", "美式音标", "音标")).strip().strip("/")
    phon_uk = str(_pick("phonetic_uk", "ukphone", "英式音标")).strip().strip("/")
    ex_sent = str(_pick("example_sentence", "example", "sentence", "例句")).strip()
    ex_tran = str(_pick("example_translation", "example_cn", "sentence_translation", "例句翻译")).strip()
    ex_ctx = str(_pick("example_context_meaning", "context_meaning", "句中释义", "句中语境释义")).strip()
    note = str(_pick("academic_note", "note", "学术笔记")).strip()
    source = str(_pick("source", "paper", "来源", "来源文献")).strip()
    tags = _pick("tags", "tag", "标签")

    return {
        "word": word,
        "lemma": str(_pick("lemma", "prototype", "词元")).strip(),
        "phonetic_us": phon_us,
        "phonetic_uk": phon_uk,
        "definitions": defs,
        "summary": meaning,
        "academic_note": note,
        "example_sentence": ex_sent,
        "example_translation": ex_tran,
        "example_context_meaning": ex_ctx,
        "source": source,
        "tags": tags,
    }


def _parse_json_wordbook(text: str) -> list[dict[str, Any]]:
    data = json.loads(text)
    records: list[dict[str, Any]] = []
    if isinstance(data, dict):
        # Support wrapper keys like {"words": [...]} or {"entries": [...]}
        for wrap in ("words", "entries", "data", "items", "vocab"):
            if isinstance(data.get(wrap), list):
                data = data[wrap]
                break
        else:
            # Key-value dictionary: {"inhibit": "v. 抑制"} or {"inhibit": {"meaning": "..."}}
            for k, v in data.items():
                if isinstance(v, str):
                    records.append({"word": str(k), "summary": v, "definitions": _split_pos_definitions(v)})
                elif isinstance(v, dict):
                    merged = dict(v)
                    merged.setdefault("word", str(k))
                    rec = _normalize_record_dict(merged)
                    if rec:
                        records.append(rec)
            return records

    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                rec = _normalize_record_dict(item)
                if rec:
                    records.append(rec)
            elif isinstance(item, str) and item.strip():
                records.append({"word": item.strip(), "summary": "", "definitions": []})
    return records


def _parse_delimited_wordbook(text: str, delimiter: str = ",") -> list[dict[str, Any]]:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        return []
    reader = csv.reader(lines, delimiter=delimiter)
    rows = list(reader)
    if not rows:
        return []

    first = [c.strip().lower() for c in rows[0]]
    header_hints = {"word", "单词", "headword", "meaning", "释义", "translation", "definition", "phonetic", "音标"}
    has_header = any(h in header_hints for h in first)

    records: list[dict[str, Any]] = []
    if has_header:
        headers = rows[0]
        for row in rows[1:]:
            if not row or not any(c.strip() for c in row):
                continue
            obj = {headers[i]: row[i] for i in range(min(len(headers), len(row)))}
            rec = _normalize_record_dict(obj)
            if rec:
                records.append(rec)
    else:
        for row in rows:
            if not row or not row[0].strip():
                continue
            word = row[0].strip()
            phon = ""
            meaning = ""
            ex_s = ""
            ex_t = ""
            if len(row) == 2:
                meaning = row[1].strip()
            elif len(row) >= 3:
                # Detect if col 2 looks like phonetic (/.../)
                c1 = row[1].strip()
                if (c1.startswith("/") and c1.endswith("/")) or (c1.startswith("[") and c1.endswith("]")):
                    phon = c1.strip("/[]")
                    meaning = row[2].strip()
                    if len(row) >= 4:
                        ex_s = row[3].strip()
                    if len(row) >= 5:
                        ex_t = row[4].strip()
                else:
                    meaning = c1
                    ex_s = row[2].strip()
                    if len(row) >= 4:
                        ex_t = row[3].strip()
            records.append({
                "word": word,
                "phonetic_us": phon,
                "summary": meaning,
                "definitions": _split_pos_definitions(meaning),
                "example_sentence": ex_s,
                "example_translation": ex_t,
            })
    return records


def _parse_txt_wordbook(text: str) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith(("#", "//")):
            continue
        # Strip leading list numbers like "1. " or "12) "
        line = re.sub(r"^\d+[\.)、]\s*", "", line)
        word = ""
        phon = ""
        meaning = ""
        ex_s = ""
        ex_t = ""

        if "\t" in line:
            parts = [p.strip() for p in line.split("\t")]
            word = parts[0]
            if len(parts) == 2:
                meaning = parts[1]
            elif len(parts) >= 3:
                if parts[1].startswith(("/", "[")):
                    phon = parts[1].strip("/[]")
                    meaning = parts[2]
                    if len(parts) >= 4:
                        ex_s = parts[3]
                    if len(parts) >= 5:
                        ex_t = parts[4]
                else:
                    meaning = parts[1]
                    ex_s = parts[2]
                    if len(parts) >= 4:
                        ex_t = parts[3]
        else:
            # Match: word [phonetic] meaning  OR  word -/: meaning  OR  word   meaning
            m = re.match(
                r"^([A-Za-z][A-Za-z0-9'\- ]{0,40}?)(?:\s+[/\[]([^/\]]+)[/\]])?(?:\s*[:：\-—\|]\s*|\s{2,}|\s+(?=(?:n\.|v\.|vt\.|vi\.|adj\.|adv\.|prep\.|[\u4e00-\u9fff])))(.+)$",
                line,
            )
            if m:
                word = m.group(1).strip()
                phon = (m.group(2) or "").strip()
                meaning = m.group(3).strip()
            else:
                # Word-only line
                word = line.strip()

        if word:
            records.append({
                "word": word,
                "phonetic_us": phon,
                "summary": meaning,
                "definitions": _split_pos_definitions(meaning),
                "example_sentence": ex_s,
                "example_translation": ex_t,
            })
    return records
