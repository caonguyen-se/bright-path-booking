# The database comes from .env (see .env.example), or from DATABASE_URL if it is set.

.DEFAULT_GOAL := help
.PHONY: help setup seed dev test

help:   ## List every command
	@awk -F ':.*## ' '/^[a-z]+:.*## / { printf "  make %-7s %s\n", $$1, $$2 }' Makefile

setup:  ## Install the Python and Node packages
	python3 -m venv .venv
	.venv/bin/pip install -r requirements.txt
	cd web && npm ci

# Asks first, because this may be the database the live site uses.
seed:   ## WIPE the database and load the export
	@printf 'This wipes the database in .env and loads the export. Type yes to continue: '; \
	read answer; [ "$$answer" = yes ] || { echo "Nothing changed."; exit 1; }
	.venv/bin/python seed.py

dev:    ## Run the API (port 8000) and the screen (port 3000); Ctrl-C stops both
	@! lsof -nP -iTCP:8000 -sTCP:LISTEN >/dev/null 2>&1 || \
		{ echo "Port 8000 is already in use. Stop whatever is using it, then run make dev again."; exit 1; }
	@.venv/bin/uvicorn main:app & api=$$!; \
	trap 'kill $$api 2>/dev/null' EXIT; trap 'exit 130' INT TERM; \
	cd web && npm run dev

test:   ## Run the tests on the server in TEST_DATABASE_URL
	.venv/bin/python -m pytest
