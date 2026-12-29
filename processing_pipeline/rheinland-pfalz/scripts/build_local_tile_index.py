#!/usr/bin/env python3
"""Build input/laz_tiles.local.csv for Rheinland-Pfalz from the local mirror.

The tiles were pre-downloaded with aria2c from input/laz_tiles_batch_<NN>.meta4 into one folder
per batch (batch1/ .. batch4/) on a local HTTP server. This takes input/laz_tiles.csv, points each
row at its file on the mirror, and checks every file's size there with a HEAD request against the
index. Tiles missing from the mirror, or of a different size, are reported and left out. SHA-256
stays in the samplesheet, so mapant-nf still checks each tile as it lands.

    python3 scripts/build_local_tile_index.py input/laz_tiles.csv input/laz_tiles.local.csv
"""
import csv, re, sys, urllib.request, concurrent.futures

BASE = "http://192.168.193.220:10200/rlp/"
BATCHES = ["batch1/", "batch2/", "batch3/", "batch4/"]
src, out = sys.argv[1], sys.argv[2]

with open(src, newline="") as f:
    rows = list(csv.DictReader(f))
mirrored, dupes = {}, []
for b in BATCHES:
    html = urllib.request.urlopen(BASE + b).read().decode()
    for n in re.findall(r'href="(lpolpg_32_\d+_\d+_1_rp\.laz)"', html):
        if n in mirrored:
            dupes.append(n)
        mirrored[n] = BASE + b + n

def size(url):
    r = urllib.request.urlopen(urllib.request.Request(url, method="HEAD"))
    return int(r.headers["Content-Length"])

present = [r for r in rows if r["tile"] in mirrored]
with concurrent.futures.ThreadPoolExecutor(16) as ex:
    sizes = dict(zip((r["tile"] for r in present), ex.map(size, (mirrored[r["tile"]] for r in present))))

missing = [r["tile"] for r in rows if r["tile"] not in mirrored]
wrong = [r["tile"] for r in present if sizes[r["tile"]] != int(r["size_bytes"])]
extra = sorted(set(mirrored) - {r["tile"] for r in rows})
keep = [dict(r, url=mirrored[r["tile"]]) for r in present if r["tile"] not in wrong]

with open(out, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader(); w.writerows(keep)
print(f"{len(keep)} of {len(rows)} rows; {len(missing)} missing from the mirror, "
      f"{len(wrong)} size mismatches, {len(extra)} on the mirror but not in the index, "
      f"{len(dupes)} in more than one batch")
for label, l in (("missing", missing), ("size mismatch", wrong), ("not in index", extra),
                 ("duplicate", dupes)):
    for n in l[:20]:
        print(f"  {label}: {n}")
