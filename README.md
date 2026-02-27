# Google Photos Takeout Metadata Fixer

When you export your photos from Google Photos using [Google Takeout](https://takeout.google.com/), the exported files often lose their original date metadata. Instead, each photo/video comes with a separate JSON file containing the correct timestamps.

This script reads those JSON metadata files and restores the correct dates to your media files using `exiftool` and file modification timestamps.

## Features

- Recursively scans all subdirectories in your Takeout export
- Matches media files to their corresponding JSON metadata using multiple Takeout naming conventions
- Writes EXIF date metadata (`DateTimeOriginal`, `CreateDate`, `ModifyDate`) to supported formats
- Sets file modification time for all media types, including those that don't support EXIF
- Handles edited files (e.g. `photo-edited.jpg` mapped back to `photo.jpg` metadata)
- Supports a wide range of image and video formats

## Requirements

- Python 3.7+
- [ExifTool](https://exiftool.org/)

### Installing ExifTool

**macOS:**
```bash
brew install exiftool
```

**Ubuntu/Debian:**
```bash
sudo apt install libimage-exiftool-perl
```

**Windows:**

Download from [exiftool.org](https://exiftool.org/) and add to your PATH.

## Usage

```bash
python3 GooglePhotosTakeoutMetadataFixer.py "/path/to/Takeout/Google Photos"
```

### Example

```bash
python3 GooglePhotosTakeoutMetadataFixer.py ~/Downloads/Takeout/Google\ Photos
```

## How It Works

1. Walks through all subdirectories under the given path
2. For each media file, looks for a matching JSON metadata file using several naming patterns Google has used over the years:
   - `photo.jpg.supplemental-metadata.json`
   - `photo.jpg.supplemental-me.json`
   - `photo.jpg.json`
   - `photo.json`
3. Extracts the `photoTakenTime` (or `creationTime` as fallback) from the JSON
4. Writes the date into the file's EXIF metadata via `exiftool` (for supported formats)
5. Sets the file's modification timestamp to match

## Output

The script provides progress output for each file:

| Symbol | Meaning |
|--------|---------|
| ✅ | EXIF metadata and file date updated |
| 📅 | File date updated (format doesn't support EXIF writing) |
| ⏭ | Skipped (no matching JSON or no valid date found) |
| ⚠ | Error encountered |

A summary is printed at the end with totals for each category.

## License

MIT
