#!/usr/bin/env python3
"""Verify the pushed Git release tag matches the app version."""
import re
import sys
from pathlib import Path
if len(sys.argv) != 2:
    raise SystemExit('Usage: python scripts/verify_release_tag.py vX.Y.Z')
tag = sys.argv[1]
version = re.search(r"^APP_VERSION\s*=\s*['\"]([^'\"]+)",
                    (Path(__file__).resolve().parents[1] / 'app.py').read_text(), re.M)
if not version or not re.fullmatch(r'v[0-9]+\.[0-9]+\.[0-9]+', tag) or tag != 'v'+version.group(1):
    raise SystemExit(f'Release tag {tag!r} does not match application version: {version.group(1) if version else "unknown"}')
print('Release tag and application version match:', tag)
