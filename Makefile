ifeq ($(OS),Windows_NT)
PYTHON ?= python
else
PYTHON ?= python3
endif

.PHONY: test test-engine test-server build-engine web

# The engine Makefile detects Windows_NT vs POSIX by itself.
test: test-engine test-server

test-engine:
	$(MAKE) -C engine test

test-server:
	$(PYTHON) -m unittest discover -s server/tests -v

build-engine:
	$(MAKE) -C engine all

# Serve the build-free web client on http://localhost:8000/.
web:
	$(PYTHON) -m http.server 8000 --directory clients/web
