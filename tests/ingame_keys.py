"""Hidden VICE qualification of the v0.4.6 in-game switches (real key matrix).

python tests/ingame_keys.py start|play|crash|off|pause|skip|levels|gameover pal|ntsc [...]
`start` boots the disk and leaves snapshots; the other parts resume from them.
"""
from pathlib import Path
import json, re, shutil, struct, sys, time
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent/'TrainerMenuKit/tests'))
from hidden_vice import HiddenViceBinary  # noqa: E402
from keyboard_matrix import set_keys, KEYCODE  # noqa: E402
KEYCODE['ARROWLEFT'] = 7*8 + 1         # top-left key, not cursor left
SKIP, BOSS, NUKE = 0x0bfd, 0x0861, 0x0870   # entries of the three one-shot trainers
VICE = Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')
DISK = ROOT/'build/game-v046/katakis-auto.d64'
OUT = ROOT/'build/ingame-keys-tests'
KIT = {n: int(x, 16) for n, x in re.findall(r'^(\w+)\s*=\s*\$([0-9a-fA-F]+)', (ROOT/'build/frontend-v046/kit/trainer-menu.labels').read_text(), re.M)}
POLL = 0x108b                       # call site, once per frame
LIVES, IMMUNE, SHIELD = 0x65f3, 0x65f4, 0x65f5
CODE = [0x36af, 0x36d7, 0x3717, 0x3499, 0x2cd9]
IMAGE = (ROOT/'build/frontend-v046/frontend.bin').read_bytes()
SYM = {m[1]: int(m[2], 16) for m in re.finditer(r'^(\w+)\s+([0-9a-f]{4})\s', (ROOT/'build/frontend-v046/frontend.sym').read_text(), re.M)}
KEYS = IMAGE[SYM['KeysImage']-0xc000:][:SYM['KeysSize']]
HOME = SYM['KeysTarget']             # resident switch code, below the F1/F3/F5 code at $0827
CALL = f'20{HOME & 255:02x}{HOME >> 8:02x}'


class Test:
    def __init__(self, part, machine, snapshot=None):
        self.name, self.machine = f'{machine}-{part}', machine
        self.dir = OUT/self.name
        self.dir.mkdir(parents=True, exist_ok=True)
        disk = self.dir/'working.d64'
        shutil.copyfile(DISK, disk)
        self.checks, self.snapshot = [], snapshot
        self.v = HiddenViceBinary(VICE, self.dir/'vice.log', machine=machine, extra_cli=[
            '-speed', '0', '-drive8type', '1541', '-drive8truedrive', '+autostart-handle-tde', '-8', str(disk)])

    def __enter__(self):
        self.v.__enter__()
        if self.snapshot:
            self.v.request(0xaa); time.sleep(1.5); self.v.registers(); self.v.events.clear()
            self.v.restore(OUT/f'{self.machine}-{self.snapshot}.vsf')
        return self

    def __exit__(self, *a):
        self.v.close()
        ok = bool(self.checks) and all(c[1] for c in self.checks) and a[0] is None
        (self.dir/'result.json').write_text(json.dumps(dict(passed=ok, checks=self.checks), indent=1))
        print('RESULT', self.name, 'PASS' if ok else 'FAIL', flush=True)

    def check(self, text, ok, detail=None):
        self.checks.append([text, bool(ok), detail])
        print('  ', 'ok  ' if ok else 'FAIL', self.name, text, '' if detail is None else detail, flush=True)

    def byte(self, a): return self.v.memory(a, a)[0]
    def state(self): return [self.byte(a) for a in (LIVES, IMMUNE, SHIELD)]
    def code(self): return bytes(self.byte(a) for a in CODE).hex()

    def frames(self, n, timeout=60):
        """n passes of the per-frame poll, counted by one checkpoint."""
        for _ in range(n):
            if self.v.resume_until_any([POLL, 0x0c79], timeout=timeout) == 0x0c79:
                self.prompt(); self.v.resume_until(POLL, timeout=timeout)

    def prompt(self):
        """Alternating mode: "PLAYER n" waits for fire. Runs outside the IRQ poll."""
        self.run(200000)
        if not (self.dir/'prompt.png').exists(): self.v.screenshot(self.dir/'prompt.png')
        self.joystick(16); self.v.resume_until(0x0cd0, timeout=60); self.joystick(0)

    def keys(self, *names): set_keys(self.v, self.dir/'kbd', list(names))

    def tap(self, name, hold=5, settle=14):
        self.keys(name); self.frames(hold)
        colour = self.v.memory(0xd020, 0xd020, 'io')[0] & 15
        self.keys(); self.frames(settle)
        return colour

    def joystick(self, value):
        """Control port 2 ($DC00). Port 1 cannot be driven this way; see ingame_keys_cpu.py."""
        module = 0
        a, b = self.dir/'joy-a.vsf', self.dir/'joy-b.vsf'
        self.v.snapshot(a); data = bytearray(a.read_bytes())
        name = f'JOYSTICK{module}'.encode(); at = data.find(name+bytes(16-len(name)))
        assert at >= 0 and data[at+16:at+18] == b'\1\2', data[at:at+30]
        struct.pack_into('<H', data, at+22, value)
        b.write_bytes(data); self.v.restore(b)

    def run(self, n):
        while n > 0: self.v.run_instructions(min(n, 50000)); n -= 50000

    def intact(self):
        """Resident switch code unchanged, its operand and state byte excluded."""
        now = bytearray(self.v.memory(HOME, HOME+len(KEYS)-1)); want = bytearray(KEYS)
        for i in (SYM['KeysRow7']+1, SYM['KeysLast']): now[i-HOME] = want[i-HOME] = 0
        return now == want


