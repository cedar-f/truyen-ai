"""Build the offline handbook from the repository, without reading Studio data."""
import argparse
from html import escape
from pathlib import Path
import posixpath
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PAGES = [
    ("home", "Bắt đầu", HERE / "README.md"),
    ("release", "Ghi chú phát hành", ROOT / "RELEASE_NOTES.md"),
]
LABELS = (
    "Cài trên máy mới", "Vận hành ba Flow", "Kịch bản và World Bible",
    "Hình, giọng và video", "Kiến trúc", "Sao lưu và khôi phục",
    "Tích hợp API", "Xử lý sự cố", "Kiểm thử và nghiệm thu",
    "Bảo trì và phát hành", "Phiếu giao ca", "Mã nguồn và prompt",
    "Danh mục API", "Lệnh CLI", "Lược đồ SQLite", "Danh mục kiểm thử",
)
for index, label in enumerate(LABELS, 1):
    path, = HERE.glob(f"{index:02}-*.md")
    PAGES.append((f"m{index:02}", label, path))
PAGES.extend([
    ("verify", "Mã kiểm tra bản sao", HERE / "kiem_tra_ban_sao.py"),
    ("web", "Web Studio", HERE.parent / "web-studio.md"),
    ("world", "World Bible v7", HERE.parent / "world-bible.md"),
])
GROUPS = {"home": "Tổng quan", "m01": "Sản xuất", "m05": "Tiếp quản",
          "m12": "Tra cứu kỹ thuật", "web": "Tài liệu đối chiếu"}
KEYS = {path.relative_to(ROOT).as_posix(): key for key, _, path in PAGES}

