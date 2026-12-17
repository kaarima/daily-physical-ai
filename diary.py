#!/usr/bin/env python3
"""My illustrated learning diary.

  python diary.py new robotics "Why my robot arm overshoots"   start today's page
  python diary.py new university "SMV" "Kalman criterion"       same, for a course
  python diary.py preview                                      build pages, no push
  python diary.py save                                         build, commit, push
  python diary.py pdf 2027-01                                  build a month's booklet
"""
import datetime
import json
import pathlib
import re
import subprocess
import sys
import unicodedata
from functools import lru_cache

try:
    from PIL import Image, ImageDraw, ImageFont, ImageOps
except ImportError:
    sys.exit("Pillow is missing. Run: python -m pip install -r requirements.txt")

ROOT = pathlib.Path(__file__).resolve().parent
DIARY, BOOKS, FONTS = ROOT / "diary", ROOT / "booklets", ROOT / "fonts"
CONFIG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
TOPICS = CONFIG["topics"]
SECTIONS = ["I learned", "It clicked when", "Exam trap", "Still confused by"]
IMAGES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
W, H, M = 1080, 1350, 80
PAPER, INK, SOFT = "#FBF7EE", "#2B2A28", "#77736A"
IN_README = 30
START, END = "<!-- diary:start -->", "<!-- diary:end -->"
CPP = """// {title}
// Link:
// Time: O()  Space: O()

#include <bits/stdc++.h>
using namespace std;

int main() {{
}}
"""


class Entry:
    def __init__(self, folder):
        self.folder = folder
        self.date = datetime.date.fromisoformat(folder.name[:10])
        text = (folder / "entry.md").read_text(encoding="utf-8-sig")
        title = re.search(r"^# (.+)$", text, re.M)
        topic = re.search(r"^Topic: *(\S+)", text, re.M)
        self.title = title.group(1).strip() if title else ""
        self.topic = topic.group(1) if topic else ""
        course = re.search(r"^Course: *(.+)$", text, re.M)
        self.course = course.group(1).strip() if course else ""
        self.notes = {}
        for name in SECTIONS:
            m = re.search(rf"^## {name}[ \t]*$(.*?)(?=^## |\Z)", text, re.M | re.S)
            self.notes[name] = " ".join(m.group(1).split()) if m else ""
        self.images = sorted(p for p in folder.iterdir()
                             if p.suffix.lower() in IMAGES and p.name != "page.jpg")
        self.page = folder / "page.jpg"

    def problems(self):
        found = []
        if not self.title:
            found.append("the title is missing")
        if self.topic not in TOPICS:
            found.append("unknown topic, use one of: " + ", ".join(TOPICS))
        if self.topic == "university" and not self.course:
            found.append('add a "Course: ..." line under the topic')
        if not self.notes["I learned"]:
            found.append('"I learned" is empty')
        if not self.images:
            found.append("no picture yet (.png, .jpg, .webp or .gif)")
        return found


def rel(path):
    return path.relative_to(ROOT).as_posix()


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True,
                          text=True, encoding="utf-8").stdout


def load():
    folders = sorted(p.parent for p in DIARY.glob("????-??-??-*/entry.md"))
    return [Entry(f) for f in folders]


def day_numbers(entries):
    days = sorted({e.date for e in entries})
    return {d: i for i, d in enumerate(days, 1)}


# ---------- drawing ----------

@lru_cache(None)
def font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


@lru_cache(None)
def has_glyph(name, ch):
    f = font(name, 40)
    return ch.isspace() or bytes(f.getmask(ch)) != bytes(f.getmask("\uffff"))


def pick(name, size, word):
    """Fall back to DejaVu for math symbols the main font does not have."""
    ok = all(has_glyph(name, c) for c in word)
    return font(name, size) if ok else font("DejaVuSans.ttf", int(size * 0.85))


