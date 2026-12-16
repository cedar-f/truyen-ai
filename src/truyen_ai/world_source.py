"""Index a reference EPUB locally without importing its chapters as production scripts."""
from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
import posixpath
import re
import sqlite3
import unicodedata
from urllib.parse import unquote
from xml.etree import ElementTree
from zipfile import ZipFile

from .store import StoryError, digest
from .world_bible import folder, _terms, phrase


class Passage(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tag = ""
        self.parts = []
        self.title = ""
        self.lines = []

    def handle_starttag(self, tag, attrs):
        if tag in ("p", "h1", "h2", "h3", "h4", "h5", "title"):
            self.tag, self.parts = tag, []

    def handle_data(self, text):
        if self.tag:
            self.parts.append(text)

    def handle_endtag(self, tag):
        if tag != self.tag:
            return
        text = unicodedata.normalize("NFC", " ".join("".join(self.parts).split()))
        if text and tag == "p":
            self.lines.append(text)
        elif text:
            self.title = text
        self.tag = ""


def sections(file):
    with ZipFile(file) as book:
        if len(book.filelist) > 50000 or sum(i.file_size for i in book.filelist)>500_000_000:
            raise StoryError("Tệp EPUB vượt giới hạn đọc cục bộ.")
        def data(path):
            if book.getinfo(path).file_size > 10_000_000:
                raise StoryError("Một mục EPUB quá lớn.")
            return book.read(path)
        package = ElementTree.fromstring(data("META-INF/container.xml")).find(".//{*}rootfile")
        opf = package.attrib["full-path"]
        root = ElementTree.fromstring(data(opf))
        entries = {i.get("id"): i.get("href") for i in root.findall(".//{*}manifest/{*}item")}
        for i in root.findall(".//{*}spine/{*}itemref"):
            href = unquote(entries[i.get("idref")].split("#")[0])
            path = posixpath.normpath(posixpath.join(posixpath.dirname(opf), href))
            if not path.lower().endswith((".html",".xhtml",".htm")):
                continue
            part = Passage()
            part.feed(data(path).decode("utf-8-sig"))
            if part.lines and part.title:
                match = re.match(r"^(?:chương|chapter)\s*(\d+)\b", part.title, re.I)
                yield path, part.title, int(match[1]) if match else None, part.lines


def index(run, file, *, name=""):
    path = folder(run)/"source.sqlite3"
    path.parent.mkdir(exist_ok=True, parents=True)
    db = sqlite3.connect(path)
    try:
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS books(name, hash)")
            db.execute("CREATE TABLE IF NOT EXISTS chapters(seq INTEGER PRIMARY KEY,title,number,path)")
            db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS passages USING fts5(text, seq UNINDEXED, line UNINDEXED)")
            db.execute("DELETE FROM books")
            db.execute("DELETE FROM chapters")
            db.execute("DELETE FROM passages")
            db.execute("INSERT INTO books VALUES(?,?)", (name or Path(file).name, digest(Path(file).read_bytes())))
            for seq,(member,title,number,lines) in enumerate(sections(file),1):
                db.execute("INSERT INTO chapters VALUES(?,?,?,?)", (seq,title,number,member))
                db.executemany("INSERT INTO passages VALUES(?,?,?)",
                               ((line,seq,i) for i,line in enumerate(lines,1)))
            if not db.execute("SELECT 1 FROM chapters").fetchone():
                raise StoryError("Không tìm thấy nội dung chương trong EPUB.")
    finally:
        db.close()
    return search(run)


def search(run, query="", *, inclusive=False, exact=False):
    path = folder(run)/"source.sqlite3"
    if not path.exists():
        return {}
    db = sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        stats = dict(db.execute("""SELECT count(*) AS chapters, count(DISTINCT number) AS numbered,
                                 (SELECT name FROM books) AS name FROM chapters""").fetchone())
        stats["matches"] = []
        if terms := (phrase(query) if exact else _terms(query)):
            # Require both the spine order and printed number to be safe. Exclude ambiguous headings.
            cutoff = run.number if inclusive else run.number-1
            sql = """SELECT c.title,c.number,c.path,p.line,p.text FROM passages p
                     JOIN chapters c ON p.seq=c.seq WHERE passages MATCH ? AND c.seq<=? AND c.number<=?
                     AND c.number IN (SELECT number FROM chapters GROUP BY number HAVING count(*)=1)
                     ORDER BY rank LIMIT 4"""
            stats["matches"] = [dict(row, text=row["text"][:500]) for row in db.execute(sql,(terms,cutoff,cutoff))]
        return stats
    finally:
        db.close()


def book_hash(run):
    path = folder(run) / "source.sqlite3"
    if not path.exists():
        return ""
    db = sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)
    try:
        return db.execute("SELECT hash FROM books").fetchone()[0]
    finally:
        db.close()


