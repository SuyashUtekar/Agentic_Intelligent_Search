UV ?= uv
PYTHON ?= python3
HOST ?= 127.0.0.1
PORT ?= 4040
VENV_PYTHON := .venv/bin/python
UVICORN := .venv/bin/uvicorn

.PHONY: help setup install run

help:
	@printf '%s\n' \
	  'make setup  Create .venv, install requirements, and copy .env.example if needed' \
	  'make install Install requirements into .venv' \
	  'make run    Start the local UI at http://$(HOST):$(PORT)' \
	  'Override the port with: make run PORT=8000'

setup:
	$(UV) venv --python $(PYTHON)
	$(UV) pip install --python $(VENV_PYTHON) -r requirements.txt
	@if [ ! -f .env ]; then cp .env.example .env; echo 'Created .env from .env.example; fill in your org endpoints and credentials.'; fi

install:
	$(UV) venv --python $(PYTHON)
	$(UV) pip install --python $(VENV_PYTHON) -r requirements.txt

run:
	@test -x $(UVICORN) || { echo 'Dependencies missing. Run: make setup'; exit 1; }
	$(UVICORN) intelligent_search.web.app:app --host $(HOST) --port $(PORT)
