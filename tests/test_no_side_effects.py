import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {"__pycache__", ".git"}
TEXT_EXT = {".py", ".json", ".md", ".txt", ".mmd", ".tla", ".cfg", ".html", ".sh"}

NETWORK = re.compile(r"^\s*(import|from)\s+(socket|urllib|http|requests|smtplib|ftplib)\b", re.M)
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE = re.compile(r"(\(\d{3}\)\s*|\b\d{3}[-.])\d{3}[-.]\d{4}\b")
LOCAL_PATH = re.compile(r"/(workspace|Users|home)/")
SECRET = re.compile(r"(api[_-]?key|secret|token|password)\s*[:=]\s*['\"][A-Za-z0-9_\-]{8,}", re.I)
CLIENT = re.compile(r"nat" + r"ure|vill" + r"age|kama" + r"ran", re.I)


def project_files():
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            if os.path.splitext(f)[1] in TEXT_EXT:
                yield os.path.join(base, f)


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


class NoSideEffectsTests(unittest.TestCase):
    def test_python_modules_make_no_network_calls(self):
        for path in project_files():
            if path.endswith(".py") and os.path.basename(os.path.dirname(path)) != "tests":
                self.assertIsNone(NETWORK.search(read(path)), path)

    def test_no_emails(self):
        for path in project_files():
            self.assertIsNone(EMAIL.search(read(path)), path)

    def test_no_phone_numbers(self):
        for path in project_files():
            self.assertIsNone(PHONE.search(read(path)), path)

    def test_no_local_absolute_paths(self):
        for path in project_files():
            self.assertIsNone(LOCAL_PATH.search(read(path)), path)

    def test_no_secrets(self):
        for path in project_files():
            self.assertIsNone(SECRET.search(read(path)), path)

    def test_no_client_names(self):
        for path in project_files():
            self.assertIsNone(CLIENT.search(read(path)), path)

    def test_no_raw_snapshots(self):
        for base, _, files in os.walk(ROOT):
            for f in files:
                self.assertFalse(f.endswith(".raw"), f)


if __name__ == "__main__":
    unittest.main()