def menu(t, keys):
    v = t.v
    v.resume_until(0xa474, timeout=60)
    v.key_buffer(b'LOAD"*",8,1\rRUN\r')
    def f(n):
        for _ in range(n): v.resume_until(KIT['tm_frame'], timeout=60)
    v.resume_until(KIT['tm_frame'], timeout=100); f(20)
    for k in keys:
        t.keys(k); f(2); t.keys(); f(6)
    return f


def start(machine):
    for master in (True, False):
        with Test('start' if master else 'startoff', machine) as t:
            v = t.v
            f = menu(t, ('1', '9') if master else ('9',))
            if master: v.screenshot(t.dir/'menu.png')
            t.keys('RETURN'); v.resume_until(KIT['tm_exit'], timeout=60); t.keys()
            v.resume_until(0x64c7, timeout=60)
            v.resume_until(0x6f3c, timeout=60)      # title waits for F1/F3/F5
            for _ in range(20): v.run_instructions(50000)
            title = OUT/f'{machine}-title.vsf'; v.snapshot(title)
            for mode, key in (('one', 'F1'), ('two', 'F3'), ('team', 'F5')) if master else (('off', 'F1'),):
                v.restore(title)
                t.keys(key); v.resume_until(0x6f50, timeout=60); t.keys()
                v.resume_until(0x0942, timeout=60)
                t.frames(5)
                v.snapshot(OUT/f'{machine}-{mode}.vsf')
                t.check(mode+' mode byte', t.byte(0x2ea3) == dict(one=0, off=0, two=1, team=0x80)[mode], hex(t.byte(0x2ea3)))
                hook = v.memory(POLL, POLL+2)
                t.check(mode+' hook', bytes(hook) == (bytes.fromhex(CALL) if master else bytes.fromhex('ada32e')), bytes(hook).hex())
                if master: t.check(mode+' code image', t.intact())
            v.screenshot(t.dir/'game.png')


def play(machine, snapshot='one'):
    with Test('play-'+snapshot, machine, snapshot) as t:
        if snapshot == 'two':                       # "PLAYER 1" prompt after the fade-in waits for fire
            t.v.resume_until(0x0c79, timeout=60); t.prompt()
        t.v.write(0x349e, b'\xea'*5)                # fixture: hits do not kill, so the test is not interrupted
        t.frames(3)
        base = t.code()
        t.check('all switches off at start', t.state() == [0, 0, 0] and base == 'cececea9ce', base)
        for key, i, on in (('2', 0, 'adadada9ce'), ('3', 1, 'cecece60ce'), ('4', 2, 'cececea9ad')):
            c = t.tap(key); s = [0, 0, 0]; s[i] = 1
            t.check(f'key {key} on, light green border', t.state() == s and t.code() == on and c == 13, [t.state(), t.code(), c])
            t.check('border back to black', t.v.memory(0xd020, 0xd020, 'io')[0] & 15 == 0)
            c = t.tap(key)
            t.check(f'key {key} off, grey border', t.state() == [0, 0, 0] and t.code() == base and c == 12, [t.code(), c])
            t.tap(key, hold=60)
            t.check(f'key {key} held 60 frames toggles once', t.state() == s, t.state())
            t.tap(key)
        t.joystick(2); cia = t.v.memory(0xdc00, 0xdc01, 'io')
        t.check('joystick 2 reaches its port', cia[0] & 2 == 0, bytes(cia).hex()); t.joystick(0)
        for value in (1, 2, 4, 8, 16, 10, 25):
            t.joystick(value); t.frames(4); t.joystick(0); t.frames(2)
        t.check('stick released afterwards', t.v.memory(0xdc00, 0xdc00, 'io')[0] & 31 == 31)
        t.check('joystick 2 alone toggles nothing', t.state() == [0, 0, 0], t.state())
        for key, i in (('2', 0), ('3', 1), ('4', 2)):
            before = t.state(); before[i] ^= 1
            t.keys(key); t.frames(4)
            for value in (2, 0, 2, 8, 0, 1, 4, 0):
                t.joystick(value); t.frames(3)
            t.keys(); t.frames(4)
            t.check(f'key {key} held while the stick moves toggles once', t.state() == before, [before, t.state()])
        t.check('code image intact', t.intact())
        t.v.screenshot(t.dir/'end.png')


