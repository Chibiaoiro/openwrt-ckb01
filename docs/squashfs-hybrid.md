# Hybrid OS: squashfs rootfs + tmpfs overlay (test3)

[日本語版](squashfs-hybrid.ja.md)

Status: experiment branch `test3`, not released. Design follows
案A of the 2026-12-11 hybrid research: squashfs bundled in the
itb, preinit pivot, no new boot-time dependency on the modem.

## Why

The current image embeds the full rootfs as kernel initramfs.
The generic OpenWrt `/init` copies it to a tmpfs and
switch_roots there, so ~40MB of OS files live as non-evictable
tmpfs shmem for the whole uptime (root tmpfs ~56MB used
including /opt/apps; Shmem ~82MB measured 2026-12-11).

With the rootfs as a squashfs lower layer instead, steady-state
OS cost is the compressed image (~10MB estimated from the
existing 8.1MB/32MB artifact ratio) plus upper-layer writes
plus evictable page cache. Expected saving: ~20-30MB
(estimate, to be measured on device).

## Boot flow

1. Modem/U-Boot loads the FIT itb exactly as today. The kernel
   initramfs is now minimal: pivot `/init`, busybox+musl, and
   `/rootfs.squashfs` (built by build.sh pass 2 via
   `CONFIG_EXTERNAL_CPIO`).
2. `tools/initramfs-init` mounts tmpfs at `/overlay`, copies
   the squashfs image there (so switch_root cleanup cannot
   unlink the loop backing file), loop-mounts it ro at `/rom`,
   mounts overlay (lower=/rom, upper=/overlay/upper,
   work=/overlay/work) at `/newroot`, moves /rom and /overlay
   into the new root, and switch_roots to `/sbin/init`.
3. `INITRAMFS=1` stays exported, so fstools `mount_root` is
   skipped exactly as in the current image; procd preinit,
   heartbeat launch, settings restore and app startup run
   unchanged in the merged root.

Kernel prerequisites are already built in: `CONFIG_SQUASHFS=y`
(+XZ), `CONFIG_OVERLAY_FS=y`, `CONFIG_BLK_DEV_LOOP=y`,
`CONFIG_TMPFS=y`. `CONFIG_DEVTMPFS` is **not** set, so the
minimal initramfs carries static `/dev/loop-control` +
`/dev/loop0-7` nodes and the pivot init mknods any that are
missing (the first test3 deploy reboot-looped without them).
Busybox also needs `libgcc_s.so.1` besides musl libc;
`tools/mk_initramfs_list.py` therefore bundles busybox's full
ELF `DT_NEEDED` closure and fails the build on any unresolved
library (the second test3 deploy reboot-looped on exactly
that omission, before the pivot could even start).
Reserved-memory layout is untouched
(NSS 16MB, wcnss 55MB from the 1.0.7 512MB configuration).

## Persistence model (unchanged)

The overlay upper is a fresh tmpfs every boot, same lifetime
as today's tmpfs root. Everything that persists still goes
through the generation-safe settings archive:

- Restore extracts the archive into `/`, which now writes
  into the upper layer. Paths, required-entry checks and
  generation fallback are unchanged.
- `ckb01-save` tars `etc/config`, credentials, dropbear keys
  and `opt/apps` from the merged view with the same excludes
  (payload/cache/tmp). `/rom` and `/overlay` are not in the
  file list, so lower/upper raw views cannot leak in.
- Deleting a lower-layer file under a saved path creates a
  whiteout in the upper; tar archives it as `.wh.<name>` and
  restore recreates it in the upper, where overlay interprets
  it as a whiteout again. Acceptable; verified in simulation.
- `/opt/apps` lives in the upper, restored from the archive
  each boot, as today. Heavy payloads stay on modem /data.

## Failure modes and rollback

- Pivot failure (mount error) leaves no root and no heartbeat;
  the modem cuts power after ~35s and the box reboot-loops on
  this image. Recovery is the existing path (oatp/UART/
  USB-stick reflash of the previous good image, docs/recovery.md).
  Deploy only with that path ready and the user at home.
- Rollback target: the running 1.0.7 itb (modem-side copies
  `uImage-test2.itb` / `uImage-good-106.itb` also exist).
- Settings archive compatibility is bidirectional by design:
  an archive saved on the hybrid image restores on 1.0.7 and
  vice versa (same paths/layout). Verify in the deploy gates.

## Deploy gates (stage 2)

1. Boot reaches SSH; no reboot loop (uptime advancing).
2. `mhi_swip0` up, heartbeat normal, Wi-Fi both bands.
3. MemTotal ~413MB unchanged; MemAvailable gain vs 1.0.7
   baseline measured with all apps up (target +20MB or more).
4. `/` is overlay, `/rom` squashfs ro, `/overlay` tmpfs;
   Shmem drops by roughly the OS file size.
5. Settings round-trip: change a UCI value, ckb01-save,
   reboot, value restored; archive generations+MD5 valid.
6. All apps auto-start (AirPlay/Soloist/relay/watchdog),
   audio chain works, OpenVPN/WireGuard up.
7. Rollback drill or at least rollback image presence verified
   on modem before deploy.
