# Bookmark Intel

Analyze large Brave bookmark collections (15K+) and auto-group them by topic so you can run a second pass for project tagging and personal relevance.

## What this gives you

- Ingests Brave/Chromium `Bookmarks` JSON
- Auto-classifies each bookmark into topical buckets (cyber security, Chinese learning, botany/agriculture/biohacking, food/recipes, data viz/3D, fullstack architecture, self-improvement, side-project ideas)
- Optionally enriches confidence from Logseq note overlap (URL mentions in journals/pages)
- Exports files for second-pass review and manual tagging

## Setup (uv + venv)

```bash
uv venv .venv
source .venv/bin/activate
uv pip install -e .
```

## Run analysis

### 1) Locate Brave bookmarks file

Common locations:

- Linux: `~/.config/BraveSoftware/Brave-Browser/Default/Bookmarks`
- macOS: `~/Library/Application Support/BraveSoftware/Brave-Browser/Default/Bookmarks`
- Windows: `%LOCALAPPDATA%\BraveSoftware\Brave-Browser\User Data\Default\Bookmarks`

### 2) Run command

```bash
bookmark-intel analyze \
  --bookmarks-file "/path/to/Bookmarks" \
  --logseq-dir "/path/to/logseq" \
  --output-dir "./outputs/bookmark-pass-1"
```

If you do not want Logseq enrichment, omit `--logseq-dir`.

## Output files

Inside `--output-dir`:

- `bookmarks_enriched.csv` - full bookmark dataset with topics, confidence, term matches
- `bookmarks_enriched.json` - JSON version of enriched rows
- `second_pass_tagging_queue.csv` - same rows with blank fields (`project_tag`, `why_important`, `next_action`) for manual curation
- `low_confidence_review.csv` - entries that need extra taxonomy tuning
- `topic_summary.md` - readable summary + topic distribution + samples
- `run_metadata.json` - run settings and artifact paths

## Taxonomy customization

Create an editable copy of the built-in taxonomy:

```bash
bookmark-intel scaffold-taxonomy --output-file "./taxonomy/custom_taxonomy.json"
```

Then run with:

```bash
bookmark-intel analyze \
  --bookmarks-file "/path/to/Bookmarks" \
  --taxonomy-file "./taxonomy/custom_taxonomy.json"
```

## Suggested workflow for your spring cleaning

1. Run pass 1 with default taxonomy.
2. Open `topic_summary.md` + `low_confidence_review.csv`.
3. Tune taxonomy keywords/domains.
4. Re-run pass 1.
5. Use `second_pass_tagging_queue.csv` to fill:
   - `project_tag` (which side project or area this serves)
   - `why_important` (why it caught your eye)
   - `next_action` (read, implement, archive, etc.)
