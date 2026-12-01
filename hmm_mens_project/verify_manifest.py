from pathlib import Path
import json,hashlib
P=Path(__file__).parent
manifest=json.loads((P/'SHA256SUMS.json').read_text());bad=[]
for name,expected in manifest.items():
 path=P/name
 if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=expected:bad.append(name)
if bad:raise SystemExit('Changed or missing files: '+repr(bad))
print('Verified',len(manifest),'files against delivered SHA256 manifest.')