def deaths(t, frames, stop=None):
    """Run idle; count executed lethal branch bodies and life deductions."""
    ids = [t.v.checkpoint(a, stop=False) for a in (0x3499, 0x349b, 0x373b, POLL, 0x3733)]
    while True:
        t.v.run_instructions(20000)
        r = [t.v.checkpoint_info(i)['hits'] for i in ids]
        if r[3] >= frames or r[4]: break            # $3733: last life lost
    for i in ids: t.v.delete_checkpoint(i)
    return r[:3]


def crash(machine, *parts):
    for what in parts or ('none', 'lives', 'immunity'):
        with Test('crash-'+what, machine, 'one') as t:
            t.frames(3); lives = t.byte(0x40d6)
            if what != 'none': t.tap({'lives': '2', 'immunity': '3'}[what])
            hit, dead, respawn = deaths(t, 1500)
            now = t.byte(0x40d6); detail = dict(hits=hit, deaths=dead, respawns=respawn, lives=[lives, now])
            if what == 'none': t.check('original: deaths cost lives', dead > 0 and now < lives, detail)
            if what == 'lives': t.check('lives kept over deaths', dead > 0 and respawn > 0 and now == lives, detail)
            if what == 'immunity': t.check('hits do not kill', hit > 0 and dead == 0 and now == lives, detail)
            if what == 'immunity':
                t.tap('3'); h, d, r = deaths(t, 1500)
                t.check('off again: hits kill', d > 0, [h, d, r])
            t.check('code image intact', t.intact()); t.v.screenshot(t.dir/'end.png')


def off(machine):
    with Test('off', machine, 'off') as t:
        for k in '234':
            t.keys(k); t.frames(6); t.keys(); t.frames(6)
        t.check('master off: keys do nothing', t.state() == [0, 0, 0] and t.code() == 'cececea9ce', t.code())
        ids = [t.v.checkpoint(a, stop=False) for a in (SKIP, BOSS, NUKE)]
        for k in ('ARROWLEFT', 'F1', 'F3', 'F5'):
            t.keys(k); t.frames(6); t.keys(); t.frames(6)
        n = [t.v.checkpoint_info(i)['hits'] for i in ids]; t.check('master off: left arrow, F1, F3, F5 do nothing', n == [0, 0, 0], n)
        t.check('master off: call site original', bytes(t.v.memory(POLL, POLL+2)).hex() == 'ada32e')


def pause(machine):
    """Original F7 pause still works and the switches work inside it. Shield timer: declared fixture."""
    with Test('pause', machine, 'one') as t:
        t.frames(150)                               # F7 is ignored during the fade-in
        t.keys('F7'); t.frames(4); t.keys(); t.frames(4)
        t.check('F7 pauses', t.byte(0x24e) == 1)
        t.tap('4'); t.check('switch works while paused', t.state() == [0, 0, 1])
        t.joystick(16); t.frames(4); t.joystick(0); t.frames(4)
        t.check('fire resumes', t.byte(0x24e) == 0)
    with Test('shield', machine, 'one') as t:
        t.tap('3')                                  # immunity keeps the fixture ship alive
        def active():
            t.v.write(0x2d16, b'\1'); t.v.write(0x2d13, b'\x40'); t.v.write(0x2d14, b'\2')
        active(); i = t.v.checkpoint(0x2cd9, stop=False); t.frames(60)
        n = t.v.checkpoint_info(i)['hits']; a = t.byte(0x2d13)
        t.check('shield off: timer runs down', n > 0 and a < 0x40, [n, a])
        t.tap('4'); active(); t.frames(3); h0 = t.v.checkpoint_info(i)['hits']; t.frames(200)
        n = t.v.checkpoint_info(i)['hits']-h0; a = t.byte(0x2d13)
        t.check('shield on: timer frozen', n > 0 and a == 0x40 and t.byte(0x2d16) == 1, [n, a])


