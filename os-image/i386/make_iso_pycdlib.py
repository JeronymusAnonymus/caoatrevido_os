#!/usr/bin/env python3
"""ISO El Torito via pycdlib (fallback quando nao ha xorriso)."""
import os, sys
import pycdlib
out, root = sys.argv[1], sys.argv[2]
iso = pycdlib.PyCdlib()
iso.new(interchange_level=3, vol_ident='C_A OS I386', joliet=3, rock_ridge='1.09')
for dirpath, dirnames, filenames in os.walk(root):
    for d in dirnames:
        rel = '/' + os.path.relpath(os.path.join(dirpath, d), root)
        iso.add_directory(iso_path=rel.upper(), joliet_path=rel, rr_name=d)
    for f in filenames:
        p = os.path.join(dirpath, f)
        rel = '/' + os.path.relpath(p, root)
        iso.add_file(p, iso_path=rel.upper() + ';1', joliet_path=rel, rr_name=f)
iso.add_eltorito('/ISOLINUX/ISOLINUX.BIN;1', boot_info_table=True,
                 media_name='noemul', boot_load_size=4)
iso.write(out); iso.close()
print(f"{out}: {os.path.getsize(out)} bytes")
