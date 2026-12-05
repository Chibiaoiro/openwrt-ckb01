#!/bin/sh
# Consolidate the CKB01 project into /ROM/Projects/ckb01.
#
# Run as beatrice AFTER root has created the target:
#   mkdir -p /ROM/Projects/ckb01 && chown beatrice:wheel /ROM/Projects/ckb01
#
# Idempotent.  Stops the build VM, moves its disk (same filesystem: rename),
# updates the bhyve config, restarts it, then copies docs/artifacts/sources.
set -u

DEST=/ROM/Projects/ckb01
SRC_HOME=$HOME/ckb01
VM_DISK_OLD=/ROM/ckb01vm/ckb01.raw
VM_DISK_NEW=$DEST/vm/ckb01.raw
VM_CONF=/ROM/bhyve/bhyvemgr/ckb01/bhyve_config.conf

die() { echo "ERROR: $*" >&2; exit 1; }

[ -d "$DEST" ] || die "$DEST does not exist (root must create it)"
[ -w "$DEST" ] || die "$DEST is not writable by $(id -un)"
[ -d "$SRC_HOME" ] || die "$SRC_HOME missing"

echo "== layout =="
mkdir -p "$DEST"/docs "$DEST"/out "$DEST"/tools "$DEST"/patches "$DEST"/dts \
         "$DEST"/wifi "$DEST"/analysis "$DEST"/evidence "$DEST"/firmware \
         "$DEST"/sources "$DEST"/vm "$DEST"/logs || die "mkdir failed"

echo "== docs / artifacts from $SRC_HOME =="
for f in README.md PLAN.md NSS_BUILD.md BUILD_VM.md NSS_DECOMPILE_PLAN.md MANIFEST.txt; do
    [ -f "$SRC_HOME/$f" ] && cp -p "$SRC_HOME/$f" "$DEST/docs/" && echo "  docs/$f"
done
for d in analysis evidence firmware patches tools dts wifi; do
    [ -d "$SRC_HOME/$d" ] && cp -Rp "$SRC_HOME/$d/." "$DEST/$d/" && echo "  $d/"
done
[ -d "$SRC_HOME/out" ] && cp -Rp "$SRC_HOME/out/." "$DEST/out/" && echo "  out/"
for l in "$SRC_HOME"/build-progress*.log; do
    [ -f "$l" ] && cp -p "$l" "$DEST/logs/"
done

echo "== stock sources (read-only originals) =="
[ -d /ROM/ckb01/ckb01-main ] && cp -Rp /ROM/ckb01/ckb01-main "$DEST/sources/" 2>/dev/null && echo "  sources/ckb01-main"
[ -d /ROM/ckb01/src ] && cp -Rp /ROM/ckb01/src "$DEST/sources/" 2>/dev/null && echo "  sources/src"
[ -f /ROM/ckb01/ckb01-repo.tar.gz ] && cp -p /ROM/ckb01/ckb01-repo.tar.gz "$DEST/sources/" && echo "  sources/ckb01-repo.tar.gz"
for f in /ROM/ckb01/*.md; do [ -f "$f" ] && cp -p "$f" "$DEST/docs/"; done
if [ -d /ROM/ckb01/work/vroot ] && [ ! -d "$DEST/sources/stock-rootfs" ]; then
    echo "  copying stock rootfs (1.2G, unreadable files skipped)..."
    cp -Rp /ROM/ckb01/work/vroot "$DEST/sources/stock-rootfs" 2>/dev/null || true
fi

echo "== VM disk =="
if [ -f "$VM_DISK_OLD" ]; then
    if pgrep -f "bhyve.*ckb01" >/dev/null 2>&1; then
        echo "  stopping VM..."
        python3 "$SRC_HOME/tools/bhvm.py" destroy ckb01 >/dev/null 2>&1 || true
        i=0
        while pgrep -f "bhyve.*ckb01" >/dev/null 2>&1; do
            i=$((i+1)); [ "$i" -gt 60 ] && die "VM did not stop"
            sleep 2
        done
    fi
    if [ -e "$VM_DISK_NEW" ]; then
        echo "  $VM_DISK_NEW already exists (skipping move)"
    else
        echo "  moving disk (rename on same fs)..."
        mv "$VM_DISK_OLD" "$VM_DISK_NEW" || die "move failed"
    fi
    if [ -f "$VM_CONF" ] && grep -q "$VM_DISK_OLD" "$VM_CONF"; then
        sed -i '' "s|$VM_DISK_OLD|$VM_DISK_NEW|" "$VM_CONF"
        echo "  updated $VM_CONF"
    fi
    grep -n "pci.0.3.0.path" "$VM_CONF" 2>/dev/null
    echo "  starting VM..."
    python3 "$SRC_HOME/tools/bhvm.py" start ckb01 >/dev/null 2>&1 || true
else
    echo "  $VM_DISK_OLD not present (already moved?)"
    grep -n "pci.0.3.0.path" "$VM_CONF" 2>/dev/null
fi

echo "== sizes =="
du -sh "$DEST" 2>/dev/null
du -sh "$DEST"/* 2>/dev/null
echo "done"
