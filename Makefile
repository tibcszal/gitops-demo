.PHONY: help setup up down prove lint test

help:   ## Show this list
	@grep -E '^[a-z]+: .*##' $(MAKEFILE_LIST) | sed 's/:.*##/\t/'

setup:  ## Install Ansible for this project only
	uv sync --quiet
	uv run ansible-galaxy collection install -r requirements.yml -p .collections >/dev/null

up: setup  ## Create the cluster, install Argo CD, deploy dev and prod
	cd ansible && uv run ansible-playbook site.yml $(ARGS)

down: setup  ## Delete the cluster and everything in it
	cd ansible && uv run ansible-playbook teardown.yml

prove:  ## Prove that deploying, undoing and rolling back work
	./scripts/prove.sh

lint: setup  ## Check the Ansible and YAML files
	uv run yamllint .
	cd ansible && uv run ansible-lint

test:  ## Run the unit tests
	cd app && python3 -m unittest
	cd scripts && python3 -m unittest
