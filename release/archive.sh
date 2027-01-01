#!/bin/sh
# Run as the cluster owner. No eval or command parameters from the database.
set -eu
umask 077
: "${PGDATA:?PGDATA required}" "${PGBACKREST_CONFIG:?external protected config required}"
test "$(id -u)" != 0
test "$(pgbackrest version)" = "pgBackRest 2.60.2"
test -r "$PGBACKREST_CONFIG"
# The empty-target check must describe the same cluster pgBackRest will use.
test "$PGDATA" = /lab/data
test "$(readlink -f "$PGDATA")" = "$PGDATA"
export PGBACKREST_PG1_PATH="$PGDATA"
export PGBACKREST_DELTA=n
br() { pgbackrest --stanza=fv --log-level-console=error "$@"; }
case "$1" in
  create) br stanza-create && br check ;;
  backup) br check && br --type=full backup && br check ;;
  info) br --output=json info ;;
  restore)
    test "$#" = 4
    label=$2 point=$3 wal=$4
    case "$label$point$wal" in *[!0-9A-Za-z_-]*) exit 2 ;; esac
    printf '%s\n' "$label" | grep -Eq '^[0-9]{8}-[0-9]{6}F$'
    printf '%s\n' "$point" | grep -Eq '^fv_[0-9a-f]{32}$'
    printf '%s\n' "$wal" | grep -Eq '^[0-9A-F]{24}$'
    test -d "$PGDATA" && test ! -L "$PGDATA" && test -z "$(ls -A "$PGDATA")" || exit 1
    test "$(br --output=json info | wc -c)" -gt 10
    br --set="$label" verify
    timeline=$(printf '%d' "0x$(printf '%.8s' "$wal")")
    br --set="$label" --type=name --target="$point" --target-timeline="$timeline" --target-action=pause --archive-mode=off restore
    test -f "$PGDATA/recovery.signal"
    scratch=$(mktemp -d)
    trap 'rm -f "$scratch/wal"; rmdir "$scratch"' EXIT
    br --no-archive-async archive-get "$wal" "$scratch/wal"
    test -s "$scratch/wal"
    ;;
  *) exit 2 ;;
esac