def wrap(text, name, size, width):
    lines, line, used = [], [], 0
    space = font(name, size).getlength(" ")
    for word in text.split():
        pieces = [word]
        while pick(name, size, pieces[-1]).getlength(pieces[-1]) > width:
            last, n = pieces.pop(), 1
            while pick(name, size, last).getlength(last[:n + 1]) <= width:
                n += 1
            pieces += [last[:n], last[n:]]
        for piece in pieces:
            w = pick(name, size, piece).getlength(piece)
            if line and used + space + w > width:
                lines.append(line)
                line, used = [], 0
            used += w + (space if line else 0)
            line.append(piece)
    return lines + [line] if line else lines


def write(draw, x, y, lines, name, size, step, color):
    for line in lines:
        cx = x
        for word in line:
            f = pick(name, size, word)
            draw.text((cx, y + size), word, font=f, fill=color, anchor="ls")
            cx += f.getlength(word) + font(name, size).getlength(" ")
        y += step
    return y


def open_image(path):
    try:
        with Image.open(path) as im:
            im = ImageOps.exif_transpose(im).convert("RGBA")
    except OSError:
        sys.exit(f"Cannot read {rel(path)}. Export it as JPG or PNG and try again.")
    flat = Image.new("RGB", im.size, "white")
    flat.paste(im, mask=im.getchannel("A"))
    return flat


def paste_photo(page, im, box):
    """Fit an image in the box, with a thin white frame."""
    x, y, w, h = box
    scale = min((w - 28) / im.width, (h - 28) / im.height)
    im = im.resize((max(1, round(im.width * scale)), max(1, round(im.height * scale))),
                   Image.LANCZOS)
    fx, fy = x + (w - im.width - 28) // 2, y + (h - im.height - 28) // 2
    ImageDraw.Draw(page).rectangle(
        (fx, fy, fx + im.width + 27, fy + im.height + 27), fill="white", outline="#DDD6C6", width=2)
    page.paste(im, (fx + 14, fy + 14))


def render(entry, day):
    page = Image.new("RGB", (W, H), PAPER)
    draw = ImageDraw.Draw(page)
    color, inner = TOPICS[entry.topic], W - 2 * M
    draw.rectangle((0, 0, W, 18), fill=color)

    small = font("Nunito-Medium.ttf", 30)
    d = entry.date
    draw.text((M, 92), f"Day {day}  ·  {d.day} {d:%B %Y}", font=small, fill=SOFT, anchor="ls")
    label = entry.course or entry.topic.replace("-", " ")
    size = 30
    while font("Nunito-Medium.ttf", size).getlength(label) > 480 and size > 16:
        size -= 2
    draw.text((W - M, 92), label, font=font("Nunito-Medium.ttf", size), fill=color, anchor="rs")

    size = 92
    title = wrap(entry.title, "Caveat-Bold.ttf", size, inner)
    while len(title) > 2 and size > 50:
        size -= 6
        title = wrap(entry.title, "Caveat-Bold.ttf", size, inner)
    top = write(draw, M, 112, title, "Caveat-Bold.ttf", size, int(size * 0.95), INK) + 36

    for body in range(34, 23, -2):
        step, head = int(body * 1.4), body + 14
        blocks = [(n, wrap(t, "Nunito-Medium.ttf", body, inner))
                  for n, t in entry.notes.items() if t]
        need = sum(head + 10 + step * len(lines) + 22 for _, lines in blocks)
        space = H - 50 - need - top
        if space >= 480:
            break
    if space < 380:
        sys.exit(f"{rel(entry.folder)}: too much text for one page. Shorten your notes or title.")

    photos = [open_image(p) for p in entry.images[:2]]
    gap, tall = 24, space - 30
    beside = (inner - gap * (len(photos) - 1)) // len(photos)
    stacked = (tall - gap * (len(photos) - 1)) // len(photos)

    def area(w, h):
        scales = [min((w - 28) / im.width, (h - 28) / im.height) for im in photos]
        return sum(s * s * im.width * im.height for s, im in zip(scales, photos))

    side_by_side = area(beside, tall) >= area(inner, stacked)
    for i, im in enumerate(photos):
        box = ((M + i * (beside + gap), top, beside, tall) if side_by_side
               else (M, top + i * (stacked + gap), inner, stacked))
        paste_photo(page, im, box)

    y = top + space
    for name, lines in blocks:
        draw.text((M, y + head - 10), name, font=font("Caveat-Bold.ttf", head),
                  fill=color, anchor="ls")
        y = write(draw, M, y + head + 2, lines, "Nunito-Medium.ttf", body, step, INK) + 30
    page.save(entry.page, quality=90, subsampling=0)


