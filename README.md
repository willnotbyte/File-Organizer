# rename_videos.py

Renames video files in-place to a clean, consistent format:

```
Creator - Title.ext
```

No files are moved. No folders are created. Everything stays where it is — just renamed.

---

## Requirements

**Python 3.9+** is required.

The script uses **ffprobe** for metadata reading (included with [ffmpeg](https://ffmpeg.org/download.html)) and optionally **pymediainfo** as a fallback.

### Install ffmpeg

| Platform | Command |
|---|---|
| macOS | `brew install ffmpeg` |
| Ubuntu/Debian | `sudo apt install ffmpeg` |
| Windows | `winget install ffmpeg` |

### Install Python dependency

```bash
pip install pymediainfo
```

---

## Usage

```bash
# Always preview first — nothing is changed
python rename_videos.py /path/to/videos --dry-run

# Rename for real
python rename_videos.py /path/to/videos

# Also scan subfolders
python rename_videos.py /path/to/videos --recursive
```

### Options

| Flag | Short | Description |
|---|---|---|
| `--dry-run` | `-n` | Preview what would be renamed without changing anything |
| `--recursive` | `-r` | Also scan subdirectories of the given folder |

---

## How it works

For each video file, the script tries three methods in order — stopping as soon as it has both a creator and a title:

### 1. Embedded metadata
Reads the file's internal tags using **ffprobe**, falling back to **pymediainfo** if ffprobe finds nothing. It checks a wide range of tag names across formats:

| Field | Tags checked |
|---|---|
| Creator | `artist`, `author`, `studio`, `publisher`, `producer`, iTunes/ID3 equivalents |
| Title | `title`, iTunes/ID3 equivalents |

### 2. Filename heuristics
If metadata is missing or incomplete, it tries to parse the filename itself. Noise tokens like `1080p`, `x264`, `BluRay`, and standalone years are stripped first. It then matches these patterns:

| Pattern | Example |
|---|---|
| `Creator - Title` | `JohnDoe - John's Title.mp4` |
| `[Creator] Title` | `[JohnDoe] John's Title.mp4` |
| `Title (Creator)` | `John's Title (JohnDoe).mp4` |
| `Creator__Title` | `JohnDoe__John's_Title.mp4` |

### 3. Interactive prompt
If neither method produces a complete result, you're asked to fill in the blanks. Any partial info found (e.g. creator from metadata but no title) is shown as a hint.

```
────────────────────────────────────────────────────────────────
  ❓  xvd84729.mp4
────────────────────────────────────────────────────────────────
  Enter:  Creator | Title
  [s] skip    [q] skip all remaining

  › JohnDoe | John's Title
```

If metadata found both fields, you can just press **Enter** to accept, or `e` to edit:

```
  ❓  some_file.mp4
  📋  Partial metadata found:
        Creator : JohnDoe
        Title   : John's Title

  [Enter] accept    [e] edit    [s] skip    [q] skip all
  ›
```

### Prompt controls

| Input | Action |
|---|---|
| `Creator \| Title` | Set creator and title |
| `Creator - Title` | Alternative separator |
| Enter | Accept metadata as-is (when both fields found) |
| `e` | Edit the metadata values |
| `s` | Skip this file |
| `q` | Skip all remaining unrecognised files |

---

## Supported formats

`.mp4` `.mkv` `.avi` `.mov` `.wmv` `.flv` `.m4v` `.mpg` `.mpeg` `.webm` `.ts` `.vob`

---

## Example output

```
Found 4 video file(s).

Processing: xvd84729.mp4
  [RENAME] (metadata)
    xvd84729.mp4
    → JohnDoe - John's Title.mp4

Processing: some.creator.title.1080p.x264.mkv
  [RENAME] (filename)
    some.creator.title.1080p.x264.mkv
    → Some Creator - Title.mkv

Processing: already_named_correctly.mp4
  [OK] already correctly named

────────────────────────────────────────────────────────────────
  Renamed  : 3
  Skipped  : 0
────────────────────────────────────────────────────────────────
```

---

## Tips

- **Always run `--dry-run` first** to review changes before committing.
- If a file is already named correctly (`Creator - Title.ext`), it's left untouched.
- Collisions are handled safely — if `Creator - Title.mp4` already exists, the new file becomes `Creator - Title (1).mp4`.
- Files that can't be identified and are skipped are reported in the final summary.