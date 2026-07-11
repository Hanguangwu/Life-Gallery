"""
generate-image-index.py — Auto-index images in Hugo gallery albums.

Scans each album directory under content/, extracts metadata from images
(EXIF DateTime → filename date → fallback), and updates the index.md
front matter resources: section.

Idempotent: preserves existing resource entries (manual titles, cover, hidden flags).
New images are appended with auto-generated date-based titles.

Usage:
    python scripts/generate-image-index.py              # all albums
    python scripts/generate-image-index.py --dry-run    # preview only
    python scripts/generate-image-index.py --dir Suzhou # single album
"""

import argparse
import os
import re
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

from PIL import Image
import yaml


CONTENT_DIR = Path(__file__).resolve().parent.parent / "content"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".gif"}
LOGO_PATTERN = re.compile(r"-logo\.\w+$", re.IGNORECASE)
FILENAME_DATE_RE = re.compile(
    r"IMG_(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})"
)
BEIJING_TZ = timezone(timedelta(hours=8), "Asia/Shanghai")


def extract_date_from_exif(image_path: Path) -> datetime | None:
    try:
        img = Image.open(image_path)
        exif = img.getexif()
        raw = exif.get(0x0132)
        if raw and isinstance(raw, str):
            raw = raw.strip().replace("\x00", "")
            dt = datetime.strptime(raw, "%Y:%m:%d %H:%M:%S")
            return dt.replace(tzinfo=BEIJING_TZ)
    except Exception:
        pass
    return None


def extract_date_from_filename(image_path: Path) -> datetime | None:
    m = FILENAME_DATE_RE.search(image_path.name)
    if m:
        try:
            dt = datetime(
                int(m.group(1)), int(m.group(2)), int(m.group(3)),
                int(m.group(4)), int(m.group(5)), int(m.group(6)),
                tzinfo=BEIJING_TZ,
            )
            return dt
        except ValueError:
            pass
    return None


def is_logo_file(filename: str) -> bool:
    return bool(LOGO_PATTERN.search(filename))


def format_title(dt: datetime | None, filename: str) -> str:
    if dt:
        return dt.strftime("%Y-%m-%d %H:%M")
    return Path(filename).stem


def find_image_files(album_dir: Path) -> list[Path]:
    files = []
    for ext in IMAGE_EXTENSIONS:
        files.extend(album_dir.glob(f"*{ext}"))
    files.sort(key=lambda p: p.name.lower())
    return files


def parse_front_matter(text: str) -> tuple[dict, str, int]:
    text = text.lstrip("\ufeff")
    if not text.startswith("---"):
        return {}, text, 0

    lines = text.splitlines(keepends=True)
    end = -1
    for i in range(1, len(lines)):
        if lines[i].strip() in ("---", "---\r"):
            end = i
            break
    if end == -1:
        return {}, text, 0

    fm_text = "".join(lines[1:end])
    body = "".join(lines[end + 1:])
    try:
        fm = yaml.safe_load(fm_text) or {}
    except yaml.YAMLError:
        fm = {}
    return fm, body, end


def serialize_front_matter(fm: dict) -> str:
    yaml_str = yaml.dump(
        fm,
        default_flow_style=False,
        allow_unicode=True,
        sort_keys=False,
        width=1000,
    )
    return f"---\n{yaml_str}---\n"


def build_resource_entries(
    album_dir: Path,
    existing_fm: dict,
    dry_run: bool = False,
) -> dict:
    existing_resources = existing_fm.get("resources", []) or []

    disk_files = find_image_files(album_dir)
    disk_srcs = {p.name for p in disk_files}

    preserved = []
    for res in existing_resources:
        src = res.get("src", "")
        if src in disk_srcs:
            preserved.append(res)
        else:
            msg = f"  [would remove] {src}" if dry_run else f"  [remove] {src}"
            print(msg)

    existing_srcs = {r.get("src", "") for r in existing_resources}
    new_srcs = disk_srcs - existing_srcs
    new_logos = sorted(s for s in new_srcs if is_logo_file(s))
    new_photos = sorted(s for s in new_srcs if not is_logo_file(s))

    new_entries = []
    for src in new_logos + new_photos:
        full_path = album_dir / src
        dt = extract_date_from_exif(full_path) or extract_date_from_filename(full_path)
        entry: dict = {"src": src, "title": format_title(dt, src)}
        entry_params: dict = {}
        if dt:
            entry_params["date"] = dt.isoformat()
        if is_logo_file(src):
            entry_params["cover"] = True
            entry_params["hidden"] = True
        if entry_params:
            entry["params"] = entry_params

        new_entries.append(entry)
        action = "would add" if dry_run else "add"
        date_tag = f" ({dt.strftime('%Y-%m-%d')})" if dt else ""
        logo_tag = " [logo]" if is_logo_file(src) else ""
        print(f"  [{action}] {src}{date_tag}{logo_tag}")

    return preserved + new_entries


def process_album(album_dir: Path, dry_run: bool = False) -> bool:
    index_path = album_dir / "index.md"
    if not index_path.exists():
        print(f"  [skip] {album_dir.name} — no index.md")
        return False

    text = index_path.read_text(encoding="utf-8")
    fm, body, _ = parse_front_matter(text)
    if not fm:
        print(f"  [skip] {album_dir.name} — cannot parse front matter")
        return False

    images = find_image_files(album_dir)
    if not images:
        print(f"  [skip] {album_dir.name} — no image files")
        return False

    existing_count = len(fm.get("resources", []))
    disk_count = len(images)
    print(f"\n{'='*50}")
    print(f"Album: {album_dir.name} ({disk_count} files, {existing_count} existing entries)")

    new_resources = build_resource_entries(album_dir, fm, dry_run=dry_run)

    old_srcs = {r.get("src", "") for r in (fm.get("resources", []) or [])}
    new_srcs = {r.get("src", "") for r in new_resources}
    if old_srcs == new_srcs:
        print("  -> No changes needed.")
        return False

    if dry_run:
        print(f"  -> Would update {len(new_resources)} resource entries "
              f"(was {existing_count}, now {len(new_resources)})")
        return True

    has_dated_photos = any(
        not is_logo_file(r.get("src", ""))
        and r.get("params", {}).get("date")
        for r in new_resources
    )
    fm["sort_by"] = "Date" if has_dated_photos else fm.get("sort_by", "Name")
    fm["resources"] = new_resources

    new_text = serialize_front_matter(fm) + body
    index_path.write_text(new_text, encoding="utf-8")
    print(f"  Updated {index_path.name} ({len(new_resources)} resource entries)")
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Auto-index images in Hugo gallery albums."
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Preview changes without modifying files."
    )
    parser.add_argument(
        "--dir", type=str, default=None,
        help="Process a single album directory (e.g. Suzhou)."
    )
    args = parser.parse_args()

    if args.dir:
        album_dir = CONTENT_DIR / args.dir
        if not album_dir.is_dir():
            print(f"Error: directory '{args.dir}' not found under content/")
            sys.exit(1)
        dirs = [album_dir]
    else:
        dirs = sorted(
            d for d in CONTENT_DIR.iterdir()
            if d.is_dir() and not d.name.startswith(".")
        )

    changed = 0
    for album_dir in dirs:
        if process_album(album_dir, dry_run=args.dry_run):
            changed += 1

    mode = " (dry-run)" if args.dry_run else ""
    print(f"\n{'='*50}")
    verb = "would be" if args.dry_run else "were"
    print(f"Done{mode}. {changed} album(s) {verb} updated.")


if __name__ == "__main__":
    main()
