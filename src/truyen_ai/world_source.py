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
