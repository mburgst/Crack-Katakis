"""Independent final ZIP extraction and native smoke check in a spaced path."""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import subprocess
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
ZIP = ROOT / 'release/Katakis_Ultimate_v0.3_Krill_Buddy_Test_Pack.zip'
OUT = ROOT / 'release/v0.3'
VICE = Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--extraction', type=Path, default=ROOT / 'handoff/final extracted v03')
    args = parser.parse_args()
    destination = args.extraction.resolve()
    assert not destination.exists(), 'Existing extracted evidence is never replaced'
    before = sha(ZIP)
    with ZipFile(ZIP) as archive:
        assert archive.testzip() is None
        for entry in archive.infolist():
            path = PurePosixPath(entry.filename)
            assert not path.is_absolute() and '..' not in path.parts and ':' not in entry.filename
            assert path.parts[0] == 'Katakis_Buddy_Test_Pack'
            assert path.name.lower() not in ('x64sc.exe', 'x64.exe', 'c1541.exe', 'x128.exe', 'xvic.exe', 'vsid.exe')
            assert 'runtime/vice/' not in entry.filename.lower()
        archive.extractall(destination)
    pack = destination / 'Katakis_Buddy_Test_Pack'
    python = pack / 'runtime/python/python.exe'
    command = [str(python), str(pack / 'tools/verify_bundle.py')]
    verification = subprocess.run(command, capture_output=True, text=True, timeout=300)
    (OUT / 'FINAL-EXTRACTED-VERIFY.log').write_text(verification.stdout + verification.stderr)
    assert verification.returncode == 0
    verified = json.loads(verification.stdout)
    assert verified['status'] == 'PASS' and not verified['failures']
    folder = pack / 'test-results/final quick with spaces'
    command = [str(python), str(pack / 'tools/run_buddy_tests.py'), '--case', 'quick', '--vice', str(VICE),
               '--no-prompt', '--output', str(folder)]
    with (OUT / 'FINAL-EXTRACTED-QUICK.log').open('wb') as log:
        quick = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, timeout=600)
    assert quick.returncode == 0
    result = json.loads((folder / 'SUMMARY.json').read_text())
    assert result['status'] == 'pass' and all(row['status'] == 'pass' for row in result['results'])
    assert sha(ZIP) == before
    report = dict(status='pass', zip_file=str(ZIP), zip_sha256=before, zip_bytes=ZIP.stat().st_size,
                  extraction_path=str(destination), path_contains_spaces=' ' in str(destination),
                  zip_crc_pass=True, extracted_payload_files_verified=verified['files_checked'],
                  supplied_python=result['python'], native_quick_pass=True,
                  quick_summary=str(folder / 'SUMMARY.json'), quick_summary_sha256=sha(folder / 'SUMMARY.json'),
                  archive_unchanged=True, vice_included=False,
                  scope='Extracted artifact integrity and ordinary first-stage boot/loading/sample; full production matrix is separate')
    (OUT / 'FINAL-EXTRACTED-TEST.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
