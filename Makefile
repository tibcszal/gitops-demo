.PHONY: help setup up down lint test

help:   ## Show this list
	@grep -E '^[a-z]+: .*##' $(MAKEFILE_LIST) | sed 's/:.*##/\t/'

setup:  ## Install Ansible for this project only
	uv sync --quiet
	uv run ansible-galaxy collection install -r requirements.yml -p .collections >/dev/null

up: setup  ## Create the cluster, install Argo CD, deploy dev and prod
	cd ansible && uv run ansible-playbook site.yml

down: setup  ## Delete the cluster and everything in it
	cd ansible && uv run ansible-playbook teardown.yml

lint: setup  ## Check the Ansible and YAML files
	uv run yamllint .
	cd ansible && uv run ansible-lint

test:  ## Run the app's unit tests
	cd app && python3 -m unittest
