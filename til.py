#!/usr/bin/env python3
"""Daily learning log.

  python til.py new leetcode "Two Sum"     create today's entry from a template
  python til.py save                       update the README index, commit, push
"""
import datetime
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
TOPICS = {
    "leetcode": "cpp",
    "robotics": "md",
    "deep-learning": "md",
    "physical-ai": "md",
    "embedded": "md",
    "agents": "md",
    "papers": "md",
}
CPP = """// {title}
// Date: {date}
// Link: TODO
// Idea: TODO
// Time: O(?)  Space: O(?)

#include <bits/stdc++.h>
using namespace std;

int main() {{
    // TODO: solution + a few asserts
}}
"""
MD = """# {title}

Date: {date}

**What I learned:** TODO

**Why it matters:** TODO

**Code / math / sketch:**

**Still unclear:**
"""
START, END = "<!-- index:start -->", "<!-- index:end -->"


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True,
                          capture_output=True, text=True, encoding="utf-8").stdout


def entries():
    found = []
    for topic in TOPICS:
        for p in (ROOT / topic).glob("????-??-??-*"):
            first = p.read_text(encoding="utf-8").splitlines()[0]
            found.append((p.name[:10], topic, first.lstrip("#/ ").strip(), p))
    return sorted(found, key=lambda e: (e[0], e[1], e[2]), reverse=True)


def new(topic, title):
    if topic not in TOPICS:
        sys.exit("Topics: " + ", ".join(TOPICS))
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    if not slug:
        sys.exit("The title needs at least one letter or digit (a-z, 0-9).")
    date = datetime.date.today().isoformat()
    ext = TOPICS[topic]
    path = ROOT / topic / f"{date}-{slug}.{ext}"
    if path.exists():
        sys.exit(f"Already exists: {path.relative_to(ROOT)}")
    path.parent.mkdir(exist_ok=True)
    path.write_text((CPP if ext == "cpp" else MD).format(title=title, date=date),
                    encoding="utf-8")
    print(f"Created {path.relative_to(ROOT)}")


def save():
    todo = [p for *_, p in entries()
            if re.search(r"\bTODO\b|O\(\?\)", p.read_text(encoding="utf-8"))]
    if todo:
        sys.exit("Finish these first (TODO or O(?) left):\n  " +
                 "\n  ".join(str(p.relative_to(ROOT)) for p in todo))
    rows = ["| Date | Topic | Entry |", "|---|---|---|"]
    for date, topic, title, p in entries():
        safe = title.replace("|", "\\|")
        rows.append(f"| {date} | {topic} | [{safe}]({p.relative_to(ROOT).as_posix()}) |")
    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    head, rest = text.split(START)
    tail = rest.split(END)[1]
    readme.write_text(head + START + "\n" + "\n".join(rows) + "\n" + END + tail,
                      encoding="utf-8")
    git("add", "-A")
    if git("status", "--porcelain").strip():
        added = git("diff", "--cached", "--name-only", "--diff-filter=A").split()
        names = [f"{t}: {title}" for _, t, title, p in entries()
                 if p.relative_to(ROOT).as_posix() in added]
        git("commit", "-m", ", ".join(names) or "Update notes")
    git("push", "-u", "origin", "HEAD")
    print("Pushed.")


if __name__ == "__main__":
    args = sys.argv[1:]
    try:
        if len(args) == 3 and args[0] == "new":
            new(args[1], args[2])
        elif args == ["save"]:
            save()
        else:
            sys.exit(__doc__)
    except subprocess.CalledProcessError as e:
        sys.exit(e.stderr or e.stdout)
