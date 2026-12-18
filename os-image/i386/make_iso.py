#!/usr/bin/env python3
"""Minimal ISO9660 + El Torito (no-emulation) writer for the C_A OS i386 edition.
Usage: make_iso.py OUT.iso DIR   (DIR contains ISOLINUX/ + files, 8.3 names)"""
import os, struct, sys

SECT = 2048
def both16(v): return struct.pack('<H', v) + struct.pack('>H', v)
def both32(v): return struct.pack('<I', v) + struct.pack('>I', v)
def pad(s, n): return s.encode()[:n].ljust(n, b' ')
DATE = bytes([126, 12, 18, 0, 0, 0, 0])  # 2026-12-18

def dir_record(name, extent, size, is_dir):
    n = name.encode() if isinstance(name, str) else name
    rec = bytes([0, 0]) + both32(extent) + both32(size) + DATE + bytes([2 if is_dir else 0, 0, 0]) + both16(1) + bytes([len(n)]) + n
    if len(n) % 2 == 0: rec += b'\0'
    return bytes([len(rec)]) + rec[1:]

def main():
    out, root = sys.argv[1], sys.argv[2]
    # collect tree: dirs -> [(name, path, is_dir)]
    tree = {}
    for dirpath, dirnames, filenames in os.walk(root):
        rel = os.path.relpath(dirpath, root)
        entries = [(d.upper(), os.path.join(dirpath, d), True) for d in sorted(dirnames)]
        entries += [(f.upper() + ';1', os.path.join(dirpath, f), False) for f in sorted(filenames)]
        tree[rel] = entries
    dirs = sorted(tree, key=lambda p: (p.count(os.sep), p))
    # layout: 16 PVD,17 boot,18 term,19 L path,20 M path, then dirs, then files, boot catalog before files
    sector = 21
    dir_extent, dir_size = {}, {}
    for d in dirs:
        size = len(dir_record(b'\x00', 0, 0, True)) + len(dir_record(b'\x01', 0, 0, True))
        size += sum(len(dir_record(n, 0, 0, isd)) for n, _, isd in tree[d])
        dir_size[d] = ((size + SECT - 1) // SECT) * SECT
        dir_extent[d] = sector; sector += dir_size[d] // SECT
    catalog_sector = sector; sector += 1
    file_extent, file_size = {}, {}
    for d in dirs:
        for name, path, isd in tree[d]:
            if isd: continue
            file_size[path] = os.path.getsize(path)
            file_extent[path] = sector
            sector += max(1, (file_size[path] + SECT - 1) // SECT)
    total = sector
    img = bytearray(total * SECT)
    def put(sec, data): img[sec*SECT:sec*SECT+len(data)] = data
    # Primary volume descriptor
    pvd = bytearray(SECT)
    pvd[0] = 1; pvd[1:6] = b'CD001'; pvd[6] = 1
    pvd[40:72] = pad('C_A OS I386', 32)
    pvd[80:88] = both32(total); pvd[120:124] = both16(1); pvd[124:128] = both16(1)
    pvd[128:132] = both16(SECT)
    # path table size
    pt = b''
    for d in dirs:
        name = b'\x00' if d == '.' else os.path.basename(d).upper().encode()
        parent = 1 if d == '.' else dirs.index(os.path.dirname(d) or '.') + 1
        rec = bytes([len(name), 0]) + struct.pack('<I', dir_extent[d]) + struct.pack('<H', parent) + name
        if len(name) % 2: rec += b'\0'
        pt += rec
    pvd[132:140] = both32(len(pt))
    pvd[140:144] = struct.pack('<I', 19); pvd[148:152] = struct.pack('>I', 20)
    root_rec = dir_record(b'\x00', dir_extent['.'], dir_size['.'], True)
    pvd[156:156+len(root_rec)] = root_rec
    pvd[813:830] = b'2026121800000000\x00'; pvd[830:847] = b'2026121800000000\x00'
    pvd[881] = 1
    put(16, pvd)
    # Boot record
    br = bytearray(SECT); br[0] = 0; br[1:6] = b'CD001'; br[6] = 1
    br[7:39] = pad('EL TORITO SPECIFICATION', 32)
    br[71:75] = struct.pack('<I', catalog_sector)
    put(17, br)
    term = bytearray(SECT); term[0] = 255; term[1:6] = b'CD001'; term[6] = 1
    put(18, term)
    put(19, pt)
    # M path table (big endian)
    ptm = b''
    for d in dirs:
        name = b'\x00' if d == '.' else os.path.basename(d).upper().encode()
        parent = 1 if d == '.' else dirs.index(os.path.dirname(d) or '.') + 1
        rec = bytes([len(name), 0]) + struct.pack('>I', dir_extent[d]) + struct.pack('>H', parent) + name
        if len(name) % 2: rec += b'\0'
        ptm += rec
    put(20, ptm)
    # directories
    for d in dirs:
        parent = '.' if d == '.' else (os.path.dirname(d) or '.')
        data = dir_record(b'\x00', dir_extent[d], dir_size[d], True)
        data += dir_record(b'\x01', dir_extent[parent], dir_size[parent], True)
        for name, path, isd in tree[d]:
            if isd:
                sub = os.path.normpath(os.path.join(d, name.lower())) if d != '.' else name.lower()
                # find actual dir key case-insensitively
                sub = next(k for k in dirs if k.upper() == sub.upper())
                data += dir_record(name, dir_extent[sub], dir_size[sub], True)
            else:
                data += dir_record(name, file_extent[path], file_size[path], False)
        put(dir_extent[d], data)
    # boot catalog
    boot_img = next(p for d in dirs for n, p, i in tree[d] if n == 'ISOLINUX.BIN;1')
    cat = bytearray(SECT)
    cat[0] = 1; cat[1] = 0; cat[30] = 0x55; cat[31] = 0xAA
    cat[32] = 0x88; cat[33] = 0  # bootable, no emulation
    cat[38:40] = struct.pack('<H', 4)  # load 4 sectors (isolinux)
    cat[40:44] = struct.pack('<I', file_extent[boot_img])
    # validation checksum
    s = sum(struct.unpack('<16H', cat[:32]))
    struct.pack_into('<H', cat, 28, (-s) & 0xFFFF)
    put(catalog_sector, cat)
    for path, ext in file_extent.items():
        with open(path, 'rb') as fh: put(ext, fh.read())
    # isolinux boot info table patch (bytes 8..63 of isolinux.bin)
    off = file_extent[boot_img] * SECT
    struct.pack_into('<IIII', img, off + 8, 16, file_extent[boot_img], file_size[boot_img], 0)
    csum = 0
    for i in range(0, file_size[boot_img], 4):
        csum = (csum + struct.unpack_from('<I', img, off + i)[0]) & 0xFFFFFFFF
    struct.pack_into('<I', img, off + 20, (-csum) & 0xFFFFFFFF)
    with open(out, 'wb') as fh: fh.write(img)
    print(f"{out}: {len(img)} bytes ({len(img)/1048576:.1f} MiB), {total} sectors")

if __name__ == '__main__':
    main()
