#!/usr/bin/env python3
"""Losslessly expand original NBZ captures; audit finite NIB reads and compare sectors.

The LZ decoder is an altered Python translation of Marcus Geelnard's 2003-2006
LZ_Uncompress in NIBTools lz.c. Its original source and complete license are
retained in tools/vendor/nibtools/lz.c. No original capture is rewritten.

NIB reads are finite 8192-byte captures, often exceeding a physical revolution.
Their artificial end must not join their beginning when pairing sectors. This
tool therefore rejects boundary-crossing decoded records and never represents
raw NIB bytes as a supposedly playable circular G64.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import zlib

from audit_original import extract_dos, sector_count, track_records

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'analysis' / 'raw-captures'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unpack_nbz(data):
    """Altered Python translation of Geelnard's LZ_Uncompress; bounds checked."""
    if not data:
        raise ValueError('Empty NBZ')
    marker, position = data[0], 1
    output = bytearray()

    def variable():
        nonlocal position
        value = 0
        for _ in range(5):
            if position >= len(data):
                raise ValueError('Truncated NBZ variable')
            byte = data[position]
            position += 1
            value = (value << 7) | (byte & 127)
            if value > 0xffffffff:
                raise ValueError('Overflowing NBZ variable')
            if not byte & 128:
                return value
        raise ValueError('Overlong NBZ variable')

    while position < len(data):
        byte = data[position]
        position += 1
        if byte != marker:
            output.append(byte)
        else:
            if position >= len(data):
                raise ValueError('Truncated NBZ escape')
            if data[position] == 0:
                output.append(marker)
                position += 1
            else:
                length, offset = variable(), variable()
                if not 0 < offset <= len(output) or len(output) + length > 2000000:
                    raise ValueError('Invalid NBZ reference')
                for _ in range(length):
                    output.append(output[-offset])
    return bytes(output)


def nib_tracks(raw):
    if len(raw) < 256 or raw[:13] != b'MNIB-1541-RAW' or raw[13] != 3:
        raise ValueError('Not an MNIB version-3 capture')
    tracks = {}
    for index, at in enumerate(range(16, 256, 2)):
        halftrack, flags = raw[at:at+2]
        if not halftrack:
            if len(raw) != 256 + index * 8192:
                raise ValueError('NIB length does not match track table')
            return tracks
        track = halftrack / 2
        if track in tracks:
            raise ValueError('Repeated NIB track table position')
        payload = raw[256 + index*8192:256 + (index+1)*8192]
        if len(payload) != 8192:
            raise ValueError('Truncated NIB track')
        tracks[track] = flags, payload
    raise ValueError('NIB header has no track-table terminator')


def decode_finite_track(track, raw):
    all_records = track_records(raw)
    significant = [r for r in all_records if r['kind'] != 'other_sync_record']
    candidates = {}
    rejected = []
    if track == int(track) and 1 <= track <= 42:
        for index, header in enumerate(significant):
            if not (header['kind'] == 'header' and header['checksum_ok']
                    and header['track'] == track
                    and header['sector'] < sector_count(int(track))):
                continue
            if header['bit'] < header['sync_bits']:
                rejected.append(dict(reason='header sync crosses finite capture start', bit=header['bit']))
                continue
            if header['bit'] + 80 > len(raw)*8:
                rejected.append(dict(reason='header crosses finite capture end', bit=header['bit']))
                continue
            if index + 1 == len(significant):
                rejected.append(dict(reason='no following record before finite capture end', bit=header['bit']))
                continue
            data = significant[index+1]
            if data['kind'] == 'data' and data['checksum_ok']:
                if data['bit'] + 2580 > len(raw)*8:
                    rejected.append(dict(reason='data crosses finite capture end', bit=data['bit']))
                    continue
                candidates.setdefault(header['sector'], set()).add(data['_bytes'])
    sectors = {number: next(iter(values)) for number, values in candidates.items()
               if len(values) == 1}
    conflicts = {str(number): sorted(sha(value) for value in values)
                 for number, values in candidates.items() if len(values) != 1}
    records = [{key: value for key, value in rec.items() if key != '_bytes'}
               for rec in all_records]
    info = dict(track=track, bytes=len(raw), sha256=sha(raw),
                record_kinds=dict(Counter(r['kind'] for r in records)),
                checksum_valid_unambiguous_sectors=sorted(sectors),
                conflicting_payloads=conflicts, rejected_boundary_pairs=rejected,
                records=records)
    return info, sectors


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')


