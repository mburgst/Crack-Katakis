"""Hidden-VICE check of the guide's other paths: python TrainerMenu/test_guide.py pal|ntsc
KERNAL loader chosen first, score reset dialog before the guide, page turning with the stick
in port 2, fire back to the menu, then the game start with the chosen trainers."""
import struct, sys
import test_kit_menu as t
from hidden_vice import HiddenViceBinary
from keyboard_matrix import set_keys
import os
VER = os.environ.get('KATAKIS_VERSION', 'v046')   # build folder suffix, e.g. v047

FB, DISK = t.ROOT / f'build/frontend-{VER}', t.ROOT / f'build/game-{VER}/katakis-auto.d64'


def main(machine):
    t.FB = FB
    k, f = t.kit_labels(), t.dasm_symbols()
    out = t.HERE / 'test-runs' / ('guide-' + machine); out.mkdir(parents=True, exist_ok=True)
    ok = True

    def check(name, good, detail=''):
        nonlocal ok
        ok &= bool(good); print('PASS' if good else 'FAIL', f'[{machine}] {name}', detail, flush=True)
    with HiddenViceBinary(t.VICE, out / 'vice.log', machine=machine, extra_cli=[
            '-drive8type', '1541', '-drive8truedrive', '+autostart-handle-tde', '-8', str(DISK)]) as v:
        def frames(n):
            for _ in range(n): v.resume_until(k['tm_frame'], timeout=60)

        def key(name, until=None):
            set_keys(v, out / 'kbd', [name])
            if until: v.resume_until(until, timeout=60)
            else: frames(2)
            set_keys(v, out / 'kbd', [])
            if not until: frames(6)

        def device(ident):
            n = b'JoyPort2Device'; v.request(0x52, bytes([1, len(n)]) + n + b'\4' + struct.pack('<I', ident))

        def stick(bits):
            device(37); v.joystick(1, 255 ^ bits)

        def page():
            for _ in range(8): v.run_instructions(20000)
            return chr(v.memory(0x400 + 23 * 40 + 32, 0x400 + 23 * 40 + 32)[0])
        values = lambda: list(v.memory(k['tm_values'], k['tm_values'] + 17))
        v.resume_until(0xa474, timeout=60); v.key_buffer(b'LOAD"*",8,1\rRUN\r')
        v.resume_until(k['tm_frame'], timeout=180); device(0); frames(20)
        for name in (('T', '2', 'L', 'I') if VER >= 'v049' else ('1', '3', '8', '9')): key(name)
        want = values()
        key('R', until=k['tm_exit']); v.resume_until(f['ResetConfirm'], timeout=120)
        for _ in range(5): v.run_instructions(20000)
        set_keys(v, out / 'kbd', ['N']); v.resume_until(f['ResetCancelled'], timeout=60); set_keys(v, out / 'kbd', [])
        frames(10); check('score reset cancelled, values kept', values() == want)
        key('D', until=k['tm_exit']); v.resume_until(f['ReadKey'], timeout=120)
        seen = [page()]
        for bits in (8, 8, 4, 4, 4):        # right, right, left, left, left (wraps to the last page)
            stick(bits); seen.append(page()); held = page(); v.joystick(1, 255); page()
            if held != seen[-1]: seen.append('held stick turned again')
        check('stick turns one page per push and wraps', seen == list('123216'), seen)
        stick(16); v.resume_until(f['FrontendRender'], timeout=60)
        for _ in range(8): v.run_instructions(20000)
        check('held fire does not start the game', v.registers()['PC'] != 0x64c7)
        v.joystick(1, 255); v.resume_until(k['tm_frame'], timeout=60); device(0); frames(10)
        check('fire returns to the menu, values kept', values() == want, values())
        key('RETURN', until=k['tm_exit']); v.resume_until(0x64c7, timeout=300)
        o = list(v.memory(0x65f2, 0x65fe))
        check('KERNAL loader: options handed to the game', o[0] == 1 and o[2] == 1 and o[11] == 1, o)
        for _ in range(200): v.run_instructions(60000)
        v.screenshot(out / 'game.png')
    print('RESULT', machine, 'PASS' if ok else 'FAIL')
    return ok


if __name__ == '__main__':
    sys.exit(not main(sys.argv[1]))