START = """<!doctype html>
<html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>Truyện AI Studio • Sổ tay bàn giao v8</title>
<style>
*{box-sizing:border-box}
body{--ink:#162b36;--teal:#096b61;--rail:294px;color:var(--ink);margin:0;background:#f5f5f0;
font:16px/1.66 "Segoe UI",Arial,sans-serif;overflow-wrap:anywhere}
aside{position:fixed;top:0;bottom:0;left:0;width:var(--rail);padding:26px 20px 40px;
background:#132f37;color:#eef4ef;overflow-y:auto;z-index:4;scrollbar-color:#52727a #132f37}
.brand{font:600 24px/1.3 Georgia,serif;margin-bottom:3px}
aside small{color:#b9d8d0}
#search{display:block;width:100%;border:1px solid #67868b;color:inherit;background:#203f47;
font:inherit;font-size:15px;border-radius:6px;padding:10px 12px;margin:20px 0 6px}
#search::placeholder{color:#d2e2e3}
#count{display:block;font-size:13px;min-height:1.5em}
nav strong{display:block;font-size:11px;letter-spacing:.14em;color:#e7be80;
text-transform:uppercase;margin:20px 10px 6px}
nav a{display:block;color:#d6e4e5;text-decoration:none;font-size:14px;padding:6px 10px;border-radius:5px}
nav a span{font:12px Consolas,monospace;display:inline-block;width:27px;color:#92cdc4}
nav a:hover,nav a[aria-current]{background:#26535a;color:white}
[hidden]{display:none!important}
header{position:sticky;top:0;z-index:2;background:#fff;border-bottom:1px solid #d9e2e0;
display:flex;align-items:center;gap:12px;padding:12px 4vw;margin-left:var(--rail)}
header span{margin-right:auto;font-size:14px;font-weight:600;letter-spacing:.03em}
button{padding:7px 13px;background:white;border:1px solid #c5d4d3;border-radius:5px;color:var(--teal);
font:600 14px "Segoe UI",Arial,sans-serif;cursor:pointer}
button:hover{background:#ecf5f4}
#menu{display:none}
main{margin-left:var(--rail);padding:0 4vw 10vh}
article{max-width:960px;margin:auto;padding:46px 0;scroll-margin-top:64px}
article+article{border-top:2px solid #cedbd8}
.kicker{color:var(--teal);font-size:12px;font-weight:700;letter-spacing:.13em;text-transform:uppercase}
h1,h2,h3{line-height:1.3;letter-spacing:-.022em}
h1{font:600 clamp(30px,3vw,44px)/1.2 Georgia,serif;margin:12px 0 24px}
h2{scroll-margin-top:75px;font-size:24px;margin:38px 0 14px}
h3{font-size:19px;margin:28px 0 10px}
li{margin:6px 0}
ul,ol{padding-left:1.6em}
blockquote{margin:20px 0;padding:3px 18px;background:#e4efeb;border-left:3px solid var(--teal)}
article a{color:#04675f;text-underline-offset:3px}
article a:hover{color:#8a431d}
code{font: .9em/1.5 Consolas,monospace;color:#124d55;background:#e4eceb;padding:.1em .24em;border-radius:3px}
pre{overflow:auto;padding:18px;background:#152f38;border-radius:7px;max-width:100%}
pre code{background:none;color:#e9f5f1;padding:0}
.grid{max-width:100%;overflow:auto;margin:1.2em 0;border-radius:7px;border:1px solid #d6e0de}
table{border-collapse:collapse;background:white;width:100%;font-size:14px;line-height:1.55}
th,td{text-align:left;padding:11px 13px;vertical-align:top;border-bottom:1px solid #dfe7e5;min-width:110px}
th{background:#deebe7;color:#143f41}
tr:nth-child(even) td{background:#f9fbfa}
td:first-child{font-weight:500}
td code{font-size:13px}
footer{display:flex;justify-content:space-between;font-size:14px;gap:24px;margin-top:30px}
@media(max-width:900px){
 body{--rail:0px;font-size:15px}
 #menu{display:block}
 aside{display:none;top:58px;width:min(345px,100%);box-shadow:10px 18px 20px #0e26232a}
 body.open aside{display:block}
 header{height:58px}
 article{padding:32px 0}
 table{min-width:610px}
}
@media(max-width:480px){header span{font-size:12px}header{gap:6px}button{font-size:13px;padding:7px 9px}}
@media print{
 body{--rail:0px;background:white;font-size:10pt}
 main{padding:0}
 aside,header,footer{display:none}
 article{break-before:page;padding:0}
 article:first-child{break-before:auto}
 h1,h2,h3,tr{break-inside:avoid}
 h1,h2,h3{break-after:avoid}
 table{min-width:0;font-size:9pt}
 th,td{min-width:0;padding:4pt}
 td code{font-size:8pt}
 pre,pre code{white-space:pre-wrap;color:#162b36;background:white;overflow-wrap:anywhere}
 .grid,pre{overflow:visible}
}
</style></head><body>
<aside id="rail"><div class="brand">Truyện AI Studio</div><small>Hồ sơ bàn giao · 8.0.0</small>
<input type="search" id="search" placeholder="Tìm trong sổ tay" aria-label="Lọc mục theo nội dung">
<small id="count" role="status"></small><nav aria-label="Mục lục">"""

MIDDLE = """</nav></aside>
<header><button id="menu" aria-controls="rail" aria-expanded="false">Mục lục</button>
<span>Sổ tay v8 · 16/12/2026</span><button onclick="window.print()">In sổ tay</button></header><main>"""

END = """</main><script>
const q = selector => document.querySelector(selector);
const menu = q('#menu'), search = q('#search'), links = [...document.querySelectorAll('nav a')];
const normalize = s => s.normalize('NFD').replace(/[\\u0300-\\u036f]/g,'').toLowerCase().replaceAll('đ','d');
const pages = links.map(a=>q(a.hash));
const index = pages.map((p,i)=>normalize(links[i].textContent+' '+p.textContent));
function toggle(flag){document.body.classList.toggle('open',flag);menu.setAttribute('aria-expanded',String(flag))}
menu.onclick=()=>toggle(!document.body.classList.contains('open'));
document.addEventListener('keydown',e=>{if(e.key==='Escape')toggle(false)});
document.addEventListener('click',e=>{if(!e.target.closest('aside,#menu')||e.target.closest('a'))toggle(false)});
function filter(){
  const words=normalize(search.value).trim().split(/\\s+/);
  links.forEach((a,i)=>a.hidden=!words.every(w=>index[i].includes(w)));
  document.querySelectorAll('nav div').forEach(g=>g.hidden=!g.querySelector('a:not([hidden])'));
  const n=links.filter(a=>!a.hidden).length;
  q('#count').textContent=search.value?(n?n+' mục phù hợp · Ctrl+F để tìm dòng':'Không thấy mục phù hợp'):'Tra cứu không cần dấu';
}
search.oninput=filter;filter();
let active;
function mark(){
  const p=pages.findLast(p=>p.getBoundingClientRect().top<=110)||pages[0];
  if(p===active)return;
  active=p;
  links.forEach(a=>a.hash==='#'+p.id?a.setAttribute('aria-current','location'):a.removeAttribute('aria-current'));
}
window.addEventListener('scroll',mark,{passive:true});mark();
</script></body></html>"""


