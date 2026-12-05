# Run from your home directory so the shell does not hold the SSD open.
FILE ?= /Volumes/OFFLINE-KIT/offline-kit/Makefile

.PHONY: help eject eject-release-ai-helpers
help:
	@printf '%s\n' 'make eject — stop OFFLINE-KIT services, release verified AI helpers, and safely eject' 'An unmounted OFFLINE-KIT needs no action; repeating make eject succeeds.' 'Override the toolkit Makefile with: make eject FILE=/path/to/Makefile'

eject:
	@if test -f "$(FILE)"; then \
	  $(MAKE) --no-print-directory -f "$(FILE)" eject-release-ai-helpers; \
	elif test "$(FILE)" = /Volumes/OFFLINE-KIT/offline-kit/Makefile && ! test -d /Volumes/OFFLINE-KIT; then \
	  printf '%s\n' 'OFFLINE-KIT is not mounted. Nothing to eject.'; \
	else \
	  printf 'Toolkit Makefile not found: %s\nEjection was not attempted. Check the SSD mount and toolkit path.\n' "$(FILE)" >&2; \
	  exit 1; \
	fi

# Keep the earlier command compatible; helper cleanup is now the default.
eject-release-ai-helpers: eject
