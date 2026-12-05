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
