#!/bin/bash
# Shared macOS SSD identity guard. Sourced by trusted toolkit launchers.
VOLUMES_DIR=/Volumes
resolve_volume() {
  [[ "$ROOT" == "$VOLUMES_DIR/"* ]] || return 1
  local relative="${ROOT#"$VOLUMES_DIR/"}"
  [[ "$relative" == */* ]] || return 1
  VOLUME="$VOLUMES_DIR/${relative%%/*}"
}
# No developer tools or Python: these are stock macOS disk/plist/stat utilities.
mount_identity() {
  local details mount device uuid volume_stat root_stat parent_stat
  details="$(diskutil info -plist "$VOLUME")" || return 1
  mount="$(printf '%s' "$details" | plutil -extract MountPoint raw -o - -)" || return 1
  device="$(printf '%s' "$details" | plutil -extract DeviceIdentifier raw -o - -)" || return 1
  uuid="$(printf '%s' "$details" | plutil -extract VolumeUUID raw -o - -)" || return 1
  [[ "$mount" == "$VOLUME" && "$device" =~ ^disk[0-9]+s[0-9]+$ && "$uuid" =~ ^[A-Fa-f0-9-]+$ ]] || return 1
  [[ ! -L "$VOLUME" && ! -L "$ROOT" && -f "$ROOT/bootstrap.sh" ]] || return 1
  [[ "$(cd "$ROOT" && pwd -P)" == "$ROOT" ]] || return 1
  volume_stat="$(stat -f '%d:%i' "$VOLUME")" || return 1
  root_stat="$(stat -f '%d:%i' "$ROOT")" || return 1
  parent_stat="$(stat -f '%d:%i' "$VOLUMES_DIR")" || return 1
  [[ "${root_stat%%:*}" == "${volume_stat%%:*}" && "${volume_stat%%:*}" != "${parent_stat%%:*}" ]] || return 1
  printf '%s:%s:%s:%s' "$device" "$uuid" "$volume_stat" "$root_stat"
}
check_mount() {
  local current
  current="$(mount_identity)" && [[ "$current" == "$EXPECTED_MOUNT" ]] && return 0
  echo 'SSD mount or workspace changed. Operation cancelled; reconnect and retry.' >&2
  exit 1
}
