#!/usr/bin/env python3
"""
rename_videos.py
────────────────
Rename video files in-place to:  Creator - Title.ext

Discovery order (first hit wins):
  1. Embedded metadata  (ffprobe → pymediainfo fallback)
  2. Filename heuristics (dash / bracket / underscore patterns)
  3. Interactive prompt  (you type  Creator | Title)

Usage
  # Dry-run – preview, nothing changes
  python rename_videos.py /path/to/videos --dry-run

  # Rename for real
  python rename_videos.py /path/to/videos

  # Also recurse into subdirectories
  python rename_videos.py /path/to/videos --recursive
"""

import re
import sys
import json
import argparse
import unicodedata
import subprocess
from pathlib import Path

# ── Supported video extensions ────────────────────────────────────────────────
VIDEO_EXTENSIONS = {
    ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv",
    ".m4v", ".mpg", ".mpeg", ".webm", ".ts", ".vob",
}

# ── Metadata tag names we look for (checked in order) ────────────────────────
CREATOR_TAGS = [
    "artist", "album_artist", "author", "composer", "performer",
    "creator", "studio", "publisher", "producer",
    "com.apple.quicktime.author", "©ART",
    "TOPE", "TPE1", "TPE2",
]
TITLE_TAGS = [
    "title", "com.apple.quicktime.title", "©nam", "TIT2",
]

# ── Filename separator patterns ───────────────────────────────────────────────
SEPARATOR_PATTERNS = [
    r"^(?P<creator>.+?)\s*[-–—]+\s*(?P<title>.+)$",
    r"^\[(?P<creator>[^\]]+)\]\s*(?P<title>.+)$",
    r"^(?P<title>.+?)\s+\((?P<creator>[^)]+)\)$",
    r"^(?P<creator>[^_]+?)__(?P<title>.+)$",
]

# ── Noise tokens stripped before filename parsing ─────────────────────────────
NOISE_RE = re.compile(
    r"\b("
    r"1080p|720p|480p|4k|2160p|hd|fhd|uhd"
    r"|x264|x265|h264|h265|hevc|avc|xvid|divx"
    r"|bluray|blu-ray|bdrip|brrip|webrip|web-dl|dvdrip|dvd|hdtv"
    r"|aac|mp3|ac3|dts"
    r"|extended|theatrical|remastered|proper|repack"
    r"|\d{3,4}x\d{3,4}|s\d{2}e\d{2}|\d{4}"
    r")\b",
    re.IGNORECASE,
)

UNSAFE_CHARS_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
BAD_VALUE_RE    = re.compile(r"(https?://|www\.|\.com|[0-9a-f]{8}-[0-9a-f]{4}|lavf|ffmpeg)", re.I)


# ── Helpers ───────────────────────────────────────────────────────────────────

def sanitize(text: str) -> str:
    text = unicodedata.normalize("NFC", text)
    text = UNSAFE_CHARS_RE.sub("", text)
    return re.sub(r"\s+", " ", text).strip(" .")


