#!/usr/bin/env python3
"""Dutch-map-style encoded transfer for canonical Nile render derivatives."""
from pathlib import Path
import io, base64, hashlib, json, zipfile
ROOT=Path(__file__).resolve().parents[1]
PACK=ROOT/'data/sprites/nile-canonical-2026-12-31'
enc=PACK/'encoded'; m=json.loads((enc/'transfer.json').read_text())
parts=sorted(enc.glob('part-*.b64'));assert len(parts)==m['parts']
raw=base64.b64decode(''.join(p.read_text() for p in parts),validate=True)
assert len(raw)==m['size_bytes'];assert hashlib.sha256(raw).hexdigest()==m['zip_sha256']
with zipfile.ZipFile(io.BytesIO(raw)) as z:
    assert z.testzip() is None
    for n in z.namelist():
        path=Path(n); assert not path.is_absolute() and '..' not in path.parts
        dest=PACK/path;dest.parent.mkdir(exist_ok=True,parents=True);dest.write_bytes(z.read(n))
manifest=json.loads((PACK/'manifest.json').read_text())
assert len(manifest['entries'])==31
for e in manifest['entries']:
    for file,sha in [('art','sha256'),('water_mask','water_mask_sha256')]:
        assert hashlib.sha256((PACK/e['derived'][file]).read_bytes()).hexdigest()==e['derived'][sha]
print('Verified 31 canonical sprite derivatives and water masks.')
