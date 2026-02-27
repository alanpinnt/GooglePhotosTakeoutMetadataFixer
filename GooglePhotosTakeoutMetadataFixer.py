#!/usr/bin/env python3
"""
Google Photos Takeout Metadata Fixer
-------------------------------------
Scans a parent directory of Google Takeout folders, reads the JSON metadata
files, and applies the correct dates to each photo/video using exiftool
and file modification time.

Usage:
    python3 fix_takeout_dates.py "/path/to/your/Takeout/Google Photos"

Requirements:
    - Python 3.7+
    - exiftool installed (brew install exiftool)
"""

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

# Media extensions to process
MEDIA_EXTENSIONS = {
    # Images
    ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".tiff", ".tif",
    ".webp", ".heic", ".heif", ".raw", ".cr2", ".nef", ".arw",
    ".dng", ".svg", ".ico",
    # Videos
    ".mp4", ".mov", ".avi", ".mkv", ".wmv", ".flv", ".webm",
    ".m4v", ".mpg", ".mpeg", ".3gp", ".3g2", ".mts",
}

# Extensions where exiftool can write date metadata
EXIF_WRITABLE = {
    ".jpg", ".jpeg", ".png", ".tiff", ".tif", ".heic", ".heif",
    ".cr2", ".nef", ".arw", ".dng", ".webp",
    ".mp4", ".mov", ".m4v", ".3gp", ".avi",
}


def find_json_for_media(media_path: Path) -> Path | None:
    """
    Google Takeout uses several JSON naming patterns. Try them all.
    Examples:
        photo.jpg              -> photo.jpg.supplemental-metadata.json
        photo.jpg              -> photo.jpg.supplemental-me.json
        photo.jpg              -> photo.json
        photo.jpg              -> photo.jpg.json
        IMG_1234.HEIC          -> IMG_1234.HEIC.supplemental-metadata.json
        photo(1).jpg           -> photo(1).jpg.supplemental-metadata.json
    """
    parent = media_path.parent
    name = media_path.name  # e.g. "Screenshot_20171021-121150.png"
    stem = media_path.stem  # e.g. "Screenshot_20171021-121150"
    suffix = media_path.suffix  # e.g. ".png"

    candidates = [
        # Newer Takeout formats
        parent / f"{name}.supplemental-metadata.json",
        parent / f"{name}.supplemental-me.json",
        # Older Takeout format
        parent / f"{name}.json",
        # Some versions drop the extension
        parent / f"{stem}.json",
    ]

    # Handle edited files: "photo-edited.jpg" might match "photo.jpg.json"
    if stem.endswith("-edited"):
        original_stem = stem[:-7]
        candidates.append(parent / f"{original_stem}{suffix}.supplemental-metadata.json")
        candidates.append(parent / f"{original_stem}{suffix}.supplemental-me.json")
        candidates.append(parent / f"{original_stem}{suffix}.json")
        candidates.append(parent / f"{original_stem}.json")

    for candidate in candidates:
        if candidate.is_file():
            return candidate

    return None


def get_photo_taken_time(json_path: Path) -> datetime | None:
    """Extract photoTakenTime from a Google Takeout JSON file."""
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        print(f"  ⚠ Could not read JSON: {json_path.name} ({e})")
        return None

    # Try photoTakenTime first (most accurate), fall back to creationTime
    for key in ("photoTakenTime", "creationTime"):
        time_data = data.get(key)
        if time_data and "timestamp" in time_data:
            ts = int(time_data["timestamp"])
            if ts > 0:
                return datetime.fromtimestamp(ts, tz=timezone.utc)

    return None


def set_file_modify_date(file_path: Path, dt: datetime):
    """Set the file's modification time."""
    timestamp = dt.timestamp()
    os.utime(file_path, (timestamp, timestamp))