def skip(machine):
    """Left arrow is the level skip, F1 is free; F3, F5 and C=/Q in the arrow's row checked too."""
    with Test('skip', machine, 'one') as t:
        t.v.write(0x349e, b'\xea'*5)                # fixture: ship survives
        t.frames(200)
        ids = [t.v.checkpoint(a, stop=False) for a in (SKIP, BOSS, NUKE)]
        hits = lambda: [t.v.checkpoint_info(i)['hits'] for i in ids]
        def press(key, frames=6):
            before = hits(); t.keys(key); t.frames(frames); t.keys(); t.frames(4)
            return [a-b for a, b in zip(hits(), before)]
        for key, want in (('F1', [0, 0, 0]), ('F3', [0, 1, 0]), ('F5', [0, 0, 1]), ('RETURN', [0, 0, 0]), ('SPACE', [0, 0, 0]), ('2', [0, 0, 0])):
            n = press(key, 30); t.check(f'{key} held 30 frames', n == want, n)
        for value in (1, 2, 4, 8, 16, 10):
            t.joystick(value); t.frames(4); t.joystick(0); t.frames(2)
        t.check('joystick 2 skips nothing', hits()[0] == 0, hits())
        level = t.byte(0x200); before = hits()
        t.keys('ARROWLEFT'); t.v.resume_until(0x0942, timeout=90); t.frames(200)
        n = [a-b for a, b in zip(hits(), before)]
        t.check('left arrow held into the next level skips once', n == [1, 0, 0] and t.byte(0x200) == level+1, [n, t.byte(0x200)])
        t.keys(); t.frames(5); t.check('release does nothing', hits()[0] == 1)
        t.keys('ARROWLEFT'); t.v.resume_until(0x0942, timeout=90); t.keys(); t.frames(20)
        t.check('second press skips again', hits()[0] == 2 and t.byte(0x200) == level+2)
        t.check('code image intact', t.intact())


def levels(machine):
    """Left arrow through all 12 levels, ending, restart: switches and code survive every load."""
    with Test('levels', machine, 'one') as t:
        t.v.write(0x349e, b'\xea'*5)                # fixture: ship survives; re-applied after core reloads
        t.frames(200)
        t.tap('2'); t.tap('4')
        want, seen = [1, 0, 1], [t.byte(0x200)]
        while True:
            t.keys('ARROWLEFT'); t.frames(4); t.keys()
            pc = t.v.resume_until_any([0x0942, 0x73f9], timeout=90)
            if pc == 0x73f9: break
            t.frames(150); seen.append(t.byte(0x200))
            hook = bytes(t.v.memory(POLL, POLL+2)).hex()
            t.check(f'level {seen[-1]+1}', t.intact() and hook == CALL and t.state() == want and t.code() == 'adadada9ad', [hook, t.state()])
            t.tap('3'); t.check('  key 3 works here', t.state() == [1, 1, 1]); t.tap('3')
        t.check('all 12 levels visited in order', seen == list(range(12)), seen)
        t.run(1500000); t.v.screenshot(t.dir/'ending.png')
        t.v.set_registers(PC=0x83b5)                # the ending's own final-fire continuation
        t.v.resume_until(0x64c7, timeout=90)
        t.check('new game after the ending keeps the switches', t.state() == want and t.code() == 'adadada9ad', [t.state(), t.code()])
        t.check('call site installed again', bytes(t.v.memory(POLL, POLL+2)).hex() == CALL)


def gameover(machine):
    """Lose all lives, high-score entry and save, then a second game: code and switches intact."""
    with Test('gameover', machine, 'one') as t:
        t.frames(200); t.tap('4')
        t.v.write(0x40d6, b'\1')
        t.v.resume_until(0x3733, timeout=100)
        t.v.resume_until(0x646c, timeout=60); t.run(100000)
        t.joystick(16); t.v.resume_until(0x71d5, timeout=100); t.joystick(0); t.run(500000)
        for k in ('A', 'B', 'RETURN'):              # high-score name through the KERNAL keyboard routines
            t.keys(k); t.run(60000); t.keys(); t.run(200000)
        name = bytes(t.v.memory(0x670f+0, 0x670f+0xf0)); t.check('name typed', b'\1\2' in name, name[:32].hex())
        t.v.screenshot(t.dir/'name.png')
        t.keys('F1'); t.v.resume_until(0x7271, timeout=60); t.keys()        # F1 saves to disk
        t.v.resume_until(0x72c0, timeout=100)
        t.v.snapshot(OUT/f'{machine}-saved.vsf'); t.v.resume_until(0x6d1d, timeout=100); t.check('score saved and verified', t.byte(0x65fc) == 0, t.byte(0x65fc))
        t.run(1000000); t.v.screenshot(t.dir/'title.png')
        t.check('back at the title, code intact', t.intact())
        t.keys('F1'); t.v.resume_until(0x0942, timeout=100); t.keys()
        t.frames(200); t.check('second game keeps the switch', t.state() == [0, 0, 1])
        t.tap('4'); t.check('and the key still works', t.state() == [0, 0, 0] and t.code() == 'cececea9ce')


if __name__ == '__main__':
    OUT.mkdir(exist_ok=True)
    globals()[sys.argv[1]](sys.argv[2], *sys.argv[3:])
