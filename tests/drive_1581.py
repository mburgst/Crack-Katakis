"""1581 qualification of the D81 without snapshots.

python tests/drive_1581.py levels|save|reload pal|ntsc   (reload needs save first)

VICE snapshots do not bring a true-drive 1581 back in a usable state: after a
restore the next Krill load fails (GameLoaderFailure $65EC). The snapshot-based
ingame_keys.py parts therefore stay on the 1541; this file boots the D81 and
plays straight through instead. The D81 is tools/d64_to_d81.py of the release D64.
"""
import os, sys, struct, shutil
os.environ.setdefault('KATAKIS_VERSION', 'v049'); os.environ['KATAKIS_DRIVE'] = '1581'
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ingame_keys as K
part, m = sys.argv[1], sys.argv[2]
def joy(v, bits):
    n=b'JoyPort2Device'; v.request(0x52, bytes([1,len(n)])+n+b'\4'+struct.pack('<I',37)); v.joystick(1,255^bits)
def boot(t, master=True):
    v=t.v; K.menu(t,(K.MK_MASTER,K.MK_INTRO) if master else (K.MK_INTRO,))
    t.keys('RETURN'); v.resume_until(K.KIT['tm_exit'],timeout=60); t.keys()
    v.resume_until(0x6f3c,timeout=120)
    for _ in range(20): v.run_instructions(50000)
    t.keys('F1'); v.resume_until(0x6f50,timeout=60); t.keys()
    v.resume_until(0x0942,timeout=120); t.frames(200)
if part=='levels':
  with K.Test('probe-levels', m) as t:
    v=t.v; boot(t); v.write(0x349e,b'\xea'*5); seen=[t.byte(0x200)]
    while True:
        t.keys('ARROWLEFT'); t.frames(4); t.keys()
        pc=v.resume_until_any([0x0942,0x73f9,0x65ec],timeout=120)
        if pc!=0x0942: break
        t.frames(150); seen.append(t.byte(0x200))
    t.check('all 12 levels then ending', pc==0x73f9 and seen==list(range(12)), [hex(pc),seen])
    t.run(1500000); v.screenshot(t.dir/'ending.png')
    v.set_registers(PC=0x83b5); v.resume_until(0x64c7,timeout=120)
    v.resume_until(0x6f3c,timeout=120); t.check('back at the title after the ending', True)
    t.keys('F1'); v.resume_until(0x0942,timeout=120); t.keys(); t.frames(100)
    t.check('new game loads level 1', t.byte(0x200)==0, t.byte(0x200))
elif part=='save':
  with K.Test('probe-save', m) as t:
    v=t.v; boot(t)
    v.write(0x40d6,b'\1'); v.resume_until(0x3733,timeout=100); v.resume_until(0x646c,timeout=60); t.run(100000)
    joy(v,16); where=v.resume_until_any([0x71d5,0x6f3c],timeout=100); joy(v,0)
    t.check('high-score entry', where==0x71d5, hex(where)); t.run(500000)
    for k in ('A','B','RETURN'):
        t.keys(k); t.run(60000); t.keys(); t.run(200000)
    t.keys('F1'); v.resume_until(0x7271,timeout=60); t.keys()
    v.resume_until(0x72c0,timeout=100); v.resume_until(0x6d1d,timeout=100)
    t.check('score saved and verified on the 1581', t.byte(0x65fc)==0, t.byte(0x65fc))
    t.run(1000000); v.screenshot(t.dir/'title.png')
    t.keys('F1'); v.resume_until(0x0942,timeout=120); t.keys(); t.frames(50); t.check('second game starts', True)
  shutil.copyfile(t.dir/'working.d81', K.OUT/f'{m}-saved.d81')
elif part=='reload':
  K.DISK=K.OUT/f'{m}-saved.d81'
  with K.Test('probe-reload', m) as t:
    v=t.v; K.menu(t,(K.MK_INTRO,)); t.keys('RETURN'); v.resume_until(K.KIT['tm_exit'],timeout=60); t.keys()
    v.resume_until(0x6f3c,timeout=120)
    name=bytes(v.memory(0x670f,0x670f+0xf0)); t.check('saved name read back after a cold start', b'\1\2' in name, name[:24].hex())
