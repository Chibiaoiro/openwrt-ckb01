#!/usr/bin/env bash
# Build the NSS variant of OpenWrt for OPPO CKB01 (dangofactory recipe).
#
# Base tree : qosmio/openwrt-ipq @ 50e0bdc (qualcommax-6.x-nss-wifi, kernel 6.6)
# CKB01 port: dangofactory (https://www.dangofactory.net/cgit/cgit.cgi/linux/ckb01.git),
#             vendored under his/ (SHA256-verified against his MANIFEST, 2026-12-04).
# Deviations from his recipe: see NSS.md (D1: ckb01-vendord excluded).
set -euo pipefail
umask 022
export FORCE_UNSAFE_CONFIGURE=1

cd "$(dirname "$0")"
PIN=50e0bdcde255384069f076cac7de20aae6c4a83e
JOBS="${JOBS:-$(nproc)}"

# 1. qosmio tree (shallow fetch of the pinned commit)
if [ ! -d openwrt/.git ]; then
  mkdir -p openwrt
  git -C openwrt init -q
  git -C openwrt remote add origin https://github.com/qosmio/openwrt-ipq.git
fi
git -C openwrt fetch -q --depth 1 origin "$PIN"
git -C openwrt checkout -q FETCH_HEAD

# Host cmake 3.29.5 is too old for the current LuCI feed
# (rpcd-mod-luci requires >= 3.31); bump tools/cmake to 3.31.6
git -C openwrt apply "$PWD/host-patches/0001-tools-cmake-bump-3.31.6.patch"

# his tools expect ~/openwrt-nss (the tree) and ~/ckb01 (his files)
ln -sfn "$PWD/openwrt" ~/openwrt-nss
ln -sfn "$PWD/his" ~/ckb01

# 2. feeds
(cd openwrt && ./scripts/feeds update -a && ./scripts/feeds install -a)

# 3. his tree diff (device, config-6.6 pinning, caldata, 02_network, init hook)
git -C openwrt apply "$PWD/his/openwrt/openwrt-tree.diff"
# D1: ckb01-vendord cannot be built from published materials; drop it
sed -i 's/ ckb01-vendord//' openwrt/target/linux/qualcommax/image/ipq807x.mk

# 4. NSS port (DTS, ckb01-wifi package, config pinning)
python3 his/tools/apply_nss.py

# 5. kernel patches (0980/0981/0982 already exist in the qosmio tree)
cp his/patches/0995-mhi-pci_generic-add-IP_SW0-channels.patch \
   his/patches/0996-0-net-disable-fraglist-GRO-by-default.patch \
   his/patches/0996-1-net-gso-fix-tcp-fraglist-segmentation-null-deref.patch \
   his/patches/0997-mhi-pci_generic-ckb01-no-runtime-pm.patch \
   openwrt/target/linux/qualcommax/patches-6.6/

# 6. heartbeat package (his fixed rel-13)
rm -rf openwrt/package/ckb01-heartbeat
cp -r his/openwrt/ckb01-heartbeat openwrt/package/

# 7. configure and build
cat > openwrt/.config <<'EOF'
CONFIG_TARGET_qualcommax=y
CONFIG_TARGET_qualcommax_ipq807x=y
CONFIG_TARGET_qualcommax_ipq807x_DEVICE_oppo_ckb01=y
EOF
make -C openwrt defconfig
make -C openwrt download -j"$JOBS"
make -C openwrt -j"$JOBS"

mkdir -p out
cp openwrt/bin/targets/qualcommax/ipq807x/*oppo_ckb01*initramfs*uImage.itb out/uImage-initramfs.itb
ls -la out/
