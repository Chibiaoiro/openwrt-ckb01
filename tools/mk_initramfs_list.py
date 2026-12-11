#!/usr/bin/env python3
"""Generate the minimal-initramfs cpio list for the hybrid-OS build.

Usage: mk_initramfs_list.py <rootfs_dir> <rootfs.squashfs> <init_script>

Emits a kernel initramfs source list (gen_init_cpio format) on
stdout: the pivot /init, busybox + musl from the built rootfs,
static console/null/loop nodes, mountpoint dirs, and the squashfs
image as /rootfs.squashfs. Everything else (modules, procd,
apps) lives in the squashfs lower layer.
"""
import os
import sys

APPLETS = ["sh", "mount", "mkdir", "switch_root", "cp", "echo",
           "sleep", "cat", "mknod", "ls"]


def main():
    rootfs, squashfs, init_script = sys.argv[1:4]
    for path in (rootfs, squashfs, init_script):
        if not os.path.exists(path):
            sys.exit(f"mk_initramfs_list: missing {path}")
    busybox = os.path.join(rootfs, "bin/busybox")
    libc = os.path.join(rootfs, "lib/libc.so")
    for path in (busybox, libc):
        if not os.path.exists(path):
            sys.exit(f"mk_initramfs_list: missing {path}")

    lines = [
        "dir /bin 755 0 0",
        "dir /sbin 755 0 0",
        "dir /lib 755 0 0",
        "dir /dev 755 0 0",
        "dir /proc 755 0 0",
        "dir /sys 755 0 0",
        "dir /rom 755 0 0",
        "dir /overlay 755 0 0",
        "dir /newroot 755 0 0",
        "nod /dev/console 600 0 0 c 5 1",
        "nod /dev/null 666 0 0 c 1 3",
        # Loop nodes for the squashfs mount: CONFIG_DEVTMPFS is
        # not set in this kernel, so they must exist statically
        # (init also mknods any that are missing, belt-and-braces).
        "nod /dev/loop-control 600 0 0 c 10 237",
        *[f"nod /dev/loop{i} 600 0 0 b 7 {i}" for i in range(8)],
        f"file /init {os.path.abspath(init_script)} 755 0 0",
        f"file /bin/busybox {os.path.abspath(busybox)} 755 0 0",
        f"file /lib/libc.so {os.path.abspath(libc)} 755 0 0",
        "slink /lib/ld-musl-aarch64.so.1 libc.so 777 0 0",
        f"file /rootfs.squashfs {os.path.abspath(squashfs)} 644 0 0",
    ]
    for applet in APPLETS:
        lines.append(f"slink /bin/{applet} busybox 777 0 0")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