def set_exif_dates(file_path: Path, dt: datetime) -> bool:
    """Use exiftool to write date metadata into the file."""
    date_str = dt.strftime("%Y:%m:%d %H:%M:%S")

    cmd = [
        "exiftool",
        "-overwrite_original",
        "-ignoreMinorErrors",
        "-quiet",
        f"-DateTimeOriginal={date_str}",
        f"-CreateDate={date_str}",
        f"-ModifyDate={date_str}",
        str(file_path),
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return result.returncode == 0
    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        print(f"  ⚠ exiftool error: {e}")
        return False


def process_directory(root_dir: Path):
    """Walk through all folders and fix metadata on every media file."""
    root_dir = root_dir.resolve()

    if not root_dir.is_dir():
        print(f"Error: '{root_dir}' is not a directory.")
        sys.exit(1)

    # Check exiftool is available
    try:
        subprocess.run(["exiftool", "-ver"], capture_output=True, check=True)
    except FileNotFoundError:
        print("Error: exiftool not found. Install it with: brew install exiftool")
        sys.exit(1)

    # Gather all media files
    media_files = []
    for dirpath, _, filenames in os.walk(root_dir):
        for fname in filenames:
            fpath = Path(dirpath) / fname
            if fpath.suffix.lower() in MEDIA_EXTENSIONS:
                media_files.append(fpath)

    total = len(media_files)
    print(f"\nFound {total} media files in '{root_dir.name}'\n")

    if total == 0:
        print("No media files found. Check that you pointed to the right folder.")
        sys.exit(0)

    success = 0
    no_json = 0
    no_date = 0
    errors = 0

    for i, media_path in enumerate(sorted(media_files), 1):
        rel = media_path.relative_to(root_dir)
        prefix = f"[{i}/{total}]"

        # Find matching JSON
        json_path = find_json_for_media(media_path)
        if json_path is None:
            print(f"{prefix} ⏭ No JSON found for: {rel}")
            no_json += 1
            continue

        # Get the date
        taken_time = get_photo_taken_time(json_path)
        if taken_time is None:
            print(f"{prefix} ⏭ No valid date in JSON for: {rel}")
            no_date += 1
            continue

        date_display = taken_time.strftime("%Y-%m-%d %H:%M:%S")

        # Set file modification date (works for all file types)
        try:
            set_file_modify_date(media_path, taken_time)
        except OSError as e:
            print(f"{prefix} ⚠ Could not set file date for: {rel} ({e})")
            errors += 1
            continue

        # Set EXIF dates if the format supports it
        exif_ok = False
        if media_path.suffix.lower() in EXIF_WRITABLE:
            exif_ok = set_exif_dates(media_path, taken_time)

        status = "✅" if exif_ok else "📅"  # 📅 = file date set but no EXIF
        print(f"{prefix} {status} {date_display}  {rel}")
        success += 1

    # Summary
    print("\n" + "=" * 50)
    print("DONE!")
    print(f"  ✅ Fixed:          {success}")
    print(f"  ⏭ No JSON found:  {no_json}")
    print(f"  ⏭ No date in JSON: {no_date}")
    print(f"  ⚠ Errors:          {errors}")
    print("=" * 50)

    if no_json > 0:
        print(f"\nTip: {no_json} files had no matching JSON. These may be")
        print("duplicates or files not originally from Google Photos.")


def main():
    if len(sys.argv) < 2:
        print("Google Photos Takeout Metadata Fixer")
        print("=" * 40)
        print(f"\nUsage: python3 {sys.argv[0]} /path/to/Takeout/Google\\ Photos")
        print("\nExample:")
        print(f'  python3 {sys.argv[0]} ~/Downloads/Takeout/Google\\ Photos')
        print(f'  python3 {sys.argv[0]} "/Users/you/Takeout/Google Photos"')
        sys.exit(1)

    root = Path(sys.argv[1])
    print("Google Photos Takeout Metadata Fixer")
    print("=" * 40)
    process_directory(root)


if __name__ == "__main__":
    main()
