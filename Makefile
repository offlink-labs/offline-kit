SHELL := /bin/bash
# This file has no includes: preserve its complete filename instead of splitting
# MAKEFILE_LIST on whitespace (a renamed SSD or user path can contain spaces).
# macOS make prefixes its first MAKEFILE_LIST entry with one separator space.
# Use Bash slicing: escaping a hash operator here differs across make versions.
shell_quote = '$(subst ','"'"',$(1))'
ROOT := $(shell toolkit_makefile=$(call shell_quote,$(MAKEFILE_LIST)); if [ "$${toolkit_makefile:0:1}" = ' ' ]; then toolkit_makefile=$${toolkit_makefile:1}; fi; CDPATH= cd -- "$$(dirname -- "$$toolkit_makefile")" && pwd -P)
# Prefer the SSD-managed interpreter; retain explicit PYTHON overrides.
PYTHON ?= $(shell if [ -x $(call shell_quote,$(ROOT)/projects/offline-lab/.venv/bin/python) ]; then printf '%s' $(call shell_quote,$(call shell_quote,$(ROOT)/projects/offline-lab/.venv/bin/python)); else printf '%s' python3; fi)
MODEL ?= gemma3:1b
PACK ?= programming
NAME ?=
URL ?=
KIND ?= reference
BRANCH ?= auto
FILE ?=
MSG ?=
FROM ?=
INTO ?=
Q ?=
REGION ?= us-georgia
WEST ?=
SOUTH ?=
EAST ?=
NORTH ?=
.PHONY: help plan setup-online setup-offline doctor start stop chat offline-test projects-open python-api repos-status repos-update projects-pull repo-add project-stage project-commit project-push project-merge index index-verify index-stats search maps-query maps-bbox maps-regions maps-convert library-list library-plan library-download library-verify library-update kiwix-status kiwix-open travel-validate travel-query travel-status translation-status translate translation-prepare-runtime semantic-status semantic-build semantic-search ask ai-evaluate graph-benchmark sync sync-local test lint
.PHONY: ui-build ui-serve
.PHONY: product-contract-check
UI_PORT ?= 8000
UI_PYTHON ?= $(ROOT)/projects/offline-lab/.venv/bin/python
# On the supported macOS arm64 target, select the reviewed checkout-local
# wrappers even when the caller's interactive PATH is stale.
UI_BUILD_TOOLS := $(shell if [ "$$(uname -s)" = Darwin ] && [ "$$(uname -m)" = arm64 ] && [ -x $(call shell_quote,$(ROOT)/scripts/ui-build-tools/node) ] && [ -x $(call shell_quote,$(ROOT)/scripts/ui-build-tools/npm) ]; then printf '%s' $(call shell_quote,$(ROOT)/scripts/ui-build-tools); fi)
ui-build:
	@PATH="$(if $(UI_BUILD_TOOLS),$(UI_BUILD_TOOLS):)$$PATH" $(PYTHON) "$(ROOT)/scripts/check_build_toolchain.py"
	@PATH="$(if $(UI_BUILD_TOOLS),$(UI_BUILD_TOOLS):)$$PATH" $(PYTHON) "$(ROOT)/scripts/build_ui.py"
ui-serve:
	@test -x "$(UI_PYTHON)" || { echo "UI Python environment missing: $(ROOT)/projects/offline-lab/.venv; restore it with the offline rebuild steps in docs/OFFLINE_REBUILD.md." >&2; exit 1; }
	@"$(UI_PYTHON)" -c 'import uvicorn' >/dev/null 2>&1 || { echo "Uvicorn missing from $(UI_PYTHON); restore the locked offline-lab environment before serving." >&2; exit 1; }
	@PYTHONPATH="$(ROOT)/src" "$(UI_PYTHON)" -m offline_kit.cli_server --port "$(UI_PORT)"
product-contract-check:
	@$(PYTHON) "$(ROOT)/scripts/check_product_contracts.py"
help:
	@bash "$(ROOT)/bootstrap.sh" help
test:
	@cd "$(ROOT)" && $(PYTHON) -m unittest discover -s tests -v
