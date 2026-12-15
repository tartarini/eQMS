# Shortcuts for development and deployment. Run `make help`.
SHELL := /bin/bash
COMPOSE := docker compose
# Site configuration (inventory, group_vars, host_vars, vault) lives in its own folder, outside this
# repository. Default: ../samd_shef_configuration (copy deploy/ansible/site.example there to start).
QMS_SITE_DIR ?= $(abspath ../samd_shef_configuration)
export QMS_SITE_DIR
ANSIBLE := test -f "$(QMS_SITE_DIR)/inventory.ini" || { echo "No site folder at $(QMS_SITE_DIR); see docs/deployment.md"; exit 1; }; cd deploy/ansible && ansible-playbook -i "$(QMS_SITE_DIR)/inventory.ini"
ENV ?= staging
VERSION ?=

.PHONY: help dev dev-down dev-reset demo shell manage test oq ui jobs logs coverage \
        check provision deploy restore-test remote local-setup local local-backup local-restore

help:  ## Show this help
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-14s %s\n", $$1, $$2}'

# --- development -------------------------------------------------------------------
dev:  ## Start the dev stack (app :8000, mail :8025) and follow app logs
	QMS_COMMIT=$$(git rev-parse HEAD 2>/dev/null) $(COMPOSE) up --build -d
	$(COMPOSE) logs -f app

dev-down:  ## Stop the dev stack (keeps data)
	$(COMPOSE) down

dev-reset:  ## Stop the dev stack and delete its database, files and backups
	$(COMPOSE) down -v

demo:  ## Load the demo devices, users and records into the dev database
	$(COMPOSE) exec app python manage.py load_demo_data

shell:  ## Django shell in the dev app container
	$(COMPOSE) exec app python manage.py shell

manage:  ## Run a management command: make manage CMD="createsuperuser"
	$(COMPOSE) exec app python manage.py $(CMD)

test:  ## Run the test suite on the dev PostgreSQL
	$(COMPOSE) exec app python manage.py test qms

coverage:  ## Test coverage on this machine (SQLite); needs: pip install -r requirements-dev.txt
	coverage run manage.py test qms
	coverage report
	coverage html && echo "Report: htmlcov/index.html"

oq:  ## OQ evidence in ./oq_evidence, on the dev PostgreSQL, browser tests included: make oq NAME="Your Name"
	DATABASE_URL=postgres://qms:qms@localhost:5432/qms scripts/local.sh oq "$(NAME)"

ui:  ## Browser interface tests only (Playwright); make ui HEADED=1 to watch
	scripts/local.sh ui $(if $(HEADED),--headed,)

jobs:  ## Also run the scheduler (daily jobs) in development
	$(COMPOSE) --profile jobs up -d scheduler

logs:  ## Follow logs of all dev services
	$(COMPOSE) logs -f

check:  ## Lint shell scripts, Compose files and Ansible playbooks
	shellcheck deploy/scripts/*.sh deploy/apache/*.sh deploy/edge/*.sh scripts/*.sh
	$(COMPOSE) -f compose.yaml config --quiet
	cd deploy/ansible && for p in provision.yml deploy.yml restore-test.yml; do \
	  ansible-playbook -i site.example/inventory.ini --syntax-check $$p; done

# --- production / staging (Ansible) ------------------------------------------------
provision:  ## Prepare a server: make provision ENV=production
	$(ANSIBLE) --ask-become-pass provision.yml --limit $(ENV)

deploy:  ## Deploy a release: make deploy ENV=production VERSION=1.0.0
	@test -n "$(VERSION)" || (echo "Set VERSION, e.g. make deploy ENV=staging VERSION=1.0.0" && exit 1)
	$(ANSIBLE) deploy.yml --limit $(ENV) -e qms_version=$(VERSION)

restore-test:  ## Restore the latest backup into a scratch database and verify it
	$(ANSIBLE) --ask-become-pass restore-test.yml --limit $(ENV)

remote:  ## Routine work on a server: make remote ENV=production CMD="status" (see scripts/remote.sh)
	scripts/remote.sh -e $(ENV) $(CMD)

# --- local, without Docker -----------------------------------------------------------
local-setup:  ## Virtualenv + SQLite + demo data, no Docker (scripts/local.sh)
	scripts/local.sh setup

local:  ## Run the app from .venv on http://localhost:8000
	scripts/local.sh run

local-backup:  ## Back up the local database and uploads now (to backups/local/)
	scripts/local.sh backup

local-restore:  ## Restore a backup into the local data, then migrate: make local-restore BACKUP=backups/local/<folder>
	@test -n "$(BACKUP)" || (echo "Set BACKUP to a backup folder, e.g. BACKUP=backups/local/<folder>" && exit 1)
	scripts/local.sh restore "$(BACKUP)"
