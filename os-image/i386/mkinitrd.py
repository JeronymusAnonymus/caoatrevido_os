#!/usr/bin/env python3
"""Write a gzip'd newc cpio initramfs from a directory (no cpio binary needed)."""
import gzip, os, stat, sys

def entry(name, mode, data=b'', link=''):
    n = name.encode() + b'\0'
    body = link.encode() if link else data
    hdr = b'070701' + b''.join(b'%08x' % v for v in
        (abs(hash(name)) % 999999, mode, 0, 0, 1, 0, len(body), 0, 0, 0, 0, len(n), 0))
    out = hdr + n
    out += b'\0' * ((4 - len(out) % 4) % 4) + body
    out += b'\0' * ((4 - len(body) % 4) % 4)
    return out

root, out_path = sys.argv[1], sys.argv[2]
chunks = []
for dirpath, dirnames, filenames in os.walk(root):
    for name in sorted(dirnames + filenames):
        path = os.path.join(dirpath, name)
        rel = os.path.relpath(path, root)
        st = os.lstat(path)
        if stat.S_ISLNK(st.st_mode):
            chunks.append(entry(rel, 0o120777, link=os.readlink(path)))
        elif stat.S_ISDIR(st.st_mode):
            chunks.append(entry(rel, 0o040755))
        else:
            chunks.append(entry(rel, 0o100755 if st.st_mode & 0o111 else 0o100644,
                                open(path, 'rb').read()))
chunks.append(entry('TRAILER!!!', 0))
with gzip.open(out_path, 'wb', compresslevel=9) as fh:
    fh.write(b''.join(chunks))
print(out_path, os.path.getsize(out_path), 'bytes')
