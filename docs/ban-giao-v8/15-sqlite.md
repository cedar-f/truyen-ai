# 15 · Lược đồ SQLite

Trích DDL từ sqlite_master theo cấu trúc đang vận hành. Không chứa hàng dữ liệu hoặc thông tin đăng nhập. Dùng để đối chiếu trên bản sao. Không chạy lại các đoạn DDL lên data hiện hữu. Bỏ qua bảng phụ FTS5, chỉ mục tự động và bảng hệ thống. Phiên bản khác có thể có thêm cột khi Store mở cơ sở dữ liệu.

## project.sqlite3

```sql
CREATE TABLE chapters (
                    story_id TEXT NOT NULL REFERENCES stories(id),
                    number INTEGER NOT NULL CHECK (number > 0),
                    title TEXT NOT NULL, source_url TEXT NOT NULL,
                    PRIMARY KEY (story_id, number)
                );
CREATE TABLE reference_images (
                    story_id TEXT NOT NULL REFERENCES stories(id),
                    character_id TEXT NOT NULL, version INTEGER NOT NULL,
                    name TEXT NOT NULL, file TEXT NOT NULL, origin TEXT NOT NULL,
                    PRIMARY KEY (story_id, character_id, version)
                );
CREATE TABLE stories (
                    id TEXT PRIMARY KEY, title TEXT NOT NULL, style TEXT NOT NULL,
                    deleted_at REAL, style_baseline TEXT
                );
CREATE TABLE usage_attempts (
                    id TEXT PRIMARY KEY, job TEXT NOT NULL, story TEXT NOT NULL, chapter INTEGER NOT NULL,
                    scope TEXT NOT NULL, step TEXT NOT NULL, title TEXT NOT NULL, kind TEXT NOT NULL,
                    started REAL NOT NULL, ended REAL, state TEXT NOT NULL, saved INTEGER NOT NULL DEFAULT 0
                );
CREATE TABLE usage_calls (
                    id TEXT PRIMARY KEY, attempt TEXT NOT NULL REFERENCES usage_attempts(id),
                    account TEXT NOT NULL, accountLabel TEXT NOT NULL, model TEXT NOT NULL, effort TEXT NOT NULL,
                    operation TEXT NOT NULL, started REAL NOT NULL, ended REAL, state TEXT NOT NULL,
                    inputTokens INTEGER NOT NULL DEFAULT 0, outputTokens INTEGER NOT NULL DEFAULT 0,
                    cachedInputTokens INTEGER NOT NULL DEFAULT 0, reasoningOutputTokens INTEGER NOT NULL DEFAULT 0,
                    totalTokens INTEGER NOT NULL DEFAULT 0
                );
CREATE INDEX usage_attempts_story ON usage_attempts(story, chapter, started);
CREATE INDEX usage_calls_attempt ON usage_calls(attempt, started);
```

## world-bible/memory.sqlite3

```sql
CREATE TABLE documents (
          chapter INTEGER PRIMARY KEY, revision TEXT, layer TEXT, title TEXT, stamp TEXT);
CREATE TABLE facts (
          id TEXT PRIMARY KEY, chapter INTEGER, kind TEXT, subject TEXT, detail TEXT, period TEXT,
          source TEXT, position INTEGER, evidence TEXT, known_by TEXT, status TEXT, layer TEXT,
          revealed_at INTEGER, valid_until INTEGER, hidden INTEGER DEFAULT 0);
CREATE VIRTUAL TABLE search USING fts5(subject, detail, period, tokenize='unicode61 remove_diacritics 2');
CREATE INDEX by_entity ON facts(subject, kind, chapter);
CREATE INDEX by_time ON facts(chapter, position);
```

## world-bible/source.sqlite3

```sql
CREATE TABLE books(name, hash);
CREATE TABLE chapters(seq INTEGER PRIMARY KEY,title,number,path);
CREATE VIRTUAL TABLE passages USING fts5(text, seq UNINDEXED, line UNINDEXED);
```

## Liên kết và tra cứu

- `stories.id` nối với `chapters.story_id` và `usage_attempts.story`. Khóa chương gồm mã truyện và số. `usage_calls.attempt` nối `usage_attempts.id`. Job có thể có nhiều attempt. Không cộng hai lần số đã tổng hợp và số của từng call.
- `documents.chapter` cho biết revision và lớp của chương. `facts.source` trỏ mã cảnh hoặc đoạn nguồn. `position` là vị trí kể. `known_by` là JSON. `search.rowid` phải đi với `facts.rowid`. Dữ kiện ẩn hoặc chương chưa có document hợp lệ không tương đương với số bản ghi thô.
- Trong chỉ mục sách, `chapters.seq` là thứ tự, `number` là số in, `passages.seq` nối chương. Hai bảng tên chapters ở hai tệp khác nhau.
- Chỉ đọc sau khi dừng ghi. Không UPDATE/DELETE trực tiếp để sửa hiển thị.

```sql
-- project.sqlite3
SELECT story_id, count(*) AS so_chuong FROM chapters GROUP BY story_id;
SELECT chapter, step, state, count(*) FROM usage_attempts GROUP BY chapter, step, state;
-- world-bible/memory.sqlite3
SELECT chapter, layer, status, count(*) FROM facts WHERE hidden=0 GROUP BY chapter, layer, status;
SELECT count(*) FROM facts f LEFT JOIN search s ON s.rowid=f.rowid WHERE s.rowid IS NULL;
-- world-bible/source.sqlite3
SELECT number, count(*) FROM chapters GROUP BY number HAVING count(*)>1;
```
