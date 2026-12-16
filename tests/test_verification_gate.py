"""Chiusura V1, 4.9: verification stops at the first error; pushing goes through a green suite only."""
from pathlib import Path
import os
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
REF = 'refs/heads/agents/claude-v2-ricerca-20261216'


def test_verification_and_push_scripts_are_fail_fast():
    verify = (ROOT / 'scripts/verifica.sh').read_text(encoding='utf-8')
    push = (ROOT / 'scripts/push_verificato.sh').read_text(encoding='utf-8')
    assert 'set -euo pipefail' in verify and ' -x' in verify
    assert 'set -euo pipefail' in push and push.index('./scripts/verifica.sh') < push.index('git push')
    assert '--force' not in push and ' -f' not in push


@pytest.mark.skipif(os.name == 'nt', reason='bash hook')
def test_pre_push_hook_refuses_a_red_suite_only_for_this_branch(tmp_path):
    # Never let git variables from an outer `git push` reach `git init` (it would rewrite the outer repository).
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    repo = tmp_path / 'repo'
    (repo / 'scripts').mkdir(parents=True)
    script = repo / 'scripts/verifica.sh'
    script.write_text('#!/usr/bin/env bash\necho red; exit 1\n', encoding='utf-8')
    script.chmod(0o755)
    subprocess.run(['git', 'init', '-q', str(repo)], check=True, env=env)
    hook = ROOT / '.githooks/pre-push'

    def push(ref):
        return subprocess.run(['bash', str(hook)], cwd=repo, input=f'refs/heads/x 1 {ref} 0\n', capture_output=True, text=True, env=env)
    refused = push(REF)
    assert refused.returncode == 1 and 'PUSH RIFIUTATO' in refused.stderr
    assert push('refs/heads/other').returncode == 0, 'other branches are not checked'
    script.write_text('#!/usr/bin/env bash\nexit 0\n', encoding='utf-8')
    assert push(REF).returncode == 0
