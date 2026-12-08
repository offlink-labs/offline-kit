#!/bin/bash
# Shared CLI onboarding checks. Source from bootstrap or the browser launcher.
# No Python, network, developer tools, or persistent writes in metadata mode.
storage_error() { printf 'ERROR [%s]: %s\nSee docs/onboarding/TROUBLESHOOTING.md.\n' "$1" "$2" >&2; return 1; }

storage_field() {
  printf '%s' "$1" | /usr/bin/plutil -extract "$2" raw -o - - 2>/dev/null
}

storage_disk_info() { /usr/sbin/diskutil info -plist "$VOLUME"; }

storage_metadata() {
  local details fs internal writable readonly
  details="$(storage_disk_info)" || {
    storage_error SETUP-010 'Cannot inspect the mounted drive. Reconnect and unlock it.'; return 1;
  }
  fs="$(storage_field "$details" FilesystemType)" || fs=unknown
  printf '[OFFLINE-KIT] Filesystem: %s\n' "$fs"
  [[ "$fs" == apfs ]] || {
    storage_error SETUP-002 'APFS is required. Back up the external drive before formatting it as APFS (Encrypted recommended). No formatting was performed.'; return 1;
  }
  internal="$(storage_field "$details" Internal)" || internal=unknown
  writable="$(storage_field "$details" Writable)" || writable=unknown
  readonly="$(storage_field "$details" ReadOnlyVolume)" || readonly=unknown
  [[ "$internal" == false && "$writable" == true && "$readonly" != true ]] || {
    storage_error SETUP-011 'Choose a writable external APFS volume.'; return 1;
  }
}

# Probe only a newly created private directory, never existing user files.
storage_probe() (
  check_mount
  local probe
  umask 077
  probe="$(mktemp -d "$ROOT/.offlink-probe.XXXXXXXX")" || {
    storage_error SETUP-012 'Cannot create files on this drive. Check ownership and write access.'; exit 1;
  }
  trap 'if (check_mount); then rm -f -- "$probe/symbolic" "$probe/hard" "$probe/file"; rmdir -- "$probe"; fi' EXIT
  [[ "$(stat -f '%u:%Lp' "$probe")" == "$(id -u):700" ]] &&
    printf 'probe' > "$probe/file" &&
    chmod 600 "$probe/file" &&
    [[ "$(stat -f '%u:%Lp' "$probe/file")" == "$(id -u):600" ]] &&
    ln "$probe/file" "$probe/hard" &&
    ln -s file "$probe/symbolic" &&
    [[ "$(stat -f '%i' "$probe/file")" == "$(stat -f '%i' "$probe/hard")" && -L "$probe/symbolic" ]] || {
      storage_error SETUP-012 'Private permissions or filesystem links are unavailable. Check APFS ownership settings; do not disable security checks.'; exit 1;
    }
  check_mount
  printf '[OFFLINE-KIT] Storage capability probe: passed\n'
)
