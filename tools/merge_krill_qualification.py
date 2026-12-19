"""Merge disjoint, digest-bound production qualification groups.

This does not rerun or reinterpret a failed case. The release packager performs
the deeper per-case evidence checks before it accepts this aggregate.
"""
import argparse
import hashlib
import json
from pathlib import Path

from qualify_krill_matrix import plan


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', type=Path, required=True)
    parser.add_argument('--inputs', type=Path, nargs='+', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    image = args.image.resolve()
    manifest = image.parent / 'manifest-auto.json'
    digest, manifest_digest = sha(image), sha(manifest)
    cases, groups, receipts = {}, set(), []
    for source in args.inputs:
        source = source.resolve()
        report = json.loads(source.read_text())
        assert report['status'] == 'pass', source
        assert report['image_sha256'] == digest, source
        assert report['manifest_sha256'] == manifest_digest, source
        assert report['source_image_unchanged'], source
        groups.update(report['groups'])
        receipts.append(dict(path=str(source), sha256=sha(source)))
        for case in report['cases']:
            assert case['name'] not in cases, ('Duplicate case', case['name'])
            assert case['status'] == 'pass', case
            assert sha(case['evidence']) == case['proof_sha256'], case
            cases[case['name']] = case
    expected = {row['name'] for row in plan(image, manifest, args.output.parent, Path('fixture.crt'))}
    expected.update(('save-ar6-cold-reload', 'compiled-options'))
    assert cases.keys() == expected, dict(missing=sorted(expected-cases.keys()), extra=sorted(cases.keys()-expected))
    result = dict(status='pass', image=str(image), image_sha256=digest,
                  manifest=str(manifest), manifest_sha256=manifest_digest,
                  source_image_unchanged=sha(image) == digest,
                  groups=sorted(groups), cases=[cases[name] for name in sorted(cases)],
                  input_summaries=receipts, physical_sd2iec_tested=False,
                  natural_untrained_all_level_playthrough=False,
                  scope='29 separately scoped production cases; native fixtures and CPU options retain their declared limits')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    assert not args.output.exists(), 'Existing aggregate is not overwritten'
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(dict(status=result['status'], cases=len(cases), image_sha256=digest, output=str(args.output)), indent=2))


if __name__ == '__main__':
    main()
