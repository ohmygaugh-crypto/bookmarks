from __future__ import annotations

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from bookmark_intel.bookmarks import load_brave_bookmarks
from bookmark_intel.pipeline import run_analysis


class BookmarkIntelTests(unittest.TestCase):
    def _write_sample_bookmarks(self, path: Path) -> None:
        payload = {
            "roots": {
                "bookmark_bar": {
                    "type": "folder",
                    "name": "Bookmarks Bar",
                    "children": [
                        {
                            "type": "folder",
                            "name": "Security",
                            "children": [
                                {
                                    "type": "url",
                                    "id": "1",
                                    "guid": "guid-1",
                                    "name": "OWASP Top 10",
                                    "url": "https://owasp.org/www-project-top-ten/",
                                    "date_added": "13360000000000000",
                                }
                            ],
                        },
                        {
                            "type": "url",
                            "id": "2",
                            "guid": "guid-2",
                            "name": "HSK Chinese Study Plan",
                            "url": "https://www.hsk.academy/en/hsk-3-vocabulary-list.html",
                            "date_added": "13360010000000000",
                        },
                    ],
                }
            }
        }
        path.write_text(json.dumps(payload), encoding="utf-8")

    def test_load_brave_bookmarks(self) -> None:
        with TemporaryDirectory() as td:
            bookmarks_path = Path(td) / "Bookmarks"
            self._write_sample_bookmarks(bookmarks_path)
            records = load_brave_bookmarks(bookmarks_path)
            self.assertEqual(len(records), 2)
            self.assertEqual(records[0].source_root, "bookmark_bar")
            self.assertIn("Security", records[0].folder_path)
            self.assertTrue(records[0].domain.endswith("owasp.org"))

    def test_pipeline_outputs(self) -> None:
        with TemporaryDirectory() as td:
            root = Path(td)
            bookmarks_path = root / "Bookmarks"
            self._write_sample_bookmarks(bookmarks_path)

            logseq_dir = root / "logseq"
            logseq_dir.mkdir()
            (logseq_dir / "journal.md").write_text(
                "- revisit https://owasp.org/www-project-top-ten/ for security architecture notes\n",
                encoding="utf-8",
            )

            output_dir = root / "out"
            result = run_analysis(
                bookmarks_file=bookmarks_path,
                output_dir=output_dir,
                logseq_dir=logseq_dir,
            )
            self.assertEqual(result.input_bookmark_count, 2)
            self.assertEqual(result.analyzed_bookmark_count, 2)
            self.assertTrue((output_dir / "bookmarks_enriched.csv").exists())
            self.assertTrue((output_dir / "topic_summary.md").exists())
            rows = (output_dir / "bookmarks_enriched.csv").read_text(encoding="utf-8")
            self.assertIn("cyber_security", rows)


if __name__ == "__main__":
    unittest.main()
