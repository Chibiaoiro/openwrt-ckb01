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

# 5. Hybrid-OS pass (test3): rebuild the kernel with a minimal
# initramfs (pivot script + busybox + rootfs.squashfs) instead of
# the full rootfs. At boot, tools/initramfs-init loop-mounts the
# squashfs as overlay lower, tmpfs as upper, and switch_roots
# into it; OS files then cost the compressed image (~10MB)
# instead of ~40MB of non-evictable tmpfs. See
# docs/squashfs-hybrid.md.
cp openwrt/bin/targets/qualcommax/ipq807x/*oppo_ckb01*initramfs*uImage.itb work/pass1-initramfs.itb
ROOTFS_DIR=$(echo openwrt/build_dir/target-*/root-qualcommax)
[ -d "$ROOTFS_DIR" ] || { echo "ERROR: rootfs dir not found" >&2; exit 1; }
SQUASHFS_IMG="$PWD/work/rootfs.squashfs"
# Same options as OpenWrt Image/mkfs/squashfs (xz, 256k block),
# except -nopad must NOT be used here: the image is loop-mounted
# from a regular file, and the loop device capacity is truncated
# to a 512-byte multiple. With -nopad, bytes_used (10,032,016)
# exceeded the loop capacity (10,031,616) and squashfs_fill_super
# rejected the mount with EINVAL (test3 v3 deploy, 2026-12-12).
# Default mksquashfs padding to a 4096-byte multiple avoids this.
openwrt/staging_dir/host/bin/mksquashfs4 "$ROOTFS_DIR" "$SQUASHFS_IMG" \
  -noappend -root-owned -no-xattrs -b 256k \
  -comp xz -Xpreset 9 -Xe -Xlc 0 -Xlp 2 -Xpb 2 \
  -p '/dev d 755 0 0' -p '/dev/console c 600 0 0 5 1'
# Guard: loop-mountable size (see -nopad note above).
sq_size=$(stat -c%s "$SQUASHFS_IMG")
if [ $((sq_size % 4096)) -ne 0 ]; then
  echo "ERROR: squashfs size $sq_size not 4096-aligned; loop mount would fail" >&2
  exit 1
fi
python3 tools/mk_initramfs_list.py "$ROOTFS_DIR" "$SQUASHFS_IMG" \
  tools/initramfs-init > work/initramfs.cpio-list
# Point the kernel at the external cpio list. EXTERNAL_CPIO is
# read by Kernel/SetInitramfs at kernel configure time; append
# after defconfig so the absolute path survives, and drop the
# kernel configure stamp so the change is picked up.
sed -i '/^CONFIG_EXTERNAL_CPIO=/d' openwrt/.config
echo "CONFIG_EXTERNAL_CPIO=\"$PWD/work/initramfs.cpio-list\"" >> openwrt/.config
rm -f openwrt/build_dir/target-*/linux-qualcommax_ipq807x/linux-*/.configured
make -C openwrt -j"$JOBS"

cp openwrt/bin/targets/qualcommax/ipq807x/*oppo_ckb01*initramfs*uImage.itb out/uImage-initramfs.itb
cp openwrt/bin/targets/qualcommax/ipq807x/*oppo_ckb01*squashfs-sysupgrade.bin out/sysupgrade.bin || true
# Fail loudly if pass 2 did not actually rebuild the kernel
# (a missed rebuild would silently ship the pass-1 image). The
# FIT kernel component size must change; total itb size is only
# reported, since squashfs-in-cpio vs full-rootfs-cpio totals
# are close.
pass1_size=$(stat -c%s work/pass1-initramfs.itb)
pass2_size=$(stat -c%s out/uImage-initramfs.itb)
echo "hybrid pass: itb $pass1_size -> $pass2_size bytes"
MKIMAGE=openwrt/staging_dir/host/bin/mkimage
k1=$("$MKIMAGE" -l work/pass1-initramfs.itb | grep -A8 'kernel-1' | grep 'Data Size' | head -1)
k2=$("$MKIMAGE" -l out/uImage-initramfs.itb | grep -A8 'kernel-1' | grep 'Data Size' | head -1)
echo "hybrid pass: kernel component pass1: $k1"
echo "hybrid pass: kernel component pass2: $k2"
[ -n "$k2" ] && [ "$k1" != "$k2" ] || {
  echo "ERROR: kernel component unchanged; pass-2 rebuild missed" >&2
  exit 1
}
ls -la out/
