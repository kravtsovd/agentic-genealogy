#!/usr/bin/env python3
"""Decide which lane a pull request goes to. Reads GitHub's file list as data; never runs PR code.

Usage: check_contribution.py files.json [repo_root]   (files.json = GET /pulls/N/files)
"""
import json
import pathlib
import re
import sys

AUTO_DIRS = ("field-notes/", "sources/")
# These files steer agents, the bot or the legal terms. Only a maintainer changes them.
PROTECTED = (".github/", ".claude/", "agents/", "tools/", "AGENTS.md", "CLAUDE.md", "SKILL.md",
             "LICENSE", "CONTRIBUTING.md", "MAINTAINING.md", ".gitattributes", ".gitmodules")
MAX_FILES, MAX_LINES = 3, 150

URL = re.compile(r"https?://([^/\s)>\]\"'?#]+)", re.I)
CHECKED_ON = re.compile(r"\b20[2-9]\d-\d{2}-\d{2}\b")  # an ISO date looks like a phone number
PRIVATE = {
    "an email address": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    "a phone number": re.compile(r"(?<![\w/.-])\+?\d[\d ()-]{8,}\d(?![\w/-])"),
    # Stops at 2019: later dates are almost always "checked on" dates. The review agent reads those.
    "a full date between 1916 and 2019": re.compile(
        r"\b(?:\d{1,2}[./]\d{1,2}[./]|\d{1,2} [^\W\d_]{3,9}\.? )(?:191[6-9]|19[2-9]\d|20[01]\d)\b"
        r"|\b(?:191[6-9]|19[2-9]\d|20[01]\d)-\d{2}-\d{2}\b"),
    "a DNA kit number": re.compile(r"\b[A-Z]{1,2}\d{6,7}\b"),
}
ACTIVE = {
    "a code block": re.compile(r"^\s*(?:```|~~~)", re.M),
    "HTML": re.compile(r"<(?:!--|/?[a-zA-Z])"),
    "an image": re.compile(r"!\["),
    "hidden characters": re.compile("[\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff\U000e0000-\U000e007f]"),
}


def domains(text):
    return {d.lower().split("@")[-1].split(":")[0].removeprefix("www.") for d in URL.findall(text)}


def known_domains(root):
    found = set()
    for path in pathlib.Path(root).rglob("*.md"):
        if ".git" not in path.parts:
            found |= domains(path.read_text(encoding="utf-8", errors="replace"))
    return found


def added(patch):
    return "\n".join(line[1:] for line in (patch or "").splitlines() if line.startswith("+"))


LABEL = re.compile(r"^[#>\s*+_|\x60-]*(?:label|метка)[\s*_\x60]*(?:[:：|]|$)", re.I)
RATING = re.compile(r"^(?:confirmed|repeated|подтвержден[ао]?|проверено повторно)\b", re.I)


def needs_label_review(file):
    """A diff cannot prove who independently repeated a method."""
    new = file.get("status") == "added"
    labels = 0
    patch = file.get("patch") or ""
    for line in patch.splitlines():
        if not line.startswith(("+", "-")):
            continue
        body = line[1:].replace("ё", "е").replace("Ё", "Е")
        if LABEL.match(body):
            labels += 1
            words = re.findall(r"\w+", body.lower().replace("_", " "))
            if not new or words != ["label", "tried", "once"]:
                return True
        elif RATING.match(body.lstrip(" #>*+_|-\t\x60")):
            return True
    # A short, single-line tip can stand alone. Full notes follow the template.
    return new and len(added(patch).strip().splitlines()) > 1 and labels != 1


def check(files, known):
    reasons, private = [], []
    protected = False
    if not files:
        reasons.append("no changed files were found")
    if len(files) > MAX_FILES:
        reasons.append(f"it changes more than {MAX_FILES} files")
    if sum(f.get("changes", 0) for f in files) > MAX_LINES:
        reasons.append(f"it changes more than {MAX_LINES} lines")
    for f in files:
        name = f["filename"]
        names = [name, f.get("previous_filename") or name]
        if any(n.startswith(PROTECTED) or n.endswith(("/AGENTS.md", "/CLAUDE.md", "/SKILL.md")) for n in names):
            protected = True
            reasons.append("it changes files that guide agents, the bot or the rules")
        elif not name.startswith(AUTO_DIRS) or not name.endswith(".md") or name.endswith("/_template.md"):
            reasons.append("it changes something other than a note or a source")
        if f.get("status") not in ("added", "modified"):
            reasons.append("it renames or removes a file")
        if not f.get("patch"):
            reasons.append("a file is too large or is not text")
        if name.startswith("field-notes/") and needs_label_review(f):
            reasons.append("a maintainer must check the evidence for the method label")
        text = added(f.get("patch"))
        private += [label for label, rx in PRIVATE.items() if rx.search(CHECKED_ON.sub("", URL.sub("", text)))]
        reasons += [f"it contains {label}" for label, rx in ACTIVE.items() if rx.search(text)]
        if domains(text) - known:
            reasons.append("it links to a website that is new here")
    if private:
        reasons.append("it may contain private data")
    lane = "protected" if protected else "maintainer" if reasons else "auto"
    return {"lane": lane, "reasons": list(dict.fromkeys(reasons)), "private": list(dict.fromkeys(private))}


if __name__ == "__main__":
    pages = json.loads(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))
    print(json.dumps(check(pages, known_domains(sys.argv[2] if len(sys.argv) > 2 else ".")), ensure_ascii=False))