def content(key, path):
    source = path.read_text(encoding="utf-8")
    if path.suffix == ".py":
        return ("<h1>Kiểm tra bản sao</h1><p>Mã nguồn của "
                "<code>docs/ban-giao-v8/kiem_tra_ban_sao.py</code>. "
                "Xem hướng dẫn sử dụng tại <a href=\"#m06\">mục 06</a>.</p>"
                f"<pre><code>{escape(source)}</code></pre>")
    md = MarkdownIt("commonmark", {"html": False}).enable("table")
    tokens = md.parse(source)
    redirects = {
        ("docs/van-hanh.md", "cài-đặt-và-khởi-chạy"): "m01",
        ("docs/van-hanh.md", "sao-lưu-và-khôi-phục-dữ-liệu"): "m06",
        ("docs/kien-truc.md", "kế-thừa-và-sửa-từng-phần"): "m05",
        ("docs/huong-dan.md", "dùng-hn-ngọc-huyền-của-vbee"): "m04",
        ("docs/tich-hop.md", ""): "m07",
        ("docs/web-studio.md", "chatgpt-và-model"): "web-model",
    }
    for i, node in enumerate(tokens):
        if key == "web" and node.type == "heading_open" and tokens[i + 1].content == "ChatGPT và model":
            node.attrSet("id", "web-model")
        if node.type != "inline":
            continue
        for t in node.children:
            if t.type == "image":
                raise ValueError(f"Không nhúng tài nguyên ngoài trong {path.name}")
            if t.type == "link_open":
                href = urlsplit(t.attrGet("href"))
                target = posixpath.normpath(posixpath.join(
                    path.parent.relative_to(ROOT).as_posix(), unquote(href.path)
                )) if href.path else path.relative_to(ROOT).as_posix()
                dest = redirects.get((target, unquote(href.fragment))) if href.fragment or target not in KEYS else KEYS[target]
                if not dest or href.scheme or href.netloc:
                    raise ValueError(f"Liên kết thiếu đích ở {path.name}: {target}")
                t.attrSet("href", "#" + dest)
    html = md.renderer.render(tokens, md.options, {})
    return html.replace("<table>", '<div class="grid"><table>').replace("</table>", "</table></div>")


def build():
    nav, body = [], []
    for i, (key, name, path) in enumerate(PAGES):
        if key in GROUPS:
            section = GROUPS[key]
            if i:
                nav.append("</div>")
            nav.append(f"<div><strong>{section}</strong>")
        marker = f"<span>{key[1:]}</span>" if key.startswith("m") else ""
        nav.append(f'<a href="#{key}">{marker}{name}</a>')
        body.append(f'<article id="{key}"><div class="kicker">{section} &nbsp; / &nbsp; {name}</div>')
        body.append(content(key, path))
        following = PAGES[(i + 1) % len(PAGES)]
        body.append(f'<footer><a href="#home">↑ Đầu sổ tay</a>'
                    f'<a href="#{following[0]}">{following[1]} →</a></footer></article>')
    return "\n".join([START, *nav, "</div>", MIDDLE, *body, END])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Tệp .html mới")
    dest = parser.parse_args().output
    if dest.suffix.lower() != ".html":
        parser.error("Cần đường dẫn tệp HTML")
    result = build()
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(result)
    print(f"Đã tạo {len(PAGES)} mục tại {dest}")