def clean_photo(path):
    """Shrink big photos and drop hidden data such as GPS location."""
    if path.suffix.lower() == ".gif":
        return
    with Image.open(path) as im:
        dirty = bool(im.getexif()) or max(im.size) > 2000 or any(
            k in im.info for k in ("xmp", "XML:com.adobe.xmp", "comment", "photoshop"))
        if not dirty:
            return
        im = ImageOps.exif_transpose(im)
        mode = "RGBA" if "A" in im.getbands() or "transparency" in im.info else "RGB"
        im = im.convert(mode)
    im.thumbnail((2000, 2000), Image.LANCZOS)
    bare = Image.new(im.mode, im.size)
    bare.paste(im)
    if path.suffix.lower() in (".jpg", ".jpeg"):
        bare.convert("RGB").save(path, quality=88)
    else:
        bare.save(path)


# ---------- booklet and README ----------

def booklet(month, entries):
    chosen = [e for e in entries if f"{e.date:%Y-%m}" == month]
    if not chosen:
        sys.exit(f"No pages for {month}. Use the format 2027-01.")
    cover = Image.new("RGB", (W, H), PAPER)
    draw = ImageDraw.Draw(cover)
    draw.rectangle((0, 0, W, 18), fill=INK)
    size = 130
    while font("Caveat-Bold.ttf", size).getlength(CONFIG["title"]) > W - 2 * M and size > 40:
        size -= 6
    draw.text((M, 600), CONFIG["title"], font=font("Caveat-Bold.ttf", size), fill=INK, anchor="ls")
    draw.text((M, 680), f"{chosen[0].date:%B %Y}", font=font("Nunito-Medium.ttf", 48), fill=SOFT, anchor="ls")
    count = f"{len(chosen)} page" + ("s" if len(chosen) > 1 else "")
    draw.text((M, 740), count, font=font("Nunito-Medium.ttf", 34), fill=SOFT, anchor="ls")
    pages = [open_image(e.page) for e in chosen]
    BOOKS.mkdir(exist_ok=True)
    out = BOOKS / f"{month}.pdf"
    cover.save(out, save_all=True, append_images=pages, resolution=130)
    print(f"Built {rel(out)}")


