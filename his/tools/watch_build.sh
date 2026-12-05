#!/bin/sh
# Wait for the OpenWrt build inside the bhyve guest (ckb01 / deb@10.1.0.4).
# Exits when the build finishes (RC= line) or when make disappears without one.
# Progress samples go to ~/ckb01/build-progress.log so a long build leaves a trail.
set -u
KEY=$HOME/.ssh/id_ckb01
SSH="ssh -i $KEY -o IdentitiesOnly=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o BatchMode=yes -o LogLevel=ERROR -o ConnectTimeout=20 deb@10.1.0.4"
LOG=$HOME/ckb01/build-progress.log
miss=0

say() { echo "$(date '+%Y-%m-%d %H:%M:%S') $*" | tee -a "$LOG"; }

say "watcher start"
while :; do
    out=$($SSH 'tail -1 ~/build.log 2>/dev/null; echo "@@"; grep -c "^RC=" ~/build.log 2>/dev/null; echo "@@"; pgrep -c -f "make -j6" 2>/dev/null || echo 0; echo "@@"; df -h / | tail -1' 2>/dev/null) || {
        say "ssh failed (guest down?)"; sleep 120; continue
    }
    last=$(printf '%s\n' "$out" | sed -n '1p')
    rc=$(printf '%s\n' "$out" | sed -n '3p')
    nproc=$(printf '%s\n' "$out" | sed -n '5p')
    df=$(printf '%s\n' "$out" | sed -n '7p')

    if [ "${rc:-0}" != "0" ]; then
        say "build finished"
        say "last: $last"
        say "disk: $df"
        $SSH 'grep "^RC=" ~/build.log; echo "--- tail 40 ---"; tail -40 ~/build.log; echo "--- images ---"; ls -l ~/openwrt/bin/targets/qualcommax/ipq807x/ 2>/dev/null | head -20' >> "$LOG" 2>&1
        exit 0
    fi

    if [ "${nproc:-0}" = "0" ]; then
        miss=$((miss + 1))
        say "make not running (miss $miss): $last"
        if [ "$miss" -ge 3 ]; then
            say "make vanished without RC= -- build died"
            $SSH 'tail -60 ~/build.log' >> "$LOG" 2>&1
            exit 2
        fi
    else
        miss=0
        say "running: $last"
    fi
    sleep 180
done
