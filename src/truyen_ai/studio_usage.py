"""Persist independent step attempts and the model calls within them."""
from __future__ import annotations

import time
from uuid import uuid4

from .store import StoryError
from .web_auth import USAGE_FIELDS


class UsageLedger:
    def __init__(self, store):
        self.store = store
        with store.db() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS usage_attempts (
                    id TEXT PRIMARY KEY, job TEXT NOT NULL, story TEXT NOT NULL, chapter INTEGER NOT NULL,
                    scope TEXT NOT NULL, step TEXT NOT NULL, title TEXT NOT NULL, kind TEXT NOT NULL,
                    started REAL NOT NULL, ended REAL, state TEXT NOT NULL, saved INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS usage_calls (
                    id TEXT PRIMARY KEY, attempt TEXT NOT NULL REFERENCES usage_attempts(id),
                    account TEXT NOT NULL, accountLabel TEXT NOT NULL, model TEXT NOT NULL, effort TEXT NOT NULL,
                    operation TEXT NOT NULL, started REAL NOT NULL, ended REAL, state TEXT NOT NULL,
                    inputTokens INTEGER NOT NULL DEFAULT 0, outputTokens INTEGER NOT NULL DEFAULT 0,
                    cachedInputTokens INTEGER NOT NULL DEFAULT 0, reasoningOutputTokens INTEGER NOT NULL DEFAULT 0,
                    totalTokens INTEGER NOT NULL DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS usage_attempts_story ON usage_attempts(story, chapter, started);
                CREATE INDEX IF NOT EXISTS usage_calls_attempt ON usage_calls(attempt, started);
            """)
            db.execute("UPDATE usage_attempts SET state = 'interrupted' WHERE state = 'running'")
            db.execute("UPDATE usage_calls SET state = 'interrupted' WHERE state = 'running'")

    def start(self, job, scope, step, title, started):
        key = uuid4().hex
        with self.store.db() as db:
            db.execute("""INSERT INTO usage_attempts (id, job, story, chapter, scope, step, title, kind, started, state)
                          VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'running')""",
                       (key, job["id"], job["story"], job["chapter"], scope, step, title, job["kind"], started))
        return key

    def finish(self, key, state, ended):
        with self.store.db() as db:
            db.execute("UPDATE usage_attempts SET state = ?, ended = ? WHERE id = ?", (state, ended, key))

    def saved(self, key):
        with self.store.db() as db:
            db.execute("UPDATE usage_attempts SET saved = saved + 1 WHERE id = ?", (key,))

    def start_call(self, attempt, account, options, operation):
        key = uuid4().hex
        with self.store.db() as db:
            db.execute("""INSERT INTO usage_calls (id, attempt, account, accountLabel, model, effort, operation, started, state)
                          VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'running')""",
                       (key, attempt, account.get("id", "unknown"), account.get("label", "Chưa xác định"),
                        options.get("model", ""), options.get("effort", ""), operation, time.time()))
        return key

    def observe(self, key, usage, model):
        fields = ", ".join(f"{field} = ?" for field in USAGE_FIELDS)
        with self.store.db() as db:
            db.execute(f"UPDATE usage_calls SET {fields}, model = COALESCE(?, model) WHERE id = ?",
                       (*(usage.get(field, 0) for field in USAGE_FIELDS), model or None, key))

    def finish_call(self, key, state):
        with self.store.db() as db:
            db.execute("UPDATE usage_calls SET state = ?, ended = ? WHERE id = ?", (state, time.time(), key))

    def set_call_model(self, key, model):
        with self.store.db() as db:
            db.execute("UPDATE usage_calls SET model = ? WHERE id = ?", (model, key))

    def list(self, query):
        clauses, args, call_clauses, call_args = [], [], [], []
        for field in ("story", "chapter", "scope", "step", "state"):
            if value := query.get(field):
                clauses.append(f"a.{field} = ?")
                args.append(int(value) if field == "chapter" else value)
        for field, sign in (("from", ">="), ("until", "<")):
            if value := query.get(field):
                clauses.append(f"a.started {sign} ?")
                args.append(float(value))
        for field in ("model", "account"):
            if value := query.get(field):
                call_clauses.append(f"{field} = ?")
                call_args.append(value)
        if call_clauses:
            clauses.append("c.attempt IS NOT NULL")
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        calls_where = " WHERE " + " AND ".join(call_clauses) if call_clauses else ""
        token_sums = ", ".join(f"SUM({field}) AS {field}" for field in USAGE_FIELDS)
        token_select = ", ".join(f"COALESCE(c.{field}, 0) AS {field}" for field in USAGE_FIELDS)
        statement = f"""WITH c AS (
                           SELECT attempt, COUNT(*) AS calls, {token_sums},
                                  GROUP_CONCAT(DISTINCT NULLIF(model, '')) AS models,
                                  GROUP_CONCAT(DISTINCT accountLabel) AS accounts
                           FROM usage_calls {calls_where} GROUP BY attempt
                        ), result AS (
                           SELECT a.*, COALESCE(a.ended, CASE WHEN a.state = 'running' THEN ? END) - a.started AS duration,
                                  COALESCE(c.calls, 0) AS calls, {token_select}, c.models, c.accounts
                           FROM usage_attempts a LEFT JOIN c ON c.attempt = a.id {where}
                        ) """
        sort = {"start": "started", "end": "ended", "duration": "duration", "tokens": "totalTokens"}.get(
            query.get("sort"), "started")
        order = "ASC" if query.get("order") == "asc" else "DESC"
        page = max(1, min(int(query.get("page", 1)), 100000))
        size = 30
        params = (*call_args, time.time(), *args)
        with self.store.db() as db:
            summary = dict(db.execute(f"{statement} SELECT COUNT(*) AS count, {token_sums} FROM result", params).fetchone())
            rows = db.execute(f"{statement} SELECT * FROM result ORDER BY {sort} {order} NULLS LAST, started DESC, id "
                              "LIMIT ? OFFSET ?", (*params, size, (page - 1) * size))
            return {
                "rows": [dict(row) for row in rows], "summary": summary, "page": page, "pageSize": size,
                "models": [row[0] for row in db.execute("SELECT DISTINCT model FROM usage_calls WHERE model <> '' ORDER BY model")],
                "accounts": [dict(row) for row in db.execute("""
                    SELECT account AS id, MAX(accountLabel) AS label FROM usage_calls GROUP BY account ORDER BY label
                """)],
                "steps": [dict(row) for row in db.execute("""
                    SELECT step AS id, MAX(title) AS label FROM usage_attempts GROUP BY step ORDER BY label
                """)],
                "stories": [dict(row) for row in db.execute("""
                    SELECT DISTINCT a.story AS id, COALESCE(s.title, a.story) AS label
                    FROM usage_attempts a LEFT JOIN stories s ON s.id = a.story ORDER BY label
                """)],
            }

    def calls(self, key):
        with self.store.db() as db:
            if not db.execute("SELECT 1 FROM usage_attempts WHERE id = ?", (key,)).fetchone():
                raise StoryError("Không tìm thấy lượt chạy.")
            return [dict(row) for row in db.execute("SELECT * FROM usage_calls WHERE attempt = ? ORDER BY started, id", (key,))]
