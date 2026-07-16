"""Ghost-bars purge (operator-ratified 2026-07-16, extends decision D-1).

Deletes every by-ticker year file for the 1,600 names enumerated in
BARS_PROVENANCE_SCAN_2026-07-16.json (never present in the SIP mirror as
ingestible names: pre-D-1 folded marker keys + API-era adjusted-provenance
ghosts). Verified deletes + sha256-manifest line removal + R3' run log.
"""
import io, json, re, sys, datetime
import boto3
B = 'optionsrr-703-research-569016464204'
MK = '_manifests/massive-stocks.sha256'
s3 = boto3.Session(profile_name='optionsrr').client('s3')
scan = json.load(open('optionsr_logs/build_2026_07_10/BARS_PROVENANCE_SCAN_2026-07-16.json'))
ghosts = scan['never_in_tape']
keys = [f'massive-stocks/by-ticker/{t}/{y}.parquet' for t, ys in ghosts.items() for y in ys]
print(f'{len(ghosts)} names, {len(keys)} year files to delete')
deleted = missing = 0
for i in range(0, len(keys), 1000):
    batch = keys[i:i+1000]
    resp = s3.delete_objects(Bucket=B, Delete={'Objects': [{'Key': k} for k in batch], 'Quiet': True})
    errs = resp.get('Errors', [])
    if errs:
        print('DELETE ERRORS:', errs[:5]); sys.exit(1)
    deleted += len(batch)
    print(f'deleted {deleted}/{len(keys)}', flush=True)
# verify a sample of 20 are gone
import random; random.seed(703)
for k in random.sample(keys, 20):
    try:
        s3.head_object(Bucket=B, Key=k); print('STILL PRESENT:', k); sys.exit(1)
    except Exception:
        pass
print('verify sample: 20/20 absent')
# manifest splice
mf = s3.get_object(Bucket=B, Key=MK)['Body'].read().decode()
key_set = set(keys)
kept, removed = [], 0
for ln in mf.splitlines():
    parts = ln.split('  ', 1)
    if len(parts) == 2 and parts[1].strip() in key_set:
        removed += 1
        continue
    kept.append(ln)
s3.put_object(Bucket=B, Key=MK, Body=('\n'.join(kept) + '\n').encode())
print(f'manifest: removed {removed} lines, kept {len(kept)}')
# local mirror cleanup
import pathlib, shutil
local = pathlib.Path('data/cache/massive_bars/massive-stocks/by-ticker')
n_local = 0
for t in ghosts:
    p = local / t
    if p.exists():
        shutil.rmtree(p); n_local += 1
print(f'local mirror: removed {n_local} ghost dirs')
log = {'ts': datetime.datetime.now().isoformat(), 'event': 'GHOST_BARS_PURGE (R3-prime versioned event; operator-ratified, extends D-1)',
       'names': len(ghosts), 'year_files_deleted': deleted, 'manifest_lines_removed': removed,
       'local_dirs_removed': n_local, 'source_enumeration': 'BARS_PROVENANCE_SCAN_2026-07-16.json'}
json.dump(log, open('optionsr_logs/build_2026_07_10/GHOST_PURGE_RUNLOG_2026-07-16.json', 'w'), indent=1)
print('done:', log)