def audit_nbz(source):
    original = source.read_bytes()
    raw = unpack_nbz(original)
    nib = nib_tracks(raw)
    stem = source.stem
    side = 1 if '_s1[' in stem else 2
    variant = 'alt' if '(alt)' in stem else 'verified'
    name = f'side{side}-{variant}'
    directory = OUT / name
    directory.mkdir(parents=True, exist_ok=True)
    expanded = directory / (stem + '.nib')
    if expanded.exists() and expanded.read_bytes() != raw:
        raise ValueError('Existing expanded NIB differs')
    expanded.write_bytes(raw)
    logical, tracks = {}, []
    for track, (flags, payload) in sorted(nib.items()):
        info, sectors = decode_finite_track(track, payload)
        info.update(density_and_status_byte=flags, density_zone=flags & 3,
                    no_sync_flag=bool(flags & 0x40), no_cycle_flag=bool(flags & 0x20))
        tracks.append(info)
        for sector, data in sectors.items():
            logical[int(track), sector] = data
    missing = []
    diagnostic, errors = bytearray(), bytearray()
    for track in range(1, 36):
        for sector in range(sector_count(track)):
            data = logical.get((track, sector))
            if data is None:
                missing.append([track, sector])
                diagnostic.extend(bytes(256))
                errors.append(2)
            else:
                diagnostic.extend(data)
                errors.append(1)
    diagnostic_path = directory / 'logical-diagnostic-with-errors.d64'
    diagnostic_path.write_bytes(diagnostic + errors)
    report = dict(schema_version=1, source=str(source), source_bytes=len(original),
                  source_sha256=sha(original), format='NBZ / MNIB version 3',
                  expanded_nib=str(expanded), expanded_nib_bytes=len(raw),
                  expanded_nib_sha256=sha(raw), expanded_nib_crc32=f'{zlib.crc32(raw):08x}',
                  expanded_header_hex=raw[:256].hex(), track_positions=sorted(nib),
                  tracks=tracks, standard_35_track_valid_sectors=683-len(missing),
                  standard_35_track_unavailable_sectors=missing,
                  complete_standard_35_track_sector_view=not missing,
                  diagnostic_d64=str(diagnostic_path),
                  diagnostic_d64_sha256=sha(diagnostic + errors),
                  diagnostic_error_map='1=verified payload; 2=unavailable, zero filled diagnostic only',
                  limitations=[
                      'Lossless NBZ expansion, no track bytes normalized or remastered.',
                      'Standard sectors decoded directly from finite NIB capture, never artificial circular wrap.',
                      'Diagnostic D64 omits physical protection; not qualified bootable or playable.',
                      'All resources outside DOS chains need separate loader analysis.',
                      'Collection provenance is not proof of virgin retail contents.'])
    extract_dos(logical, directory, report)
    report['all_dos_file_chains_extracted'] = not report.get('directory_error') and not report['file_errors']
    report['source_sha256_after'] = sha(source.read_bytes())
    report['source_unchanged'] = report['source_sha256_after'] == report['source_sha256']
    if not report['source_unchanged']:
        raise ValueError('Original NBZ changed during audit')
    save_json(directory / 'audit.json', report)
    return name, side, logical, report


def read_diagnostic(name, side):
    directory = ROOT / 'analysis' / name
    report = json.loads((directory / 'audit.json').read_text(encoding='utf-8'))
    data = (directory / 'logical-diagnostic-with-errors.d64').read_bytes()
    if len(data) != 683*257:
        raise ValueError('Expected 35-track diagnostic D64 with error map')
    logical = {}
    at = 0
    for track in range(1, 36):
        for sector in range(sector_count(track)):
            if data[683*256 + at] == 1:
                logical[track, sector] = data[at*256:(at+1)*256]
            at += 1
    return name, side, logical, report


