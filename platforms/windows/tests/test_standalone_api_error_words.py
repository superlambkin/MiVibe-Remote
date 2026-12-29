"""Every error of the API says its words with a key.

The window shows the error in the language of the user, so it needs the
key of the words.  An error without a key shows its Japanese words in
every language.
"""

from __future__ import annotations

from pathlib import Path
import re
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import web_api


class ApiErrorWordsTests(unittest.TestCase):
    """Every error of the API carries the key of its words."""

    def test_every_error_carries_a_key(self) -> None:
        source = Path(web_api.__file__).read_text(encoding="utf-8")
        # An error that is written on one line.
        single = re.findall(
            r"raise ApiError\(\s*\d+,\s*f?\"(?:[^\"\\]|\\.)*\"\s*\)", source
        )
        self.assertEqual(single, [], "an error without a key")

    def test_every_error_has_a_word_for_its_key(self) -> None:
        # The words of the errors are in the dictionary of the window.
        messages = Path(
            Path(__file__).resolve().parents[1]
            / "ui"
            / "src"
            / "i18n"
            / "messages.ts"
        )
        if not messages.is_file():
            self.skipTest("the words of the window are not here")
        text = messages.read_text(encoding="utf-8")
        source = Path(web_api.__file__).read_text(encoding="utf-8")
        keys = set(re.findall(r'key="(api\.error\.[A-Za-z]+)"', source))
        self.assertTrue(keys)
        for key in sorted(keys):
            self.assertIn(f'"{key}"', text, key)
            # The word is in every language.
            self.assertEqual(text.count(f'"{key}"'), 3, key)


if __name__ == "__main__":
    unittest.main()
