# Source collection checkpoint — 2026-11-28

Seven exact source commits and their root Git tree SHAs were retrieved from GitHub and recorded in source-pins.json. The four supplied private ZIPs were independently reconstructed as Git trees using blob contents, path names and executable/symlink modes; all four matched the recorded root trees. The repaired Sprite Forge ZIP matches commit 25203d03900b46b444bdd72a75768c33d1895ad6, despite its missing ZIP comment.

This is provenance evidence, NOT a public mirror, installation, license approval, or full security review. The private four-archive backup was verified against its embedded SHA-256 inventory. The backup itself is not included in this public repository.

## Distribution gates

- Gamedev: Apache-2.0 and NOTICE present. The archive includes sponsor imagery and documentation artwork; do not assume root license clears all media for redistribution. Review installation scope.
- Sprite Forge: MIT and third-party notices present; sample media and pixelfx credits need scope-specific review. Paid API consent behavior remains an open risk.
- img2game2d: Apache-2.0 root license; sample images/character art and symlink need review. Known continuity checker false positives remain open.
- game-dev-skills: no root LICENSE observed; reference only, no public mirror or package.
- OpenAI Game Studio, agentic-gamedev, bindaksu-gamedev: exact revisions recorded; full source and license scope not yet inspected. OpenAI scope is plugins/game-studio only.

## Local backup tool

Python 3.11+ and Git required. Run from repository root. This does not install skills or execute upstream code.

    python scripts/source_backup.py collect agentic-gamedev --dest backups
    python scripts/source_backup.py collect bindaksu-gamedev --dest backups
    python scripts/source_backup.py collect openai-game-studio --dest backups
    python scripts/source_backup.py verify ARCHIVE.zip EXPECTED_TREE_SHA
    python -m unittest discover -s tests

The collection command fetches a single exact commit over HTTPS into a temporary repository, checks the root tree, archives the selected scope, checks its tree again, and refuses to overwrite existing files. It does not create a GitHub mirror, preserve full history, or fetch LFS objects/submodules; archives with omitted or transformed Git files fail verification. Scoped archives are private collection artifacts, not complete redistribution packages; licensing review still needs surrounding notices.

## Verification and blockers

Three local unit tests passed for Git tree reconstruction, traversal rejection and multiple-root rejection; the four supplied archives matched remote Git trees. Live collection is unverified because the environment cannot resolve github.com; direct ZIP download also failed. No third-party code was run. No scheduled workflow or release is enabled yet. Stable lock remains empty until approved scopes and independently recoverable public snapshots are established.
