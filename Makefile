PYTHON ?= python3

.PHONY: check
check:
	bash -n scripts/prepare_manifests.sh
	$(PYTHON) -m unittest discover -s tests -v