def clean_stem(stem: str) -> str:
    s = NOISE_RE.sub(" ", stem)
    s = re.sub(r"[\._]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def first_tag(tags: dict, keys: list) -> str | None:
    for k in keys:
        for variant in (k, k.lower(), k.upper()):
            v = tags.get(variant)
            if v and str(v).strip():
                return str(v).strip()
    return None


# ── Metadata extraction ───────────────────────────────────────────────────────

def metadata_via_ffprobe(path: Path) -> dict:
    try:
        out = subprocess.check_output(
            ["ffprobe", "-v", "quiet", "-print_format", "json", "-show_format", str(path)],
            stderr=subprocess.DEVNULL, timeout=15,
        )
        return json.loads(out).get("format", {}).get("tags", {})
    except Exception:
        return {}


def metadata_via_pymediainfo(path: Path) -> dict:
    try:
        from pymediainfo import MediaInfo
        mi = MediaInfo.parse(str(path))
        tags: dict = {}
        for track in mi.tracks:
            if track.track_type == "General":
                tags.update({k: v for k, v in track.to_data().items() if v})
        return tags
    except Exception:
        return {}


def extract_metadata(path: Path) -> tuple[str | None, str | None]:
    tags = metadata_via_ffprobe(path) or metadata_via_pymediainfo(path)
    creator = first_tag(tags, CREATOR_TAGS)
    title   = first_tag(tags, TITLE_TAGS)
    if creator:
        creator = sanitize(creator)
    if title:
        title = sanitize(title)
    if creator and BAD_VALUE_RE.search(creator):
        creator = None
    if title and BAD_VALUE_RE.search(title):
        title = None
    return creator, title


# ── Filename parsing ──────────────────────────────────────────────────────────

def parse_filename(stem: str) -> tuple[str | None, str | None]:
    cleaned = clean_stem(stem)
    for pat in SEPARATOR_PATTERNS:
        m = re.match(pat, cleaned, re.IGNORECASE)
        if m:
            creator = sanitize(m.group("creator"))
            title   = sanitize(m.group("title"))
            if creator and title:
                return creator, title
    return None, None


# ── Interactive prompt ────────────────────────────────────────────────────────

_skip_all = False


def prompt_user(filepath: Path, meta_creator: str | None, meta_title: str | None) -> tuple[str | None, str | None]:
    global _skip_all
    if _skip_all:
        return None, None

    print()
    print("─" * 64)
    print(f"  ❓  {filepath.name}")

    if meta_creator or meta_title:
        print("  📋  Partial metadata found:")
        if meta_creator:
            print(f"        Creator : {meta_creator}")
        if meta_title:
            print(f"        Title   : {meta_title}")

        if meta_creator and meta_title:
            print()
            print("  [Enter] accept    [e] edit    [s] skip    [q] skip all")
            try:
                choice = input("  › ").strip().lower()
            except EOFError:
                return None, None
            if choice == "":
                return meta_creator, meta_title
            if choice == "s":
                return None, None
            if choice == "q":
                _skip_all = True
                return None, None
            # 'e' falls through to full prompt

    print()
    print("  Enter:  Creator | Title")
    if meta_creator:
        print(f"  (hint: {meta_creator} | )")
    elif meta_title:
        print(f"  (hint:  | {meta_title})")
    print("  [s] skip    [q] skip all remaining")
    print()

    while True:
        try:
            raw = input("  › ").strip()
        except EOFError:
            return None, None
        if raw.lower() == "s":
            return None, None
        if raw.lower() == "q":
            _skip_all = True
            return None, None
        for sep in ("|", " - ", " – "):
            if sep in raw:
                parts = raw.split(sep, 1)
                creator = sanitize(parts[0].strip())
                title   = sanitize(parts[1].strip())
                if creator and title:
                    return creator, title
                break
        print("  ⚠  Use the format:  Creator | Title   (or s / q)")


# ── Core ──────────────────────────────────────────────────────────────────────

def collect_videos(folder: Path, recursive: bool) -> list[Path]:
    glob = folder.rglob("*") if recursive else folder.iterdir()
    return sorted(p for p in glob if p.is_file() and p.suffix.lower() in VIDEO_EXTENSIONS)


def safe_name(src: Path, new_name: str) -> Path:
    dst = src.parent / new_name
    if not dst.exists() or dst == src:
        return dst
    stem, ext = Path(new_name).stem, Path(new_name).suffix
    for i in range(1, 1000):
        dst = src.parent / f"{stem} ({i}){ext}"
        if not dst.exists():
            return dst
    raise RuntimeError(f"Too many collisions for {new_name}")


def run(folder: Path, dry_run: bool, recursive: bool) -> None:
    videos = collect_videos(folder, recursive)
    if not videos:
        print("  No video files found.")
        return

    print(f"\n  Found {len(videos)} video file(s).\n")
    if dry_run:
        print("  *** DRY-RUN — nothing will be changed ***\n")

    renamed = skipped = errors = 0

    for src in videos:
        print(f"  Processing: {src.name}")

        # 1. Metadata
        creator, title = extract_metadata(src)
        source = "metadata" if (creator or title) else ""

        # 2. Filename fallback for missing pieces
        fn_creator, fn_title = parse_filename(src.stem)
        if not creator:
            creator = fn_creator
        if not title:
            title = fn_title
        if fn_creator or fn_title:
            source = "filename" if not source else "metadata+filename"

        # 3. Interactive prompt
        if not creator or not title:
            creator, title = prompt_user(src, creator, title)
            if creator:
                source = "manual"

        if not creator or not title:
            print(f"  [SKIP]\n")
            skipped += 1
            continue

        new_name = f"{creator} - {title}{src.suffix.lower()}"
        dst = safe_name(src, new_name)

        if dst == src:
            print(f"  [OK] already correctly named\n")
            renamed += 1
            continue

        tag = "DRY-RUN" if dry_run else "RENAME"
        print(f"  [{tag}] ({source})")
        print(f"    {src.name}")
        print(f"    → {dst.name}\n")

        if not dry_run:
            try:
                src.rename(dst)
                renamed += 1
            except Exception as exc:
                print(f"  [ERROR] {exc}\n")
                errors += 1
        else:
            renamed += 1

    print("─" * 64)
    verb = "Would rename" if dry_run else "Renamed"
    print(f"  {verb}  : {renamed}")
    print(f"  Skipped  : {skipped}")
    if errors:
        print(f"  Errors   : {errors}")
    print("─" * 64)


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Rename videos to  Creator - Title.ext  using metadata & filename heuristics.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("folder",      type=Path, help="Folder containing your videos")
    parser.add_argument("--dry-run",   "-n", action="store_true", help="Preview without renaming")
    parser.add_argument("--recursive", "-r", action="store_true", help="Also scan subdirectories")
    args = parser.parse_args()

    if not args.folder.is_dir():
        sys.exit(f"Error: not a directory: {args.folder}")

    run(args.folder, args.dry_run, args.recursive)


if __name__ == "__main__":
    main()