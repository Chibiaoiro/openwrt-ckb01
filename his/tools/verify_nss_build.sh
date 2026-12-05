#!/bin/sh
# Verify the NSS + Wi-Fi build inside the bhyve guest (ckb01 / deb@10.1.0.4).
# Run: sh ~/ckb01/tools/verify_nss_build.sh
set -u
cd "$HOME/openwrt-nss" || exit 1

echo "=== 1. images ==="
ls -l bin/targets/qualcommax/ipq807x/*oppo_ckb01* 2>/dev/null

echo
echo "=== 2. ITB size / sha256 ==="
ITB=$(ls bin/targets/qualcommax/ipq807x/*initramfs-uImage.itb 2>/dev/null | head -1)
if [ -n "$ITB" ]; then
    SZ=$(stat -c%s "$ITB")
    echo "$ITB  $SZ bytes ($((SZ / 1024 / 1024)) MiB)"
    sha256sum "$ITB"
fi

echo
echo "=== 3. manifest: NSS + Wi-Fi ==="
grep -E "qca-nss|qca-ssdk|nss-firmware|ath11k|ckb01-wifi|wpad" bin/targets/qualcommax/ipq807x/*.manifest | head -30

echo
echo "=== 4. kernel config: NSS / ath11k offload ==="
KC=$(ls build_dir/target-*/linux-qualcommax_ipq807x/linux-6.6*/.config 2>/dev/null | head -1)
if [ -n "$KC" ]; then
    grep -E "CONFIG_ATH11K_NSS|CONFIG_QCA_NSS|CONFIG_NSS" "$KC" | head -20
fi

echo
echo "=== 5. rootfs: NSS firmware ==="
R=build_dir/target-*/root-qualcommax
ls -l $R/lib/firmware/qca-nss* 2>/dev/null | head -10
ls -l $R/lib/firmware/ | head -10

echo
echo "=== 6. rootfs: NSS modules + autoload ==="
ls -l $R/lib/modules/*/qca-nss*.ko $R/lib/modules/*/qca_ssdk.ko 2>/dev/null | head -10
grep -l "qca-nss\|qca_nss" $R/etc/modules.d/* 2>/dev/null | head -10
cat $R/etc/modules.d/*nss* 2>/dev/null | head -20

echo
echo "=== 7. rootfs: board-2.bin ==="
ls -l $R/lib/firmware/ath11k/IPQ8074/hw2.0/ 2>/dev/null

echo
echo "=== 8. DTB: nss nodes / nss-dp / 0:ART ==="
D=$(ls build_dir/target-*/linux-qualcommax_ipq807x/image-ipq8072-ckb01.dtb 2>/dev/null | head -1)
if [ -n "$D" ]; then
    dtc -I dtb -O dts "$D" 2>/dev/null | grep -E "nss@40|qcom,nss-dp|nss-common|0:ART|fixed-partitions|ipq8074-wifi" | head -20
else
    echo "dtb not found"
fi
