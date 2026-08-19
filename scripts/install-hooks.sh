#!/usr/bin/env bash
# Installs the repo's git hooks. Safe to re-run.
set -euo pipefail
repo_root="$(git rev-parse --show-toplevel)"
ln -sf ../../scripts/pre-commit "$repo_root/.git/hooks/pre-commit"
echo "installed: .git/hooks/pre-commit -> scripts/pre-commit"
