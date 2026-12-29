# Runbook

Run everything from the root of the repository, on the machine with the cluster. First:

```sh
export KUBECONFIG=$PWD/.kube/config
```

## Log in to Argo CD

The user is `admin`. The password is made new with every cluster:

```sh
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath='{.data.password}' | base64 -d; echo
```

From another computer, open a tunnel first. Close the browser tabs before you close it.

```sh
ssh -L 18080:127.0.0.1:18080 -L 18081:127.0.0.1:18081 -L 18082:127.0.0.1:18082 USER@MACHINE
```

## Release a version

1. Change the app, and `newTag` in `deploy/overlays/dev/kustomization.yaml`, in one pull
   request. Merge it when the checks pass.
2. Check `dev`: the new version is in the top right corner.
3. Change `newTag` in `deploy/overlays/prod/kustomization.yaml` to the same version, in a new
   pull request.

## Roll back

Press **Revert** on the merged pull request, and merge the pull request that makes.

Do not repair it with `kubectl`: Argo CD undoes that within seconds.

## See what is wrong

```sh
kubectl -n argocd get applications
kubectl -n report-dev get pods
kubectl -n report-dev describe pods | tail -20
kubectl -n report-dev logs deployment/server-report
```

| What you see | What it means | What to do |
|---|---|---|
| `Degraded`, one new pod is not ready | The new version is broken, the old one still serves | Roll back, then read the log of the new pod |
| `ImagePullBackOff` | The image does not exist, or the registry refuses | Check the version in `newTag`; if it is right, the registry may be limiting downloads, so wait |
| `OutOfSync` for more than a minute | Argo CD cannot apply the files | Open the application in Argo CD, the error is at the top |
| `Unknown` | Argo CD cannot read the repository | See below |
| `make up` stops with "MB of memory is free" | Less than 4 GB is free | Stop something else |

### Argo CD cannot read the repository

`make up` checks this too. By hand, from inside Argo CD:

```sh
kubectl -n argocd exec deployment/argocd-repo-server -c argocd-repo-server -- \
  git ls-remote https://github.com/tibcszal/gitops-demo.git refs/heads/main
```

- `Could not resolve host`: DNS in the cluster. Look at `kubectl -n kube-system get pods`.
- It hangs: the machine has no internet, or a firewall blocks it.
- It prints a commit: Git is fine, look at `kubectl -n argocd logs deployment/argocd-repo-server`.

## Upgrade Argo CD

Change `argocd_version` and `argocd_checksum` in `ansible/group_vars/all.yml` in a pull
request. The new checksum:

```sh
curl -sL https://raw.githubusercontent.com/argoproj/argo-cd/VERSION/manifests/install.yaml | sha256sum
```

After the merge, run `git pull` and `make up` on the machine. Argo CD does not upgrade itself.

## Start again

Nothing in the cluster is worth a backup, because Git has everything:

```sh
make down && make up
```
