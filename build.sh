#!/usr/bin/env bash
# Build an OpenWrt initramfs image for OPPO CKB01 (SoftBank Air Terminal 5).
#
# Sources:
#   - OpenWrt tree: https://github.com/musashino-build/openwrt (devadd/ckb01)
#   - Wi-Fi BDF:    https://github.com/oldcat618/ckb01 (ckb01-ipq8074.7z)
#   - Wi-Fi enablement / heartbeat: https://dangofactory.net (linux/ckb01.git)
set -euo pipefail
umask 022
export FORCE_UNSAFE_CONFIGURE=1

cd "$(dirname "$0")"
PIN=41de77d1a07edf6e62cec1418aaac201734e07f9
JOBS="${JOBS:-$(nproc)}"

# 1. OpenWrt tree
if [ ! -d openwrt/.git ]; then
  git clone -b devadd/ckb01 https://github.com/musashino-build/openwrt.git openwrt
fi
git -C openwrt fetch origin devadd/ckb01
git -C openwrt checkout -q "$PIN"

# 1b. Feeds (luci / packages / telephony provide luci, libqmi, lpac, ...)
# Without this step, defconfig silently drops every feed package named
# in config.seed and the image loses LuCI and the cellular tools.
( cd openwrt && ./scripts/feeds update -a && ./scripts/feeds install -a )

# 2. board-2.bin from the stock BDF files
mkdir -p work out
if [ ! -f work/board-oppo_ckb01.ipq8074 ]; then
  curl -fsSL -o work/ckb01-ipq8074.7z \
    https://raw.githubusercontent.com/oldcat618/ckb01/main/ckb01-ipq8074.7z
  rm -rf work/bdf
  7z x -owork/bdf work/ckb01-ipq8074.7z >/dev/null
  python3 tools/mkboard.py work/bdf/ckb01-ipq8074/files work/board-oppo_ckb01.ipq8074
fi

# 3. MHI patches, DTS fix, heartbeat package, Wi-Fi enablement
cp patches/0995-mhi.patch openwrt/target/linux/qualcommax/patches-6.18/
cp patches/0996-mhi-pci_generic-ckb01-no-runtime-pm.patch openwrt/target/linux/qualcommax/patches-6.18/
git -C openwrt apply "$PWD/patches/0997-ckb01-dts-msi-gicv2m.patch"
rm -rf openwrt/package/ckb01-heartbeat
cp -r package/ckb01-heartbeat openwrt/package/
# libffi is not in the pinned tree nor in the current packages feed
# (it moved from the feed into upstream base in between), but the
# current feed's glib2 needs it. Vendored from the 24.10 feed (3.4.7).
rm -rf openwrt/package/libs/libffi
cp -r package/libffi openwrt/package/libs/libffi
python3 tools/apply_wifi.py openwrt work/board-oppo_ckb01.ipq8074

# Rootfs overlay (preinit heartbeat launcher, settings restore/save
# via the modem, oatp bundle, inittab) — the release 1.0 file set
rm -rf openwrt/files
cp -r files openwrt/files

# 4. Configure and build
cp config.seed openwrt/.config
make -C openwrt defconfig
# Fail loudly if a key package was silently dropped (e.g. missing feed)
for pkg in luci openvpn-mbedtls kmod-tun kmod-wireguard wireguard-tools kmod-zram zram-swap kmod-usb-serial-cp210x; do
  grep -q "^CONFIG_PACKAGE_${pkg}=y" openwrt/.config || {
    echo "ERROR: CONFIG_PACKAGE_${pkg} is not enabled after defconfig" >&2
    exit 1
  }
done
make -C openwrt download -j"$JOBS"
make -C openwrt -j"$JOBS"

cp openwrt/bin/targets/qualcommax/ipq807x/*oppo_ckb01*initramfs*uImage.itb out/uImage-initramfs.itb
cp openwrt/bin/targets/qualcommax/ipq807x/*oppo_ckb01*squashfs-sysupgrade.bin out/sysupgrade.bin || true
ls -la out/
