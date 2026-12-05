#!/bin/sh
# Watch an OpenWrt build inside the bhyve guest (ckb01 / deb@10.1.0.4).
# Usage: watch_build2.sh [logfile-in-guest] [progress-file]
set -u
KEY=$HOME/.ssh/id_ckb01
SSH="ssh -i $KEY -o IdentitiesOnly=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o BatchMode=yes -o LogLevel=ERROR -o ConnectTimeout=20 deb@10.1.0.4"
GLOG=${1:-/home/deb/build-nss.log}
LOG=${2:-$HOME/ckb01/build-progress-nss.log}
miss=0

say() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*" | tee -a "$LOG"; }

say "watcher start ($GLOG)"
while :; do
    out=$($SSH "if [ -f $GLOG ]; then tail -1 $GLOG | sed 's/^/LAST: /'; grep -E '^(RC|BUILD_RC|DL_RC)=' $GLOG 2>/dev/null | sed 's/^/DONE: /'; else echo 'LAST: (no log yet)'; fi; pgrep -c -f 'make -j6' 2>/dev/null | sed 's/^/MAKE: /'; df -h / | tail -1 | sed 's/^/DISK: /'" 2>/dev/null) || {
        say "ssh failed (guest down?)"; sleep 120; continue
    }
    last=$(printf '%s\n' "$out" | grep '^LAST: ' | sed 's/^LAST: //')
    done_line=$(printf '%s\n' "$out" | grep '^DONE: ' | sed 's/^DONE: //')
    nmake=$(printf '%s\n' "$out" | grep '^MAKE: ' | sed 's/^MAKE: //')
    df=$(printf '%s\n' "$out" | grep '^DISK: ' | sed 's/^DISK: //')

    if [ -n "${done_line:-}" ]; then
        say "build finished: $done_line"
        say "last: $last"
        say "disk: $df"
        $SSH "grep -E '^(RC|BUILD_RC|DL_RC)=' $GLOG; echo '--- tail 40 ---'; tail -40 $GLOG; echo '--- images ---'; ls -l /home/deb/openwrt-nss/bin/targets/qualcommax/ipq807x/ 2>/dev/null | head -20" >> "$LOG" 2>&1
        exit 0
    fi

    if [ "${nmake:-0}" = "0" ]; then
        miss=$((miss + 1))
        say "make not running (miss $miss): $last"
        if [ "$miss" -ge 3 ]; then
            say "make vanished without RC -- build died"
            $SSH "tail -60 $GLOG" >> "$LOG" 2>&1
            exit 2
        fi
    else
        miss=0
        say "running: $last"
    fi
    sleep 180
done
