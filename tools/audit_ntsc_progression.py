"""Run the existing original-only progression verifier on native NTSC VICE.

The verifier's actual keyboard F1 transitions are trainer driven. This wrapper
does not turn that loading/ending proof into a natural NTSC boss playthrough.
"""
import json
from pathlib import Path
import sys

import qualify_levels
from hidden_vice import HiddenViceBinary


class NtscVice(HiddenViceBinary):
    def __init__(self, *args, **kwargs):
        assert 'machine' not in kwargs
        super().__init__(*args, machine='ntsc', **kwargs)


if __name__ == '__main__':
    qualify_levels.HiddenViceBinary = NtscVice
    try:
        qualify_levels.main()
    finally:
        if '--folder' in sys.argv:
            folder = Path(sys.argv[sys.argv.index('--folder') + 1]).resolve()
            receipt = folder / 'qualification.json'
            if receipt.exists():
                report = json.loads(receipt.read_text())
                report['machine'] = 'ntsc'
                report['machine_selection'] = 'HiddenViceBinary machine=ntsc; native -ntsc CLI'
                report['scope_limit'] = ('Actual original-control startup, trainer-driven all-level '
                                         'loading and ending; not natural boss victories or full '
                                         'NTSC raster/audio/gameplay certification.')
                receipt.write_text(json.dumps(report, indent=2) + '\n')
                (folder / 'audit_ntsc_progression-source.py').write_bytes(Path(__file__).read_bytes())
