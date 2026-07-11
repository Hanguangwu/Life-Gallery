# Life-Gallery — Agent Knowledge Base

## Project Overview

Hugo static site using `hugo-theme-gallery` (v4) as a Git submodule. Hosts photo albums grouped by topic/city.

## Tech Stack

- **Static Site Generator**: Hugo (Extended >= 0.123.0)
- **Theme**: [nicokaiser/hugo-theme-gallery](https://github.com/nicokaiser/hugo-theme-gallery) (v4) — Git submodule at `themes/gallery/`
- **Build**: No Node.js needed (theme bundles its own CSS/JS via Hugo Pipes)
- **Languages**: Go templates (layouts), Markdown + YAML (content), Python (tooling)

## Content Structure

```
content/
├── _index.md                  # Home page
├── about.md                   # About page (not an album)
├── featured-album/            # Featured (private, homepage only)
├── {CityName}/                # Each subdirectory = one album
│   ├── index.md               # Album front matter (YAML)
│   ├── {name}-logo.png        # Logo/cover image
│   └── compressed_*.webp      # Photo images (may be absent)
```

Each album is a **Hugo Leaf Bundle** — `index.md` + image resources in a single directory.

## Index / Front Matter Convention

Every `index.md` uses Hugo page bundle front matter with a `resources:` section:

```yaml
---
date: 2023-04-01          # Album-level date (sorting, not per-image)
title: Suzhou
sort_by: Name             # Image sort property (Name|Date|Params.weight)
categories: ["苏州"]      # Taxonomy categories
resources:
  - src: ops-logo.png
    title: The Tree of Future
    params:
      cover: true          # Use as album thumbnail
      hidden: true         # Hide from gallery grid (logo only)
---
```

### Key Fields

| Field | Purpose |
|---|---|
| `date` | Album date (not per-image). Used for album list sorting. |
| `sort_by` | Sort images by `Name`, `Date`, or `Params.weight`. |
| `resources[].src` | Image filename. |
| `resources[].title` | Lightbox caption (overrides EXIF `ImageDescription`). |
| `resources[].params.cover` | Mark as album thumbnail. |
| `resources[].params.hidden` | Hide from gallery grid (typically logo images). |
| `resources[].params.date` | Per-image date override. |

## How the Theme Loads Images

In `themes/gallery/layouts/partials/gallery.html`:

1. `where (.Resources.ByType "image") "Params.hidden" "ne" true` → all non-hidden images
2. Title priority: front matter `title` > EXIF `ImageDescription` > image name
3. Date priority: front matter `params.date` > EXIF `DateTime`
4. Cover priority: explicit `cover: true` > filename containing `feature` > first image

## Current State

| Album | Photos (webp) | Indexed? |
|---|---|---|
| Cairo | 0 | Logo only |
| Featured Album | 0 | Logo only |
| Hangzhou | 30 | **Not indexed** — photos missing from resources: |
| Nanjing | 0 | Logo only |
| Qufu | 0 | Logo only |
| Shanghai | 0 | Logo only |
| Suzhou | 51 | **Not indexed** — photos missing from resources: |
| Taian | 31 | **Not indexed** — photos missing from resources: |
| Xinyang | 0 | Logo only |
| Yantai | 6 | **Not indexed** — photos missing from resources: |

## Image Naming Convention

Photos follow the pattern `compressed_{timestamp}_{random}_IMG_YYYYMMDD_HHMMSS.webp`.

Dates can be extracted:
- **Filename regex**: `IMG_(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})` → `YYYY-MM-DD HH:MM:SS`
- **EXIF**: `DateTime` tag (0x0132) in `YYYY:MM:DD HH:MM:SS` format (present on all Xiaomi photos)

## Photo Characteristics

- **Device**: Xiaomi (model 2311DRK48C)
- **Format**: WebP (compressed)
- **EXIF**: Contains `Make`, `Model`, `DateTime`; no `ImageDescription`
- **Logo PNGs**: No EXIF data

## Build Commands

```powershell
hugo server              # Dev server
hugo                     # Build to ./public
```

## Design Decisions

- **index.md is required**: Hugo leaf bundles need `index.md` (or `index.html`). JSON-based indexing would break theme compatibility.
- **Resources auto-discovery**: Images without front matter entries still appear in the gallery — they just lack titles and cover designations.
- **Logo convention**: Each album uses `{topic}-logo.png` as a hidden cover image. Pattern: `*-logo.png`.

## Auto-Indexing Tool

Located at `scripts/generate-image-index.py`. Scans each album directory, extracts EXIF/filename dates, and updates `index.md` `resources:` entries. Run:

```bash
python scripts/generate-image-index.py           # all albums
python scripts/generate-image-index.py --dry-run # preview only
python scripts/generate-image-index.py --dir Suzhou  # single album
```
