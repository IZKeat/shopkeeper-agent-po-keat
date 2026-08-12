"""Batch-translate a project's Chinese (comments/config/docs) to English.

Pipeline:
    1. `scan` - walk the project tree; build/maintain tools/status.json
       (resumable, keyed by relative file path); apply the coarse,
       extension-based risk_level classification; detect Chinese content
       via regex (free, no model calls)
    2. `next`  - hand back the next file that contains Chinese and needs a
       translation + final_risk_level judgment
    3. `apply` - given a judgment (produced by an interactive Claude agent
       reading the file directly - there is no embedded API call here),
       route it: low -> auto-replace, medium -> show diff and wait for a
       human y/N, high -> leave untouched and flag needs_review

Translation/final_risk_level judgment policy (applied by whoever is
producing the `apply` call for a file, per the file's content):
    - low: the Chinese is human-facing text (comments, docstrings,
      descriptions, prose docs). Translate boldly.
    - medium: the Chinese might be used BY the code (a config value, an
      alias, a referenced name, a dict/mapping key). Translate it, but it
      still needs human confirmation before being written.
    - high: unsure, or it looks like an actual stored/business data value.
      Do not translate; leave it for manual review.
    When unsure, prefer the more conservative (higher) risk level.
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import sys
import tempfile
from pathlib import Path

# Windows consoles often default stdout to a non-UTF-8 codepage, which
# mangles Chinese text in printed diffs (the whole point of the medium-risk
# review step). Force UTF-8 so diffs are actually readable.
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

SCRIPT_DIR = Path(__file__).resolve().parent  # tools/
PROJECT_ROOT = SCRIPT_DIR.parent
STATUS_FILE = SCRIPT_DIR / "status.json"

# Hard excludes: these directories are never walked into at all.
HARD_EXCLUDE_DIR_NAMES = {".git", "__pycache__", "node_modules"}
VENV_DIR_NAMES = {".venv", "venv", "env", "virtualenv", ".virtualenv"}
DATA_DIR_NAMES = {"data"}

CHINESE_RE = re.compile("[一-鿿]")

# Phase-1 coarse risk_level table (by extension / path), evaluated top to
# bottom. .sql files are hard-excluded before they ever reach this function
# (see walk_files), so the ".sql -> high" design rule never actually fires
# here but is preserved by the exclusion itself.
MEDIUM_RISK_EXTENSIONS = {".py", ".yaml", ".yml", ".prompt"}
LOW_RISK_EXTENSIONS = {".md"}

_PATH_TOKEN_RE = re.compile(r"[A-Za-z0-9]+")

RISK_LEVELS = {"low", "medium", "high"}


def is_venv_dir(path: Path) -> bool:
    if path.name.lower() in VENV_DIR_NAMES:
        return True
    return (path / "pyvenv.cfg").is_file()


def is_excluded_dir(path: Path) -> bool:
    if path.resolve() == SCRIPT_DIR:
        return True
    name = path.name
    if name in HARD_EXCLUDE_DIR_NAMES:
        return True
    if name.lower() in DATA_DIR_NAMES:
        return True
    if is_venv_dir(path):
        return True
    return False


def classify_risk_level(rel_path: Path) -> str | None:
    """Coarse, free, extension-based risk_level guess (stage 1)."""
    tokens = {t.lower() for t in _PATH_TOKEN_RE.findall(rel_path.as_posix())}
    if "data" in tokens:
        return "high"
    ext = rel_path.suffix.lower()
    if ext in MEDIUM_RISK_EXTENSIONS:
        return "medium"
    if ext in LOW_RISK_EXTENSIONS:
        return "low"
    return None


def walk_files(root: Path):
    """Yield (abs_path, rel_path, risk_level) for every in-scope file."""
    for dirpath, dirnames, filenames in os.walk(root):
        dirpath_p = Path(dirpath)

        kept = []
        for d in dirnames:
            if not is_excluded_dir(dirpath_p / d):
                kept.append(d)
        dirnames[:] = kept

        for fname in filenames:
            file_path = dirpath_p / fname
            if file_path.suffix.lower() == ".sql":
                # Hard-excluded: database business data, untouched this round.
                continue
            rel_path = file_path.relative_to(root)
            risk = classify_risk_level(rel_path)
            if risk is None:
                continue
            yield file_path, rel_path, risk


def contains_chinese(text: str) -> bool:
    return CHINESE_RE.search(text) is not None


def read_text_file(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="gb18030")


def load_status() -> dict:
    with STATUS_FILE.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_status(status: dict) -> None:
    STATUS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with STATUS_FILE.open("w", encoding="utf-8") as f:
        json.dump(status, f, ensure_ascii=False, indent=2, sort_keys=True)


def build_initial_status(root: Path) -> dict:
    status = {}
    for _abs_path, rel_path, risk in walk_files(root):
        status[rel_path.as_posix()] = {
            "risk_level": risk,
            "final_risk_level": "na",
            "progress_status": "pending",
            "is_chinese": "unknown",
            "needs_review": "na",
            "is_review_resolved": "na",
            "remark": "na",
        }
    return status


def reset_checking(status: dict) -> None:
    """Breakpoint resume: a run that crashed mid-file left it 'checking'."""
    for record in status.values():
        if record.get("progress_status") == "checking":
            record["progress_status"] = "pending"


def run_chinese_detection(status: dict, root: Path) -> None:
    """Free regex-based Chinese detection for files not yet inspected.

    Files with is_chinese == "yes" are left at progress_status == "pending"
    so cmd_next()/cmd_apply() pick them up next.
    """
    for rel_key, record in status.items():
        if record.get("progress_status") != "pending":
            continue
        if record.get("is_chinese") != "unknown":
            continue

        record["progress_status"] = "checking"
        save_status(status)

        abs_path = root / rel_key
        try:
            text = read_text_file(abs_path)
        except (OSError, UnicodeDecodeError) as exc:
            record["progress_status"] = "failed"
            record["remark"] = f"read error: {exc}"
            save_status(status)
            continue

        if contains_chinese(text):
            record["is_chinese"] = "yes"
            record["progress_status"] = "pending"
        else:
            record["is_chinese"] = "no"
            record["progress_status"] = "checked"

        save_status(status)


def write_shadow_file(target: Path, content: str) -> Path:
    """Write translated content to a shadow file next to target, for an
    atomic os.replace once it's approved."""
    fd, shadow_name = tempfile.mkstemp(
        prefix=target.name + ".", suffix=".translate_shadow", dir=target.parent
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(content)
    except BaseException:
        os.remove(shadow_name)
        raise
    return Path(shadow_name)


def show_diff(rel_path: Path, original: str, translated: str) -> None:
    diff = difflib.unified_diff(
        original.splitlines(keepends=True),
        translated.splitlines(keepends=True),
        fromfile=f"a/{rel_path.as_posix()}",
        tofile=f"b/{rel_path.as_posix()}",
    )
    print("".join(diff))


def merge_new_files(status: dict, root: Path) -> None:
    """Add any in-scope files not yet tracked (e.g. after extending the
    extension tables) without touching existing entries."""
    for _abs_path, rel_path, risk in walk_files(root):
        key = rel_path.as_posix()
        if key not in status:
            status[key] = {
                "risk_level": risk,
                "final_risk_level": "na",
                "progress_status": "pending",
                "is_chinese": "unknown",
                "needs_review": "na",
                "is_review_resolved": "na",
                "remark": "na",
            }


def cmd_scan() -> dict:
    if STATUS_FILE.exists():
        status = load_status()
        merge_new_files(status, PROJECT_ROOT)
    else:
        status = build_initial_status(PROJECT_ROOT)
        save_status(status)

    reset_checking(status)
    save_status(status)

    run_chinese_detection(status, PROJECT_ROOT)

    print_summary(status)
    return status


def cmd_next() -> None:
    status = load_status() if STATUS_FILE.exists() else {}
    candidate_key = next(
        (
            k
            for k, r in status.items()
            if r.get("progress_status") == "pending" and r.get("is_chinese") == "yes"
        ),
        None,
    )
    if candidate_key is None:
        print("NO_PENDING_FILES")
        return

    status[candidate_key]["progress_status"] = "checking"
    save_status(status)
    print(f"NEXT_FILE: {candidate_key}")
    print(f"RISK_LEVEL_HINT: {status[candidate_key]['risk_level']}")


def cmd_apply(rel_key: str, risk_level: str, content_file: str | None, confirm: str | None) -> None:
    if risk_level not in RISK_LEVELS:
        raise SystemExit(f"invalid risk level: {risk_level!r} (must be one of {sorted(RISK_LEVELS)})")

    status = load_status()
    if rel_key not in status:
        raise SystemExit(f"unknown file in status.json: {rel_key}")
    record = status[rel_key]
    if record.get("progress_status") != "checking":
        raise SystemExit(
            f"{rel_key} is not in 'checking' state (currently {record.get('progress_status')!r}); "
            "run `next` first"
        )

    abs_path = PROJECT_ROOT / rel_key
    rel_path = Path(rel_key)
    original = read_text_file(abs_path)

    record["final_risk_level"] = risk_level

    if risk_level == "high":
        record["needs_review"] = "yes"
        record["progress_status"] = "checked"
        save_status(status)
        print(f"{rel_key}: marked needs_review (high risk), left untouched")
        return

    if not content_file:
        raise SystemExit(f"--content-file is required for risk_level={risk_level!r}")
    translated = Path(content_file).read_text(encoding="utf-8")

    if translated == original:
        record["progress_status"] = "checked"
        record["remark"] = "nothing to translate"
        save_status(status)
        print(f"{rel_key}: no change needed")
        return

    if risk_level == "low":
        shadow_path = write_shadow_file(abs_path, translated)
        os.replace(shadow_path, abs_path)
        record["progress_status"] = "modified"
        save_status(status)
        print(f"{rel_key}: translated and replaced (low risk)")
        return

    # medium: needs an explicit human decision. There is no live terminal to
    # block on here (this is driven by tool calls, not a person running the
    # script directly), so instead of an in-process input() prompt: the
    # first call (confirm=None) just shows the diff and leaves the record in
    # "checking" so a follow-up `apply ... --confirm yes|no` call can finalize it.
    show_diff(rel_path, original, translated)

    if confirm is None:
        save_status(status)
        print(f"{rel_key}: medium risk, awaiting confirmation. Re-run apply with --confirm yes|no.")
        return

    if confirm == "yes":
        shadow_path = write_shadow_file(abs_path, translated)
        os.replace(shadow_path, abs_path)
        record["progress_status"] = "modified"
        print(f"{rel_key}: translated and replaced (medium risk, confirmed)")
    else:
        record["progress_status"] = "checked"
        record["remark"] = "medium-risk translation proposed but declined"
        print(f"{rel_key}: change declined, left unmodified")
    save_status(status)


def print_summary(status: dict) -> None:
    total = len(status)
    by_risk: dict[str, int] = {}
    by_chinese: dict[str, int] = {}
    by_progress: dict[str, int] = {}
    for record in status.values():
        by_risk[record["risk_level"]] = by_risk.get(record["risk_level"], 0) + 1
        by_chinese[record["is_chinese"]] = by_chinese.get(record["is_chinese"], 0) + 1
        by_progress[record["progress_status"]] = by_progress.get(record["progress_status"], 0) + 1

    print(f"[translate.py] total files tracked: {total}")
    print(f"[translate.py] risk_level: {by_risk}")
    print(f"[translate.py] is_chinese: {by_chinese}")
    print(f"[translate.py] progress_status: {by_progress}")
    print(f"[translate.py] status file: {STATUS_FILE}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("scan", help="scan the project, build/refresh status.json, run Chinese detection")
    subparsers.add_parser("next", help="fetch the next file that needs a translation judgment")

    apply_parser = subparsers.add_parser("apply", help="submit a translation judgment for a file")
    apply_parser.add_argument("rel_path", help="file path as it appears as a key in status.json")
    apply_parser.add_argument("risk_level", choices=sorted(RISK_LEVELS))
    apply_parser.add_argument("--content-file", default=None, help="path to the translated content (required unless risk_level=high)")
    apply_parser.add_argument("--confirm", choices=["yes", "no"], default=None, help="human decision for medium risk; omit to just preview the diff")

    args = parser.parse_args()

    if args.command in (None, "scan"):
        cmd_scan()
    elif args.command == "next":
        cmd_next()
    elif args.command == "apply":
        cmd_apply(args.rel_path, args.risk_level, args.content_file, args.confirm)


if __name__ == "__main__":
    main()
