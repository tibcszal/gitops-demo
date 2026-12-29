"""Checks a change against the release rules. GitHub runs this on every pull request.

  1. If the app changes, dev must get a new version number.
  2. prod may only get the version that dev already runs, or go back to one it ran before.

Usage: check_release.py BASE    (BASE is what the change is compared with, e.g. origin/main)
"""

import re
import subprocess
import sys

DEV = "deploy/overlays/dev/kustomization.yaml"
PROD = "deploy/overlays/prod/kustomization.yaml"
APP = ["app/kpi", "app/Dockerfile"]
TAG = re.compile(r"newTag: [\"']?([\w.-]+)")


def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def version(commit, path):
    return TAG.search(git("show", f"{commit}:{path}"))[1]


def past_versions(commit, path):
    history = git("log", "--format=", "-p", commit, "--", path)
    return {TAG.search(line)[1] for line in history.splitlines()
            if line.startswith("+") and TAG.search(line)}


def problems(base, head="HEAD"):
    # Compare with where the change started, not with later work on the base branch.
    start = git("merge-base", base, head).strip()
    old_dev, new_dev = version(base, DEV), version(head, DEV)
    old_prod, new_prod = version(base, PROD), version(head, PROD)
    found = []
    if git("diff", "--name-only", start, head, "--", *APP) and new_dev in past_versions(base, DEV):
        found.append(f"The app changed, but dev has no new version (still {new_dev}).")
    if new_prod not in {old_prod, old_dev} | past_versions(base, PROD):
        found.append(f"prod cannot get {new_prod}: dev runs {old_dev}. Release it to dev first.")
    return found


if __name__ == "__main__":
    found = problems(sys.argv[1])
    print("\n".join(found) or "Release rules: OK")
    sys.exit(bool(found))
