#!/bin/sh
# Collect CKB01 diagnostics on the device (OpenWrt initramfs).
# Run on the CKB01:  sh collect_info.sh
# Result: /tmp/ckb01-info.tgz
set -u

OUT=/tmp/ckb01-info
rm -rf "$OUT"
mkdir -p "$OUT"

save() {
    name=$1
    shift
    { echo "# $*"; "$@"; } > "$OUT/$name.txt" 2>&1 || true
}

save uname uname -a
save cmdline cat /proc/cmdline
save mtd cat /proc/mtd
save partitions cat /proc/partitions
save dmesg dmesg
save iw_phy iw phy
save iw_dev iw dev
save ip_link ip link
save ip_addr ip addr
save lsmod lsmod
save modules_d sh -c 'cat /etc/modules.d/* 2>/dev/null'
save firmware sh -c 'ls -lR /lib/firmware/ath11k /lib/firmware/IPQ8074 /lib/firmware/qca-nss* 2>/dev/null'
save nss_config sh -c 'cat /etc/config/nss /etc/config/ecm 2>/dev/null'
save nss_status sh -c '/etc/init.d/qca-nss-drv status 2>&1; /etc/init.d/qca-nss-ecm status 2>&1'
save nss_debugfs sh -c 'ls -lR /sys/kernel/debug/qca-nss-drv 2>/dev/null'
save nss_proc sh -c 'cat /proc/net/nss* 2>/dev/null'

dmesg 2>/dev/null | grep -i -E 'ath11k|qmi|board_id|caldata|nss|ecm|ssdk|edma' \
    > "$OUT/dmesg_filtered.txt" 2>&1 || true
iw phy > "$OUT/iw_phy_clean.txt" 2>&1 || true

cd /tmp || exit 1
tar -czf /tmp/ckb01-info.tgz ckb01-info
ls -l /tmp/ckb01-info.tgz
echo "done: /tmp/ckb01-info.tgz"
