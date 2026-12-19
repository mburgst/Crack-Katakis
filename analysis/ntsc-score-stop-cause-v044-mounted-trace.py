"""Replay the saved pre-V failure state and observe the real KERNAL false STOP.

No game byte/register edits: restore the complete captured emulator state,
mount its matching private disk, and observe actual ROM/IRQ execution.
"""
from pathlib import Path
import sys,json,hashlib
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools'))
from hidden_vice import HiddenViceBinary
from run_buddy_tests import screenshot_png_stdlib
from vice_binary import ViceBinary
ViceBinary.screenshot=screenshot_png_stdlib
HERE=Path(__file__).resolve().parent
source=ROOT/'tests/loader-init-v044-final/ntsc8-space/scores-V-keys.vsf'
image=source.parent/'working-copy.d64'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
original=sha(image)
v=HiddenViceBinary(Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe'),HERE/'vice.log',machine='ntsc',extra_cli=['-drive8type','1541','-drive8truedrive','-8',str(image),'+autostart-handle-tde'])
r=dict(status='running',scope=__doc__,snapshot=str(source),snapshot_sha256=sha(source),private_media_sha256=original,
       snapshot_replay=True,emulator_state_restored=True,direct_game_ram_or_register_edits=False,events=[])
def save():(HERE/'result.json').write_text(json.dumps(r,indent=2)+'\n')
def capture(label):
 regs=v.registers();ram=v.memory(0,65535,'ram');io={hex(a):v.memory(a,a,'io')[0] for a in (0xdc00,0xdc01,0xdc02,0xdc03,0xdc0d)}
 row=dict(label=label,registers=regs,io=io,stkey=ram[0x91],keyboard_current=ram[0xcb],load_status=ram[0x90],load_end=ram[0xae]|ram[0xaf]<<8,stack_hex=ram[0x1d0:0x200].hex())
 (HERE/(label+'.bin')).write_bytes(ram);v.snapshot(HERE/(label+'.vsf'));r['events'].append(row);save()
 print(label,regs,'pins',io,'STKEY',ram[0x91],flush=True);return row
try:
 v.__enter__();v.restore(source);capture('restored-held-V-before-menu-dispatch')
 for i in range(30):
  v.resume_until(0xf6bc,120);row=capture('UDTIM-read-'+str(i))
  if row['io']['0xdc01']==0x7f:
   v.resume_until(0xf6da,120);bad=capture('UDTIM-about-to-store-false-STOP');assert bad['registers']['A']==0x7f
   v.run_instructions(1);written=capture('false-STOP-stored');assert written['stkey']==0x7f
   v.resume_until(0xf6ed,120);stop=capture('ROM-load-tests-STOP');assert stop['stkey']==0x7f
   v.resume_until(0xf633,120);abort=capture('ROM-load-abort');assert abort['load_status']==0
   v.resume_until(0x65ec,120);failure=capture('game-receives-ROM-abort');assert failure['registers']['A']==0 and failure['registers']['FL']&1
   r['status']='pass';break
  v.run_instructions(1)
 else:raise AssertionError('No false STOP sample found')
except BaseException as e:r.update(status='fail',error=repr(e));raise
finally:r['closure']=v.close();r['private_media_unchanged']=sha(image)==original;save()
