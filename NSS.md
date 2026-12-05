# nss branch — dangofactory recipe (NSS build)

Builds the NSS variant of OpenWrt for the OPPO CKB01, replicating
dangofactory's published recipe (his NSS_BUILD.md / X55_HEARTBEAT.md).
The `main` branch holds the mainline (musashino) build instead.

- Base tree: qosmio/openwrt-ipq @ 50e0bdcde255384069f076cac7de20aae6c4a83e
  (qualcommax-6.x-nss-wifi, kernel 6.6)
- CKB01 port files: dangofactory
  (https://www.dangofactory.net/cgit/cgit.cgi/linux/ckb01.git),
  vendored under `his/` — fetched 2026-12-04 and SHA256-verified
  against his docs/MANIFEST.txt (57 files byte-exact; the few later
  upstream changes are noted in the local build log).
- Build: `./build.sh` (same entry point as main; the GitHub Actions
  workflow builds whichever branch is dispatched).

Deviations from his recipe:

- D1: ckb01-vendord is dropped from DEVICE_PACKAGES. His repo ships
  only its Makefile; the stock binaries it would install are not
  published, so it cannot be built from public materials.
- D2: ckb01-wifi uses apply_nss.py's rel-1 Makefile with the current
  master board file (sha256 1f11e7ca…, identical to the known-good
  board-2.bin from the main line's forensics).
- D3: tools/askpass-deb12.sh is gone upstream (404); unused here.
- D4: his rel-13 heartbeat package is used as-is, including his SSH
  authorized_keys and helper scripts (package fidelity; they do not
  affect the modem/heartbeat path).
- D5: host tools/cmake is bumped 3.29.5 -> 3.31.6
  (host-patches/0001-tools-cmake-bump-3.31.6.patch). The current LuCI
  feed's rpcd-mod-luci requires CMake >= 3.31; without this the build
  dies at configure time. Same fix as the local replication tree.
  (Kept after D6; the era-pinned LuCI no longer needs it, but the
  bump is harmless against the 2024 base.)
- D6: the `packages` and `luci` feeds are pinned in feeds.conf
  (written by build.sh) to the last master commits on or before the
  base pin's commit date (50e0bdc, 2024-07-13):
  packages 73a8f7298799c7752a09ec01fa35ea31f004d675 (2024-07-13),
  luci 6ca4cc328bb689eed37dae8f6eeed40868192538 (2024-07-10).
  Tracking feed HEAD against the 2024 base is a generation skew:
  Actions run 47508091251 died at package/feeds/luci/luci-base —
  reproduced locally with -j1 V=s as the host `ucode` failing to
  load libucode.so.20230711 while luci-base compiles its .ut
  templates, and current LuCI additionally requires ucode
  >= 2026.02.27 where the base ships 2024.07.11. routing,
  telephony, nss_packages and sqm_scripts_nss remain unpinned,
  as in the tree's feeds.conf.default.