def byte_runs(left, right):
    ranges = []
    start = None
    for at in range(len(left) + 1):
        differs = at < len(left) and left[at] != right[at]
        if differs and start is None:
            start = at
        elif not differs and start is not None:
            ranges.append(dict(offset=start, count=at-start,
                               left_hex=left[start:at].hex(), right_hex=right[start:at].hex()))
            start = None
    return ranges


def compare(left, right):
    ln, _, ls, _ = left
    rn, _, rs, _ = right
    common = set(ls) & set(rs)
    diffs = []
    for key in sorted(common):
        if ls[key] != rs[key]:
            diffs.append(dict(track=key[0], sector=key[1], left_sha256=sha(ls[key]),
                              right_sha256=sha(rs[key]), byte_differences=byte_runs(ls[key], rs[key])))
    return dict(left=ln, right=rn, equal_sectors=len(common)-len(diffs),
                differing_sectors=diffs, only_left=[list(x) for x in sorted(set(ls)-set(rs))],
                only_right=[list(x) for x in sorted(set(rs)-set(ls))])


def highscore_summary(name):
    path = OUT / name / 'files' / '01-HI.prg'
    raw = path.read_bytes()
    def screen_text(data):
        return ''.join(chr(byte+64) if 1 <= byte <= 26 else chr(byte)
                       if 32 <= byte < 96 else '{%02x}' % byte for byte in data)
    rows = []
    for index in range(10):
        row = raw[2+index*24:2+(index+1)*24]
        rows.append(dict(rank=index+1, name_screen_text=screen_text(row[4:14]),
                         score_screen_text=screen_text(row[15:21]),
                         level_screen_text=screen_text(row[22:24]), raw_hex=row.hex()))
    return dict(file=str(path), load_address=f'${int.from_bytes(raw[:2], "little"):04x}',
                sha256=sha(raw), trailing_byte_hex=raw[-1:].hex(),
                assumed_layout='Two-byte load address, ten 24-byte display rows, trailing byte; interpretation only, raw bytes retained.',
                rows=rows)


def main():
    sources = sorted((ROOT/'original'/'c64pp').glob('*.nbz'))
    if len(sources) != 4:
        raise ValueError('Expected exactly four acquired C64PP originals')
    captures = [audit_nbz(source) for source in sources]
    captures += [read_diagnostic('vice-original-side1', 1), read_diagnostic('vice-original-side2', 2)]
    comparisons = [compare(left, right) for at, left in enumerate(captures)
                   for right in captures[at+1:] if left[1] == right[1]]
    summary = dict(schema_version=1, scope='Read-only raw original comparison; no game-code patch',
                   captures=[dict(name=name, side=side, valid_standard_sectors=sum(t <= 35 for t,s in sectors),
                                  expanded_nib_sha256=report.get('expanded_nib_sha256'),
                                  expanded_nib_crc32=report.get('expanded_nib_crc32'),
                                  dos_files=[dict(name=file['name'], bytes=file.get('bytes'),
                                                  sha256=file.get('sha256'), chain=file['chain'])
                                             for file in report['files']])
                             for name,side,sectors,report in captures],
                   comparisons=comparisons,
                   preferred_pair=['side1-verified','side2-verified'],
                   preferred_reason='Both verified collection sides match all 683 standard sectors of the 2013 original G64 attachment; verified side 1 retains default zero-score Chris Huelsbeck dedication table. This supports a reference choice, not proof of an independently authenticated virgin retail capture.',
                   highscore_tables=[highscore_summary('side1-verified'), highscore_summary('side1-alt')],
                   provenance_caution='Four collection entries may derive from related captures; not assumed independent physical originals.')
    save_json(OUT/'comparison.json', summary)
    print(json.dumps(dict(captures=summary['captures'],
                          comparisons=[dict(left=item['left'], right=item['right'], equal_sectors=item['equal_sectors'],
                                            differing_sector_count=len(item['differing_sectors']),
                                            only_left=item['only_left'], only_right=item['only_right']) for item in comparisons]), indent=2))


if __name__ == '__main__':
    main()