lint:
	@bash -n "$(ROOT)/bootstrap.sh"
	@$(PYTHON) -m py_compile "$(ROOT)"/scripts/*.py
plan:
	@bash "$(ROOT)/bootstrap.sh" plan
setup-online:
	@bash "$(ROOT)/bootstrap.sh" setup-online
setup-offline:
	@bash "$(ROOT)/bootstrap.sh" setup-offline
start:
	@bash "$(ROOT)/bootstrap.sh" start
stop:
	@bash "$(ROOT)/scripts/stop_local_listeners.sh"
	@bash "$(ROOT)/bootstrap.sh" stop
chat:
	@bash "$(ROOT)/bootstrap.sh" chat "$(MODEL)"
doctor:
	@bash "$(ROOT)/bootstrap.sh" doctor
offline-test:
	@bash "$(ROOT)/bootstrap.sh" offline-test
projects-open:
	@open "$(ROOT)/projects"
python-api:
	@cd "$(ROOT)/projects/offline-lab" && UV_CACHE_DIR="$(ROOT)/cache/uv" UV_PYTHON_INSTALL_DIR="$(ROOT)/python" uv run --offline --frozen uvicorn main:app --host 127.0.0.1 --port 8000
repos-status:
	@$(PYTHON) "$(ROOT)/scripts/repos.py" status
repos-update:
	@$(PYTHON) "$(ROOT)/scripts/repos.py" update --kind reference
projects-pull:
	@$(PYTHON) "$(ROOT)/scripts/repos.py" update --kind personal
repo-add:
	@$(PYTHON) "$(ROOT)/scripts/repos.py" add --name "$(NAME)" --url "$(URL)" --kind "$(KIND)" --branch "$(BRANCH)"
project-stage:
	@$(PYTHON) "$(ROOT)/scripts/repos.py" stage --name "$(NAME)" --file "$(FILE)"
project-commit:
	@$(PYTHON) "$(ROOT)/scripts/repos.py" commit --name "$(NAME)" --message "$(MSG)"
project-push:
	@$(PYTHON) "$(ROOT)/scripts/repos.py" push --name "$(NAME)"
project-merge:
	@$(PYTHON) "$(ROOT)/scripts/repos.py" merge --name "$(NAME)" --from-branch "$(FROM)" $(if $(INTO),--into "$(INTO)",)
index:
	@$(PYTHON) "$(ROOT)/scripts/index.py" run
index-stats:
	@$(PYTHON) "$(ROOT)/scripts/index.py" stats
index-verify:
	@$(PYTHON) "$(ROOT)/scripts/index.py" verify
search:
	@$(PYTHON) "$(ROOT)/scripts/index.py" search "$(Q)"
maps-query:
	@$(PYTHON) "$(ROOT)/scripts/maps.py" name "$(Q)" --region "$(REGION)"
maps-bbox:
	@$(PYTHON) "$(ROOT)/scripts/maps.py" bbox --region "$(REGION)" --west "$(WEST)" --south "$(SOUTH)" --east "$(EAST)" --north "$(NORTH)"
maps-regions:
	@$(PYTHON) "$(ROOT)/scripts/maps.py" regions
maps-convert:
	@$(PYTHON) "$(ROOT)/scripts/maps.py" convert --region "$(REGION)"
library-list:
	@$(PYTHON) "$(ROOT)/scripts/library.py" list
library-plan:
	@$(PYTHON) "$(ROOT)/scripts/library.py" plan --pack "$(PACK)"
library-download:
	@$(PYTHON) "$(ROOT)/scripts/library.py" download --pack "$(PACK)"
library-update:
	@$(PYTHON) "$(ROOT)/scripts/library.py" update --pack "$(PACK)"
library-verify:
	@$(PYTHON) "$(ROOT)/scripts/library.py" verify --pack "$(PACK)"
kiwix-status:
	@$(PYTHON) "$(ROOT)/scripts/kiwix.py" status
kiwix-open:
	@$(PYTHON) "$(ROOT)/scripts/kiwix.py" open
travel-validate:
	@$(PYTHON) "$(ROOT)/scripts/travel.py" validate
travel-query:
	@$(PYTHON) "$(ROOT)/scripts/travel.py" query $(if $(COUNTRY),--country "$(COUNTRY)",) $(if $(CITY),--city "$(CITY)",)
travel-status:
	@$(PYTHON) "$(ROOT)/scripts/travel.py" status
translation-status:
	@$(PYTHON) "$(ROOT)/scripts/ai.py" translation-status
translate:
	@$(PYTHON) "$(ROOT)/scripts/ai.py" translate --from "$(FROM)" --to "$(TO)" $(if $(GLOSSARY),--glossary "$(GLOSSARY)",) "$(Q)"
translation-prepare-runtime:
	@$(PYTHON) "$(ROOT)/scripts/prepare_bergamot_runtime.py"
semantic-status:
	@$(PYTHON) "$(ROOT)/scripts/ai.py" semantic-status
semantic-build:
	@$(PYTHON) "$(ROOT)/scripts/ai.py" semantic-build --model "$(MODEL)"
semantic-search:
	@$(PYTHON) "$(ROOT)/scripts/ai.py" semantic-search "$(Q)" --model "$(MODEL)"
ask:
	@$(PYTHON) "$(ROOT)/scripts/ai.py" ask "$(Q)" --model "$(MODEL)"
ai-evaluate:
	@$(PYTHON) "$(ROOT)/scripts/ai.py" evaluate
graph-benchmark:
	@$(PYTHON) "$(ROOT)/scripts/ai.py" graph-benchmark "$(REPORT)"
sync-local: index
sync:
	@echo "Updating registered repositories when GitHub is reachable, then indexing local files"
	@failed=0; \
	  if command -v curl >/dev/null 2>&1 && curl -sIL --fail --connect-timeout 3 --max-time 6 https://github.com/ >/dev/null 2>&1; then \
	    $(PYTHON) "$(ROOT)/scripts/repos.py" update --kind reference || failed=1; \
	    $(PYTHON) "$(ROOT)/scripts/repos.py" update --kind personal || failed=1; \
	  else echo "GitHub unreachable: only local indexing"; fi; \
	  $(PYTHON) "$(ROOT)/scripts/index.py" run || failed=1; \
	  exit $$failed
# Content profiles: starter (default), travel, maps; individual PACK also supported.
PROFILE ?= starter
MAX_GB ?= 2
KIWIX_ENABLE ?= 0
CONTENT_TOOL = $(PYTHON) "$(ROOT)/scripts/content.py"
CONTENT_TARGET = $(if $(strip $(PACK_OVERRIDE)),--pack "$(PACK_OVERRIDE)",--profile "$(PROFILE)")
CONTENT_KIWIX_FLAG = $(if $(filter 1 true yes,$(KIWIX_ENABLE)),--enable-kiwix-download,)
.PHONY: content-list content-plan content-install content-update content-verify content-status content-sync content-manifest-validate content-manifest-migrate

BACKUP_DIR ?=
RESTORE_ROOT ?=
.PHONY: backup-plan backup-create backup-verify backup-restore
.PHONY: provision-plan provision-verify
provision-plan:
	@$(PYTHON) "$(ROOT)/scripts/provision.py" plan --root "$(ROOT)"
provision-verify:
	@$(PYTHON) "$(ROOT)/scripts/provision.py" verify --root "$(ROOT)"
backup-plan:
	@$(PYTHON) "$(ROOT)/scripts/recovery.py" plan
backup-create:
	@$(PYTHON) "$(ROOT)/scripts/recovery.py" create --backup "$(BACKUP_DIR)"
backup-verify:
	@$(PYTHON) "$(ROOT)/scripts/recovery.py" verify --backup "$(BACKUP_DIR)"
backup-restore:
	@$(PYTHON) "$(ROOT)/scripts/recovery.py" restore --backup "$(BACKUP_DIR)" --target "$(RESTORE_ROOT)"

content-list:
	@$(CONTENT_TOOL) list
content-plan:
	@$(CONTENT_TOOL) plan $(CONTENT_TARGET)
content-install:
	@$(CONTENT_TOOL) install $(CONTENT_TARGET) --max-gb "$(MAX_GB)" $(CONTENT_KIWIX_FLAG)
content-update:
	@$(CONTENT_TOOL) update $(CONTENT_TARGET) --max-gb "$(MAX_GB)" $(CONTENT_KIWIX_FLAG)
content-verify:
	@$(CONTENT_TOOL) verify $(CONTENT_TARGET)
content-status:
	@$(CONTENT_TOOL) status $(CONTENT_TARGET)
content-sync: content-update index

MANIFEST ?= $(ROOT)/config/library-packs.json
OUTPUT ?=
MANIFEST_TARGET_VERSION ?= 2
content-manifest-validate:
	@$(PYTHON) "$(ROOT)/scripts/manifest.py" validate --input "$(MANIFEST)"
content-manifest-migrate:
	@$(PYTHON) "$(ROOT)/scripts/manifest.py" migrate --input "$(MANIFEST)" --target-version "$(MANIFEST_TARGET_VERSION)" $(if $(OUTPUT),--output "$(OUTPUT)",)

.PHONY: eject eject-release-ai-helpers
eject:
	@cd /tmp && bash "$(ROOT)/scripts/eject_offline.sh" --release-ai-helpers
eject-release-ai-helpers: eject

.PHONY: manual
MANUAL_OUTPUT ?= $(ROOT)/docs/manual/html
manual:
	@$(PYTHON) "$(ROOT)/docs/site/build_volume.py" $(call shell_quote,$(MANUAL_OUTPUT))