def esc(text):
    return (text.replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def update_readme(entries, days):
    out = []
    latest = entries[::-1][:IN_README]
    if latest:
        out.append("<table>")
        for i in range(0, len(latest), 3):
            out.append("<tr>")
            for e in latest[i:i + 3]:
                link, t = rel(e.folder), esc(e.title)
                out.append(f'<td width="33%" valign="top"><a href="{link}">'
                           f'<img src="{link}/page.jpg" alt="{t}"></a><br>'
                           f"<b>Day {days[e.date]}</b> · {t}</td>")
            out.append("</tr>")
        out.append("</table>")
    books = sorted(BOOKS.glob("*.pdf"), reverse=True)
    if books:
        out += ["", "**Monthly booklets:** " +
                " · ".join(f"[{b.stem}]({rel(b)})" for b in books)]
    if len(entries) > IN_README:
        out += ["", f"[See all {len(entries)} pages](diary)"]
    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    if text.count(START) != 1 or text.count(END) != 1:
        sys.exit(f"README.md must contain {START} and {END} once each.")
    head, tail = text.split(START)[0], text.split(END)[1]
    readme.write_text(head + START + "\n" + "\n".join(out) + "\n" + END + tail, encoding="utf-8")


def update_site(entries, days):
    """Write the data that index.html displays."""
    data = {
        "config": CONFIG,
        "entries": [{
            "id": e.folder.name, "date": e.date.isoformat(), "day": days[e.date],
            "topic": e.topic, "course": e.course, "title": e.title, "page": rel(e.page),
            "notes": [[n, t] for n, t in e.notes.items() if t],
            "files": [rel(p) for p in sorted(e.folder.iterdir())
                      if p.is_file() and p.name not in ("entry.md", "page.jpg")
                      and not p.name.startswith(".")],
        } for e in entries[::-1]],
        "booklets": [rel(b) for b in sorted(BOOKS.glob("*.pdf"), reverse=True)],
    }
    (ROOT / "data.js").write_text(
        "window.DIARY = " + json.dumps(data, indent=1) + ";\n", encoding="utf-8")


# ---------- commands ----------

def new(topic, title, course=""):
    if topic not in TOPICS:
        sys.exit("Topics: " + ", ".join(TOPICS))
    plain = unicodedata.normalize("NFKD", f"{course} {title}".lower())
    plain = "".join(c for c in plain if not unicodedata.combining(c))
    slug = re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:60].strip("-")
    if not slug:
        sys.exit("The title needs at least one letter or digit (a-z, 0-9).")
    folder = DIARY / f"{datetime.date.today().isoformat()}-{slug}"
    if folder.exists():
        sys.exit(f"Already exists: {rel(folder)}")
    folder.mkdir(parents=True)
    names = [n for n in SECTIONS if course or n != "Exam trap"]
    body = "\n".join(f"## {name}\n\n" for name in names)
    head = f"Topic: {topic}\n" + (f"Course: {course}\n" if course else "")
    (folder / "entry.md").write_text(f"# {title}\n\n{head}\n{body}", encoding="utf-8")
    if topic == "leetcode":
        (folder / "solution.cpp").write_text(CPP.format(title=title), encoding="utf-8")
    print(f"Created {rel(folder)}\n1. Fill in entry.md\n2. Put one or two pictures in the folder"
          "\n3. python diary.py preview, then python diary.py save")


def build():
    entries = load()
    if not entries:
        sys.exit('No pages yet. Start with: python diary.py new robotics "My title"')
    bad = [(e, e.problems()) for e in entries if e.problems()]
    if bad:
        sys.exit("Finish these first:\n" + "\n".join(
            f"  {rel(e.folder)}: {'; '.join(p)}" for e, p in bad))
    days = day_numbers(entries)
    changed = [c[3:] for c in git("status", "--porcelain", "-z", "-uall", "--", "diary").split("\0")]
    for e in entries:
        if not e.page.exists() or any(c.startswith(rel(e.folder) + "/") for c in changed):
            render(e, days[e.date])
            for p in e.images:
                clean_photo(p)
            print(f"Built {rel(e.page)}")
    this_month = f"{datetime.date.today():%Y-%m}"
    for month in sorted({f"{e.date:%Y-%m}" for e in entries}):
        if month < this_month and not (BOOKS / f"{month}.pdf").exists():
            booklet(month, entries)
    update_readme(entries, days)
    update_site(entries, days)
    return entries


def save():
    entries = build()
    git("add", "-A")
    added = git("diff", "--cached", "--name-only", "-z", "--diff-filter=A").split("\0")
    names = [f"{e.course or e.topic}: {e.title}" for e in entries if rel(e.folder / "entry.md") in added]
    if git("status", "--porcelain").strip():
        git("commit", "-m", ", ".join(names) or "Update diary")
    git("push", "-u", "origin", "HEAD")
    print("Pushed.")


def main(args):
    if args[:2] == ["new", "university"]:
        if len(args) != 4:
            sys.exit('For a course: python diary.py new university "SMV" "Kalman criterion"')
        new("university", args[3], args[2])
    elif len(args) == 3 and args[0] == "new":
        new(args[1], args[2])
    elif args == ["preview"]:
        build()
        print("Open index.html to check the website. Nothing was pushed.")
    elif args == ["save"]:
        save()
    elif len(args) == 2 and args[0] == "pdf":
        entries = build()
        booklet(args[1], entries)
        update_readme(entries, day_numbers(entries))
        update_site(entries, day_numbers(entries))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except subprocess.CalledProcessError as e:
        sys.exit(e.stderr or e.stdout)
