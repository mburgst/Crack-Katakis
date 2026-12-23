"""Headless VICE check of the Katakis TrainerMenuKit menu (PAL/NTSC, 1541 true drive).

Cold menu, hotkeys, score dialog and return, E-preview ending return (the real
final-fire continuation at $83B5) with the warm bootstrap reload back into the
kit with all values kept, then start: options in $65F2-$65FE and the game.
Variant -completed: after a completed game the ending's final fire restarts
the game like the original (no menu), options kept.
"""
from pathlib import Path
import json, re, sys
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT.parent / 'TrainerMenuKit/tests'))
from hidden_vice import HiddenViceBinary  # noqa: E402
from keyboard_matrix import set_keys  # noqa: E402
VICE = Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')
FB = ROOT / 'build/frontend-kit'
DISK = ROOT / 'build/game-kit/katakis-auto.d64'


def kit_labels():
    return {n: int(v, 16) for n, v in re.findall(r'^(\w+)\s*=\s*\$([0-9a-fA-F]+)', (FB / 'kit/trainer-menu.labels').read_text(), re.M)}


def dasm_symbols():
    out = {}
    for line in (FB / 'frontend.sym').read_text().splitlines():
        m = re.match(r'^(\w+)\s+([0-9a-fA-F]{4})\s', line)
        if m:
            out[m[1]] = int(m[2], 16)
    return out


def run(machine, disk=DISK, tag='', completed=False):
    out = HERE / 'test-runs' / (machine + tag)
    out.mkdir(parents=True, exist_ok=True)
    k, f = kit_labels(), dasm_symbols()
    res = {'machine': machine, 'disk': str(disk), 'checks': []}

    def check(name, ok, detail=None):
        res['checks'].append(dict(name=name, ok=bool(ok), detail=detail))
        print(('PASS ' if ok else 'FAIL ') + machine + tag + ' ' + name, '' if detail is None else detail)

    v = HiddenViceBinary(VICE, out / 'vice.log', machine=machine,
                         extra_cli=['-drive8type', '1541', '-drive8truedrive', '+autostart-handle-tde', '-8', str(disk)])
    with v:
        def frames(n):
            for _ in range(n):
                v.resume_until(k['tm_frame'], timeout=60)

        def key(name, until=None):
            set_keys(v, out / 'kbd', [name])
            if until is not None:
                v.resume_until(until, timeout=60)
                set_keys(v, out / 'kbd', [])
                return
            frames(2)
            set_keys(v, out / 'kbd', [])
            frames(6)

        def values():
            return list(v.memory(k['tm_values'], k['tm_values'] + 17))

        v.resume_until(0xa474, timeout=60)
        v.key_buffer(b'LOAD"*",8,1\rRUN\r')
        v.resume_until(k['tm_frame'], timeout=180)
        frames(20)
        v.screenshot(out / '01-menu.png')
        for name in ('1', '2', '7', '7', 'S', '9'):
            key(name)
        want = values()
        check('hotkeys set master, lives, level 3, satellite, skip intro',
              want[0] == 1 and want[1] == 1 and want[6] == 3 and want[7] == 1 and want[11] == 1, want)
        v.screenshot(out / '02-menu-set.png')
        key('V', until=k['tm_exit'])
        v.resume_until(f['FE_ReturnWait'], timeout=120)
        for _ in range(20):
            v.run_instructions(20000)
        v.screenshot(out / '03-scores.png')
        check('scores loaded', v.memory(0x6705, 0x6705)[0] == 1)
        key('RETURN', until=f['FrontendRender'])
        v.resume_until(k['tm_frame'], timeout=60)
        frames(10)
        check('values kept after the score dialog', values() == want, values())
        if 'FrontendDocs' in f:         # v0.4.6: guide on key D, twice (the second time from memory)
            for visit in (1, 2):
                key('D', until=k['tm_exit'])
                pages = []
                for page in range(7):
                    if page:
                        set_keys(v, out / 'kbd', ['SPACE'])
                        v.resume_until(f['PrintString'], timeout=60)
                        set_keys(v, out / 'kbd', [])
                    v.resume_until(f['ReadKey'], timeout=120)
                    for _ in range(3):
                        v.run_instructions(20000)
                    text = bytes(c & 127 for c in v.memory(0x400, 0x7e7))
                    pages.append(text)
                    if visit == 1:
                        v.screenshot(out / ('docs-%d.png' % (page + 1)))
                digits = [chr(p[23 * 40 + 32]) + chr(p[23 * 40 + 34]) for p in pages]
                check('guide visit %d: six pages, then page 1 again' % visit,
                      digits == ['16', '26', '36', '46', '56', '66', '16'] and pages[0] == pages[6], digits)
                check('guide visit %d: one title per page, row 22 free' % visit,
                      all(p[:9] == bytes([11, 1, 20, 1, 11, 9, 19, 32, 45]) and not p[22 * 40:23 * 40].strip() for p in pages))
                key('RETURN', until=f['FrontendRender'])
                v.resume_until(k['tm_frame'], timeout=60)
                frames(10)
                check('values kept after the guide', values() == want, values())
        key('E', until=k['tm_exit'])
        v.resume_until(0x73f9, timeout=180)
        for _ in range(30):
            v.run_instructions(60000)
        if completed:
            v.write(0x6707, b'\x01')   # as after a game started from the menu
        v.set_registers(PC=0x83b5)   # the ending's final-fire continuation
        v.resume_until(f['FrontendReenter'], timeout=60)
        if completed:
            # Original behaviour: final fire restarts the game, no menu.
            hit = v.resume_until_any([k['tm_frame'], 0x64c7], timeout=240)
            pc = v.registers()['PC']
            check('completed game: ending restarts the game without the menu', pc == 0x64c7, hex(pc))
            opts = list(v.memory(0x65f2, 0x65fe))
            check('options kept for the restarted game', opts[0] == 1 and opts[1] == 1 and opts[5] == 2 and opts[9] & 1 and opts[12] == 1, [hex(x) for x in opts])
            for _ in range(200):
                v.run_instructions(60000)
            v.screenshot(out / '04-restarted-game.png')
            res['passed'] = all(c['ok'] for c in res['checks'])
            (out / 'result.json').write_text(json.dumps(res, indent=1))
            return res['passed']
        v.resume_until(k['tm_frame'], timeout=180)
        frames(20)
        v.screenshot(out / '04-menu-after-ending.png')
        check('kit back after the ending with all values', values() == want, values())
        key('RETURN', until=k['tm_exit'])
        v.resume_until(0x64c7, timeout=240)   # SkipIntro: straight to the original game start
        opts = list(v.memory(0x65f2, 0x65fe))
        check('options handed to the game', opts[0] == 1 and opts[1] == 1 and opts[5] == 2 and opts[9] & 1 and opts[12] == 1, [hex(x) for x in opts])
        for _ in range(200):
            v.run_instructions(60000)
        v.screenshot(out / '05-game.png')
    res['passed'] = all(c['ok'] for c in res['checks'])
    (out / 'result.json').write_text(json.dumps(res, indent=1))
    return res['passed']


if __name__ == '__main__':
    machines = sys.argv[1:] or ['pal', 'ntsc']
    ok = all([run(m) for m in machines] + [run(m, tag='-completed', completed=True) for m in machines])
    print('ALL PASSED' if ok else 'FAILED')
    sys.exit(0 if ok else 1)
