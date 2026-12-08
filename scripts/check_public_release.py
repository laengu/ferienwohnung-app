#!/usr/bin/env python3
"""Lightweight pre-publication hygiene check; not a substitute for Gitleaks."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SKIP_DIRS = {'.git', '__pycache__', '.venv', 'venv'}
SUFFIXES = {'.py', '.js', '.md', '.html', '.css', '.yml', '.yaml', '.txt', '.json'}
PRIVATE_FILE_PATTERNS = [
    re.compile(x, re.I) for x in (
        r'(^|/)(compose|docker-compose)\.ya?ml$',
        r'(^|/)\.env(\..*)?$',
        r'\.(pem|key|p12|pfx|sqlite3?|db|dump|bak|sarif)$',
    )
]
PRIVATE_CONTENT = [
    (re.compile(r'\b192\.168\.\d{1,3}\.\d{1,3}\b'), 'private LAN address'),
    (re.compile(r'\b10\.\d{1,3}\.\d{1,3}\.\d{1,3}\b'), 'private LAN address'),
    (re.compile(r'(?i)\b[A-Za-z0-9._%+-]+@icloud\.com\b'), 'private contact address'),
    (re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'), 'embedded private key'),
    (re.compile(r'gh[pousr]_[a-zA-Z0-9]{20,}'), 'GitHub token-like string'),
]

errors = []
for f in ROOT.rglob('*'):
    if not f.is_file():
        continue
    rel = f.relative_to(ROOT)
    if any(part in SKIP_DIRS for part in rel.parts):
        continue
    name = rel.as_posix()
    if any(pattern.search(name) for pattern in PRIVATE_FILE_PATTERNS):
        errors.append(f'Do not publish local/private file: {name}')
        continue
    if f.suffix not in SUFFIXES and f.name not in {'Dockerfile', '.dockerignore', '.gitignore'}:
        continue
    content = f.read_text('utf-8')
    # This file needs test patterns but should not match itself.
    if name == 'scripts/check_public_release.py':
        continue
    for pattern, issue in PRIVATE_CONTENT:
        if pattern.search(content):
            errors.append(f'{name}: potential {issue}')
if not (ROOT/'LICENSE').is_file():
    errors.append('LICENSE file missing')
if errors:
    print('Public release hygiene check failed:')
    print('\n'.join(f'  - {issue}' for issue in errors))
    sys.exit(1)
print('Public release hygiene check OK (not a full secret/security audit)')
