"""Freeze an independently reproduced Krill candidate without changing bytes.

Native qualification is a separate gate enforced by package_v03.py.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--clean', type=Path, required=True)
    parser.add_argument('--source-rebuild', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    candidate, clean, source, frozen = (p.resolve() for p in (args.candidate, args.clean, args.source_rebuild, args.out))
    assert not frozen.exists(), 'An earlier frozen build is never replaced'
    capture_proof = json.loads((source / 'rebuild-proof.json').read_text())
    assert capture_proof['status'] == 'pass' and capture_proof['originals_unchanged']
    assert len(capture_proof['resources']) == 28 and all(row['matches'] for row in capture_proof['resources'])
    a = json.loads((candidate / 'manifest-auto.json').read_text())
    b = json.loads((clean / 'manifest-auto.json').read_text())
    assert a['backend']['kind'] == b['backend']['kind'] == 'krill'
    digest = sha(candidate / 'katakis-auto.d64')
    assert digest == a['disk_sha256'] == b['disk_sha256']
    assert (candidate / 'katakis-auto.d64').read_bytes() == (clean / 'katakis-auto.d64').read_bytes()
    for key in ('boot_prg_sha256', 'occupied_file_blocks', 'free_file_blocks'):
        assert a[key] == b[key], key
    proof = dict(status='pass', candidate=str(candidate), clean_build=str(clean),
                 image_sha256=digest, byte_identical=True,
                 original_capture_rebuild=str(source), original_capture_proof_sha256=sha(source / 'rebuild-proof.json'),
                 original_resources_exact=28, original_payload_bytes=capture_proof['total_payload_bytes'],
                 candidate_manifest_sha256=sha(candidate / 'manifest-auto.json'),
                 clean_manifest_sha256=sha(clean / 'manifest-auto.json'),
                 native_qualification_is_separate=True)
    target = clean / 'rebuild-proof.json'
    assert not target.exists(), 'An earlier rebuild receipt is never replaced'
    target.write_text(json.dumps(proof, indent=2) + '\n')
    shutil.copytree(candidate, frozen)
    assert sha(frozen / 'katakis-auto.d64') == digest
    assert (frozen / 'manifest-auto.json').read_bytes() == (candidate / 'manifest-auto.json').read_bytes()
    print(json.dumps(dict(status='pass', frozen=str(frozen), image_sha256=digest, clean_rebuild_byte_identical=True), indent=2))


if __name__ == '__main__':
    main()
