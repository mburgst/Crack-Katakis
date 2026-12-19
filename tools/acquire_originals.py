"""Acquire explicitly identified preservation captures; never modify inputs."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import urllib.parse
import urllib.request
import zlib

ROOT = Path(__file__).resolve().parents[1]
BASE = ('https://archive.org/download/C64_Preservation_Project_10th_Anniversary_Collection/'
        'C64_Preservation_Project_10th_Anniversary_Collection.zip/')
NAMES = ['katakis_s1[rainbow_arts_1988](r1)(!).nbz',
         'katakis_s1[rainbow_arts_1988](r1)(alt).nbz',
         'katakis_s2[rainbow_arts_1988](r1)(!).nbz',
         'katakis_s2[rainbow_arts_1988](r1)(alt).nbz']


def fetch(name):
    url = BASE + urllib.parse.quote('c64pp/rainbow_arts_early/' + name, safe='')
    path = ROOT / 'original' / 'c64pp' / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        data = path.read_bytes()
    else:
        request = urllib.request.Request(url, headers={'User-Agent': 'Katakis-preservation-audit/1.0'})
        with urllib.request.urlopen(request, timeout=60) as response:
            data = response.read()
        if len(data) < 100000 or data[:20].lower().startswith((b'<html', b'<!doctype')):
            raise ValueError('Unexpected download: ' + name)
        path.write_bytes(data)
    return {'path': str(path.relative_to(ROOT)), 'url': url, 'bytes': len(data),
            'sha256': hashlib.sha256(data).hexdigest(),
            'sha1': hashlib.sha1(data).hexdigest(), 'crc32': f'{zlib.crc32(data):08x}'}


if __name__ == '__main__':
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(fetch, NAMES))
    receipt = {'retrieved_date': '2026-10-26',
               'collection': 'https://archive.org/details/C64_Preservation_Project_10th_Anniversary_Collection',
               'source_claim': 'Original C64 Preservation Project raw captures, 2015 anniversary collection',
               'qualification': 'acquired; NBZ expansion, sector audit and native boot still required',
               'files': records}
    (ROOT / 'original' / 'c64pp-provenance.json').write_text(json.dumps(receipt, indent=2)+'\n')
    print(json.dumps(receipt, indent=2))
