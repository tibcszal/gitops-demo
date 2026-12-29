# gitops-demo

[![ci](https://github.com/tibcszal/gitops-demo/actions/workflows/ci.yml/badge.svg)](https://github.com/tibcszal/gitops-demo/actions/workflows/ci.yml)

A small web app that is deployed to `dev` and `prod` only by changing Git. Ansible builds a
Kubernetes cluster with Argo CD on one machine, and Argo CD keeps the cluster the same as
the `main` branch of this repository.

This is a learning project, not a production setup. What would be different in a company
is [listed below](#known-limits).

```mermaid
flowchart LR
  pr[Pull request] --> ci[GitHub Actions]
  ci -->|checks passed, merge| main[(main branch)]
  ci -->|publishes| image[(App image<br>ghcr.io)]
  subgraph cluster[kind cluster, built by Ansible]
    argo[Argo CD]
    argo -->|deploys| dev[dev<br>2 pods]
    argo -->|deploys| prod[prod<br>2 pods]
  end
  argo -->|looks every 30 s| main
  image --> dev
  image --> prod
```

## Does it work?

`make prove` shows it, on a temporary branch and a temporary copy of the app. GitHub Actions
builds everything from nothing and runs it for every pull request. One run on my home
server:

| What is proven | Result |
|---|---|
| A change in Git is deployed by itself | live 55 s after the push |
| A manual change in the cluster is undone | app stopped by hand, running again in 4 s |
| A revert in Git rolls back | 57 s after the push |
| A broken release does not replace the working one | marked as failed, the old version answered all 168 checks |
| `prod` only gets a version that `dev` already runs | refused before the merge |

## Run it

You need Linux, `docker`, `kind`, `kubectl`, `make`, [`uv`](https://docs.astral.sh/uv/) and
4 GB of free memory. The cluster cannot use more than 3 GB.

```sh
make up      # about 3 minutes; running it again changes nothing
make prove   # the five proofs; needs push access, so use your own fork
make down    # deletes everything
```

To use a fork, change `git_url` in [`ansible/group_vars/all.yml`](ansible/group_vars/all.yml).

| Address | What |
|---|---|
| http://127.0.0.1:18080 | Argo CD, [how to log in](docs/runbook.md#log-in-to-argo-cd) |
| http://127.0.0.1:18081 | the app in `dev` |
| http://127.0.0.1:18082 | the app in `prod` |

The ports are only open on the machine itself.

## How a change gets to prod

1. A pull request changes the app and gives `dev` a new version number. GitHub Actions tests
   it, publishes the image and runs the proofs.
2. After the merge, Argo CD updates `dev`.
3. A second pull request gives `prod` the same version.

[`scripts/check_release.py`](scripts/check_release.py) refuses a changed app without a new
version, and a version for `prod` that `dev` does not run yet. `main` only takes pull
requests with passed checks. Going back is a revert, see the [runbook](docs/runbook.md).

## What is in here

| Folder | What |
|---|---|
| `app/` | The app: a server report with sample data, in Python without dependencies |
| `deploy/` | What runs in the cluster: a shared base, and what differs in `dev` and `prod` |
| `platform/` | Argo CD and its settings |
| `ansible/` | Builds the cluster, installs Argo CD, tells it what to deploy |
| `scripts/` | The five proofs and the release rules |

![The server report in dev](docs/server-report.png)

## Choices

- **The readiness check loads the data.** A pod that cannot show the report gets no traffic,
  which is what stops a broken release. The liveness check only asks if the process runs,
  because a restart does not repair bad data.
- **Old pods stay until a new one is ready** (`maxUnavailable: 0`).
- **The app has few rights.** It is not root, its disk is read-only, and the namespaces
  refuse pods that ask for more.
- **Argo CD has limits too.** Its project only allows this repository and these two
  namespaces.
- **Ansible asks first.** Before it deploys, it checks from inside Argo CD's own pod that the
  repository can be reached.
- **Versions are pinned.** Base images by digest, GitHub actions by commit, downloads by checksum.

## Known limits

| | Here | In a company |
|---|---|---|
| Machines | One, so a hardware failure stops everything | Several, often a separate cluster for `prod` |
| Argo CD | One copy of each part, one admin user | Several copies, single sign-on, rights per team |
| Repository access | Public, no login | Private, with a read-only key from a secret manager |
| New commits | Argo CD looks every 30 s | Git tells Argo CD (webhook) |
| Connection | HTTP on the machine itself | HTTPS |
| Approval | The checks | The checks and a second person |
| Monitoring | None | Metrics and alerts, for the app and for Argo CD |
