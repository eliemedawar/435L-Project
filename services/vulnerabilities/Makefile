# Makefile for the Vulnerabilities Service. Developed by: Marc Bteich.
# Run from this folder (services/vulnerabilities), e.g.  make test
# Every target is repeatable; paths are relative to the repository root (two levels up).

SERVICE   := vulnerabilities
PORT      := 5007
HOST_PORT := 6007
ROOT      := ../..
IMAGE     := sidrms-$(SERVICE):2.0
NETWORK   ?= sidrms-net
DATA_VOLUME ?= sidrms-data

CONTAINER := sidrms-$(SERVICE)-solo

# The project's virtual environment when it exists, otherwise the python on PATH.
ifneq ($(wildcard $(ROOT)/.venv/Scripts/python.exe),)
  PYTHON := $(ROOT)/.venv/Scripts/python.exe
  PYB    := $(ROOT)/.venv/Scripts/pyb.exe
else ifneq ($(wildcard $(ROOT)/.venv/bin/python),)
  PYTHON := $(ROOT)/.venv/bin/python
  PYB    := $(ROOT)/.venv/bin/pyb
else
  PYTHON := python
  PYB    := pyb
endif

.PHONY: help install build test coverage profile docker-build docker-run docker-logs docker-stop clean package

help:          ## List the targets
	@grep -E '^[a-z-]+:.*##' Makefile | sed 's/:.*##/ -/'

install:       ## Install runtime + development dependencies (pytest, coverage, profilers, PyBuilder)
	$(PYTHON) -m pip install -r $(ROOT)/requirements-dev.txt

build:         ## PyBuilder: clean, run the tests, package the service (target/dist)
	$(PYB) -C --no-venvs

test:          ## Run this service's pytest suite on a temporary database
	cd $(ROOT) && "$(abspath $(PYTHON))" -m pytest services/$(SERVICE)/tests -v

coverage:      ## pytest with line coverage of this service (terminal + target/htmlcov)
	cd $(ROOT) && "$(abspath $(PYTHON))" -m pytest services/$(SERVICE)/tests -q --cov=services/$(SERVICE) --cov-config=services/$(SERVICE)/coverage.ini \
		--cov-report=term-missing --cov-report=html:services/$(SERVICE)/target/htmlcov

profile:       ## cProfile, line_profiler and memory_profiler on the repeatable workload
	cd $(ROOT) && "$(abspath $(PYTHON))" services/$(SERVICE)/profiling/run_profiles.py

docker-build:  ## Build the container image (build context = repository root)
	cd $(ROOT) && docker build -f services/$(SERVICE)/Dockerfile -t $(IMAGE) .

docker-run:    ## Run the image alone: secrets from .env, data in the sidrms-data volume, port $(HOST_PORT)->$(PORT)
	docker run -d --name $(CONTAINER) --network $(NETWORK) --env-file $(ROOT)/.env -e DATABASE_URL=sqlite:////data/sidrms.db \
		-v $(DATA_VOLUME):/data -p $(HOST_PORT):$(PORT) $(IMAGE)

docker-logs:   ## Show the container's logs
	docker logs --tail 50 $(CONTAINER)

docker-stop:   ## Stop and remove the standalone container
	-docker rm -f $(CONTAINER)

package:       ## Source distribution only (no tests), via PyBuilder
	$(PYB) -C --no-venvs clean publish

clean:         ## Remove build output, coverage data and caches
	$(PYTHON) -c "import shutil, glob; [shutil.rmtree(p, ignore_errors=True) for p in ['target', 'build_src', '.pybuilder'] + glob.glob('**/__pycache__', recursive=True)]"
