#!/bin/sh
# Serves one empty repository that anyone inside the demo can push to.
set -eu
repo=/srv/git/gitops-demo.git
[ -d "$repo" ] || git init --quiet --bare --initial-branch=main "$repo"
exec git daemon --reuseaddr --export-all --enable=receive-pack --base-path=/srv/git /srv/git
