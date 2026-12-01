"""Download current public source; preserve existing vintage unless --replace is given."""
import argparse,urllib.request,hashlib
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--replace',action='store_true');a=p.parse_args();dest=Path(__file__).parent/'data/french49.zip'
if dest.exists() and not a.replace:print('Using bundled vintage:',hashlib.sha256(dest.read_bytes()).hexdigest())
else:
 b=urllib.request.urlopen('https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/49_Industry_Portfolios_daily_CSV.zip',timeout=60).read();dest.parent.mkdir(exist_ok=True);dest.write_bytes(b);print('Downloaded SHA256',hashlib.sha256(b).hexdigest())
