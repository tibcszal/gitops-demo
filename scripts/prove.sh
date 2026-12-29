#!/usr/bin/env bash
# Proves that the GitOps setup does what the README says.
# Works on a temporary branch and a temporary copy of the app. dev and prod are not touched.
set -euo pipefail

cd "$(dirname "$0")/.."
export KUBECONFIG="$PWD/.kube/config"

id="proof-$(date +%s)"
overlay="deploy/overlays/proof"
work="$(mktemp -d)"
url="$(kubectl -n argocd get application report-dev -o jsonpath='{.spec.source.repoURL}')"

say() { printf '\n%s\n' "$*"; }
pass() { printf '  PASS  %s\n' "$*"; }
fail() { printf '  FAIL  %s\n' "$*" >&2; exit 1; }

cleanup() {
  say "Cleaning up"
  [ -z "${watcher:-}" ] || kill "$watcher" 2>/dev/null || true
  kubectl -n argocd delete application "$id" --ignore-not-found --timeout=120s
  kubectl -n argocd delete appproject "$id" --ignore-not-found
  kubectl delete namespace "$id" --ignore-not-found --timeout=120s
  git push --quiet origin --delete "$id" 2>/dev/null || true
  git worktree remove --force "$work/repo" 2>/dev/null || true
  git branch --quiet -D "$id" 2>/dev/null || true
  rm -rf "$work"
}
trap cleanup EXIT

in_repo() { git -C "$work/repo" -c user.name=proofs -c user.email=proofs@example.com "$@"; }
release() { in_repo push --quiet origin "HEAD:refs/heads/$id"; }
page() { kubectl get --raw "/api/v1/namespaces/$id/services/http:server-report:80/proxy/" 2>/dev/null; }
app() { kubectl -n argocd get application "$id" -o jsonpath="{$1}" 2>/dev/null; }
replicas() { kubectl -n "$id" get deployment server-report -o jsonpath="{$1}" 2>/dev/null; }

page_shows() { page | grep -q ">$1</span>"; }
deployed() { [ "$(app .status.sync.revision)" = "$(in_repo rev-parse HEAD)" ]; }
healthy() { deployed && [ "$(app .status.sync.status) $(app .status.health.status)" = "Synced Healthy" ]; }
failed_release() { deployed && [ "$(app .status.health.status)" = Degraded ]; }
repaired() {
  [ "$(replicas .metadata.generation)" -ge "$((before + 2))" ] &&
    [ "$(replicas .status.readyReplicas)" = 2 ]
}

# wait_for SECONDS WHAT COMMAND...
wait_for() {
  local limit=$1 what=$2 start=$SECONDS
  shift 2
  until "$@"; do
    [ $((SECONDS - start)) -lt "$limit" ] || fail "$what (gave up after $limit s)"
    sleep 1
  done
  took=$((SECONDS - start))
}

say "Setting up a temporary copy of the app ($id)"
git worktree add --quiet -b "$id" "$work/repo" HEAD
mkdir "$work/repo/$overlay"
sed -e "s/^namespace: .*/namespace: $id/" -e "s/value: dev}/value: first}/" \
  deploy/overlays/dev/kustomization.yaml |
  sed '/kind: Service$/,$d' | sed '$d' >"$work/repo/$overlay/kustomization.yaml"
in_repo add -A
in_repo commit --quiet -m "Proof: start"
release

kubectl apply -f - <<EOF
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata: {name: $id, namespace: argocd}
spec:
  sourceRepos: ["$url"]
  destinations: [{server: "https://kubernetes.default.svc", namespace: $id}]
  clusterResourceWhitelist: [{group: "", kind: Namespace}]
---
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: $id
  namespace: argocd
  finalizers: [resources-finalizer.argocd.argoproj.io]
spec:
  project: $id
  source: {repoURL: "$url", targetRevision: $id, path: $overlay}
  destination: {server: "https://kubernetes.default.svc", namespace: $id}
  syncPolicy:
    automated: {prune: true, selfHeal: true}
    syncOptions: [CreateNamespace=true]
EOF
wait_for 180 "the copy did not start" healthy
page_shows first || fail "the page does not show the first version"

say "1. A change in Git is deployed by itself"
sed -i "s/value: first}/value: second}/" "$work/repo/$overlay/kustomization.yaml"
in_repo commit --quiet -am "Proof: change"
release
wait_for 180 "the change was not deployed" healthy
page_shows second || fail "the page does not show the change"
pass "live $took s after the push"

say "2. A manual change is undone"
before="$(replicas .metadata.generation)"
kubectl -n "$id" scale deployment server-report --replicas=0
wait_for 120 "the manual change was not undone" repaired
pass "someone stopped the app by hand, Argo CD had it running again in $took s"

say "3. A revert in Git rolls back"
in_repo revert --no-edit HEAD >/dev/null
release
wait_for 180 "the revert was not deployed" healthy
page_shows first || fail "the page does not show the first version again"
pass "back to the first version $took s after the push"

say "4. A broken release does not replace the working one"
: >"$work/answers"
while true; do
  if page_shows first; then echo ok; else echo down; fi >>"$work/answers"
  sleep 0.5
done &
watcher=$!
sed -i 's/value: first}/&\n      - op: add\n        path: \/spec\/template\/spec\/containers\/0\/env\/-\n        value: {name: DATA_DIR, value: \/missing}/' \
  "$work/repo/$overlay/kustomization.yaml"
in_repo commit --quiet -am "Proof: break the app"
release
wait_for 240 "Argo CD did not report the broken release" failed_release
kill "$watcher"
wait "$watcher" 2>/dev/null || true
watcher=""
total="$(wc -l <"$work/answers")"
down="$(grep -c down "$work/answers" || true)"
[ "$total" -gt 20 ] || fail "the page was only checked $total times"
[ "$down" = 0 ] || fail "the page was down in $down of $total checks"
pass "Argo CD marked it as failed, the old version answered all $total checks"
in_repo revert --no-edit HEAD >/dev/null
release
wait_for 180 "the app did not recover" healthy
pass "healthy again $took s after the revert"

say "5. prod only gets what dev already runs"
sed -i 's/newTag: .*/newTag: 99.0.0/' "$work/repo/deploy/overlays/prod/kustomization.yaml"
in_repo commit --quiet -am "Proof: skip dev"
if (cd "$work/repo" && python3 scripts/check_release.py HEAD~1) >"$work/check"; then
  fail "the release check allowed an untested version into prod"
fi
pass "refused: $(cat "$work/check")"

say "All five proofs passed."