def art_passages(run, identities, *, limit=10):
    """Separate, bounded lookup for the art editor only. Never feed raw rows to story prompts."""
    path = folder(run) / "source.sqlite3"
    if not path.exists():
        return {}
    db = sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)
    # Rank descriptive passages above repeated dialogue. Keep the spine index as provenance
    # even when two sections have the same printed number or use a different translation.
    terms = " OR ".join(phrase(x) for x in (
        "mặc", "khoác", "áo", "giáp", "mão", "đội", "trang phục", "màu", "đeo", "dáng",
        "hoa văn", "pháp bảo", "hình dáng", "bên hông", "trên tay", "trang sức", "tay cầm"))
    result = {}
    try:
        for identity, aliases in list(identities.items())[:24]:
            names = list(dict.fromkeys([identity, *aliases]))[:8]
            words = " OR ".join(filter(None, (phrase(n) for n in names)))
            if not words:
                continue
            rows, used = [], set()
            for query in (f"({words}) AND ({terms})", words):
                sql = """SELECT seq,number,line,text FROM passages JOIN chapters USING(seq)
                         WHERE passages MATCH ? ORDER BY rank,seq,line LIMIT ?"""
                for seq, number, line, text in db.execute(sql, (query,limit*5)):
                    if seq in used or len(rows)>=limit:
                        continue
                    match = next((n for n in names if n and n.casefold() in text.casefold()), None)
                    if match is None:
                        continue
                    start = max(0, text.casefold().find(match.casefold())-160)
                    rows.append(dict(id=f"{seq}.{line}", chapter=number, text=text[start:start+420]))
                    used.add(seq)
                if len(rows)>=limit:
                    break
            if rows:
                result[identity] = rows
    finally:
        db.close()
    return result

def parallel_passages(run, text, *, limit=4):
    """Conservative, chapter-local comparison. Never use an unrelated work as canon."""
    from .world_bible import settings
    cfg = settings(run)
    path = folder(run) / "source.sqlite3"
    if (not path.is_file() or cfg["mode"] not in ("retelling", "source", "adaptation")
            or cfg["inheritance"] == "none" or cfg["policy"] == "incremental"):
        return []
    def pairs(s):
        words = re.findall(r"\w+", unicodedata.normalize("NFC",s).casefold())
        return set(zip(words,words[1:]))
    keys = pairs(text)
    if len(keys)<5:
        return []
    db = sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)
    try:
        chapters = db.execute("SELECT seq FROM chapters WHERE number=?",(run.number,)).fetchall()
        if chapters != [(run.number,)]:
            return []
        matches = []
        for line, excerpt in db.execute("SELECT line,text FROM passages WHERE seq=?", (run.number,)):
            if len(excerpt)>2400:
                continue
            candidates = pairs(excerpt)
            hits = len(candidates & keys)
            if hits >= 5 and hits >= .16*len(candidates):
                matches.append((hits,line,excerpt))
        return [dict(chapter=run.number,line=n,text=s) for _,n,s in sorted(matches,reverse=True)[:limit]]
    finally:
        db.close()
