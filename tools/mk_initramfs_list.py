#!/usr/bin/env python3
"""Generate the minimal-initramfs cpio list for the hybrid-OS build.

Usage: mk_initramfs_list.py <rootfs_dir> <rootfs.squashfs> <init_script>

Emits a kernel initramfs source list (gen_init_cpio format) on
stdout: the pivot /init, busybox + its full shared-library
closure from the built rootfs, static console/null/loop nodes,
mountpoint dirs, and the squashfs image as /rootfs.squashfs.
Everything else (modules, procd, apps) lives in the squashfs
lower layer.

The library closure is computed from ELF DT_NEEDED entries, not
hardcoded: busybox needs libgcc_s.so.1 in addition to musl libc,
and shipping only libc.so made /init fail to exec at all
("Error loading shared library libgcc_s.so.1", 2026-12-11).
Any unresolved dependency is a hard error here, at build time,
instead of a reboot loop on the device.
"""
import glob
import os
import struct
import sys

APPLETS = ["sh", "mount", "mkdir", "switch_root", "cp", "echo",
           "sleep", "cat", "mknod", "ls"]

# Rootfs dirs searched for DT_NEEDED libraries, in order. The
# destination path in the initramfs mirrors the rootfs path.
LIB_DIRS = ["lib", "usr/lib"]


def elf_needed(path):
    """Return DT_NEEDED sonames of an ELF64-LE file ([] if none)."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
        sys.exit(f"mk_initramfs_list: {path} is not ELF64-LE")
    e_phoff, = struct.unpack_from("<Q", data, 32)
    e_phentsize, e_phnum = struct.unpack_from("<HH", data, 54)
    loads = []          # (vaddr, offset, filesz)
    dynamic = None      # (offset, filesz)
    for i in range(e_phnum):
        p_type, _flags, p_offset, p_vaddr, _paddr, p_filesz = \
            struct.unpack_from("<IIQQQQ", data,
                               e_phoff + i * e_phentsize)
        if p_type == 1:        # PT_LOAD
            loads.append((p_vaddr, p_offset, p_filesz))
        elif p_type == 2:      # PT_DYNAMIC
            dynamic = (p_offset, p_filesz)
    if dynamic is None:
        return []

    def v2o(vaddr):
        for base, off, size in loads:
            if base <= vaddr < base + size:
                return off + (vaddr - base)
        sys.exit(f"mk_initramfs_list: bad vaddr {vaddr:#x} in {path}")

    needed_off = []
    strtab = strsz = None
    off, size = dynamic
    for j in range(size // 16):
        tag, val = struct.unpack_from("<qQ", data, off + j * 16)
        if tag == 0:           # DT_NULL
            break
        if tag == 1:           # DT_NEEDED
            needed_off.append(val)
        elif tag == 5:         # DT_STRTAB
            strtab = v2o(val)
        elif tag == 10:        # DT_STRSZ
            strsz = val
    if not needed_off:
        return []
    if strtab is None:
        sys.exit(f"mk_initramfs_list: no DT_STRTAB in {path}")
    sonames = []
    for noff in needed_off:
        end = data.index(b"\0", strtab + noff)
        sonames.append(data[strtab + noff:end].decode())
    return sonames


def library_closure(rootfs, seed_paths):
    """Resolve DT_NEEDED closure; return {dest_path: host_path}."""
    resolved = {}
    queue = list(seed_paths)
    seen = set()
    while queue:
        path = queue.pop()
        real = os.path.realpath(path)
        if real in seen:
            continue
        seen.add(real)
        for soname in elf_needed(real):
            if any(os.path.basename(d) == soname for d in resolved):
                continue
            for libdir in LIB_DIRS:
                cand = os.path.join(rootfs, libdir, soname)
                if os.path.exists(cand):
                    dest = "/" + os.path.join(libdir, soname)
                    resolved[dest] = os.path.realpath(cand)
                    queue.append(cand)
                    break
            else:
                sys.exit(f"mk_initramfs_list: unresolved library "
                         f"{soname} (needed by {path})")
    return resolved


def main():
    if len(sys.argv) != 4:
        sys.exit("usage: mk_initramfs_list.py "
                 "<rootfs_dir> <rootfs.squashfs> <init_script>")
    rootfs, squashfs, init_script = sys.argv[1:4]
    for path in (rootfs, squashfs, init_script):
        if not os.path.exists(path):
            sys.exit(f"mk_initramfs_list: missing {path}")
    busybox = os.path.join(rootfs, "bin/busybox")
    libc = os.path.join(rootfs, "lib/libc.so")
    for path in (busybox, libc):
        if not os.path.exists(path):
            sys.exit(f"mk_initramfs_list: missing {path}")

    libs = library_closure(rootfs, [busybox])
    # musl loader symlink target must exist even if some future
    # busybox stops listing libc.so in DT_NEEDED.
    libs.setdefault("/lib/libc.so", os.path.realpath(libc))

    # musl loader name is arch-specific (ld-musl-aarch64.so.1 here);
    # derive it from the rootfs instead of hardcoding, and fail at
    # build time if it is absent (a wrong loader name means /init
    # cannot exec at all on the device).
    loaders = sorted(os.path.basename(p) for p in
                     glob.glob(os.path.join(rootfs, "lib", "ld-musl-*.so.1")))
    if not loaders:
        sys.exit("mk_initramfs_list: no /lib/ld-musl-*.so.1 loader "
                 f"in rootfs {rootfs}")
    if len(loaders) > 1:
        print(f"mk_initramfs_list: warning: multiple musl loaders "
              f"{loaders}, using {loaders[0]}", file=sys.stderr)
    loader = loaders[0]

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
    ]
    if any(d.startswith("/usr/") for d in libs):
        lines += ["dir /usr 755 0 0", "dir /usr/lib 755 0 0"]
    for dest in sorted(libs):
        lines.append(f"file {dest} {os.path.abspath(libs[dest])} 755 0 0")
    lines += [
        f"slink /lib/{loader} libc.so 777 0 0",
        f"file /rootfs.squashfs {os.path.abspath(squashfs)} 644 0 0",
    ]
    for applet in APPLETS:
        lines.append(f"slink /bin/{applet} busybox 777 0 0")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
