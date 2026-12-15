"""Chiusura V1, 4.9: the verification script stops at the first error and the pre-push hook refuses a red suite."""
from pathlib import Path
import os
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_verification_script_is_fail_fast():
    text = (ROOT / 'scripts/verifica.sh').read_text(encoding='utf-8')
    assert 'set -euo pipefail' in text and '-x' in text  # pytest stops at the first failure too


@pytest.mark.skipif(os.name == 'nt', reason='bash hook')
def test_pre_push_hook_refuses_when_verification_fails(tmp_path):
    repo = tmp_path / 'repo'
    (repo / 'scripts').mkdir(parents=True)
    (repo / 'scripts/verifica.sh').write_text('#!/usr/bin/env bash\necho red; exit 1\n', encoding='utf-8')
    (repo / 'scripts/verifica.sh').chmod(0o755)
    subprocess.run(['git', 'init', '-q', str(repo)], check=True)
    hook = ROOT / '.githooks/pre-push'
    refused = subprocess.run(['bash', str(hook)], cwd=repo, capture_output=True, text=True)
    assert refused.returncode == 1 and 'PUSH RIFIUTATO' in refused.stderr
    (repo / 'scripts/verifica.sh').write_text('#!/usr/bin/env bash\nexit 0\n', encoding='utf-8')
    assert subprocess.run(['bash', str(hook)], cwd=repo).returncode == 0
