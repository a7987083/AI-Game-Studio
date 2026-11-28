# Mirror and update policy

1. Register source and scope. Inspect licenses, notices, dependencies, scripts and bundled asset rights at an exact commit.
2. Create an independently owned backup repository only after redistribution approval for the intended scope. A public upstream is not permission to republish everything. Preserve original copyright notices.
3. Fetch the approved commit and keep a protected, uniquely named stable ref/tag. Do not use destructive push --mirror, force push, pruning of approved refs, or rewrite history. For a monorepo plugin use an independently reviewed scoped snapshot, retaining provenance.
4. Verify a fresh clone and offline bundle against the approved revision and record checksum and source commit.
5. Only then set stable lock, activate skill and add local install mapping. References must point to an owned backup, not a moving upstream branch.
6. Check candidate HEADs at most once per day; one serial git ls-remote per candidate, no retry loop. Updates require human review, test evidence and non-destructive promotion. A deleted upstream must not remove the stable mirror or offline bundle.
7. CI must not execute candidate scripts or possess generation credentials. Use least privilege. The bootstrap has no scheduled workflow yet.
