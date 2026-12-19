"""Trace the released v0.4.3 cold-menu start without game RAM/register edits."""
from pathlib import Path
import argparse,hashlib,json,shutil,sys,struct
from hidden_vice import HiddenViceBinary
from keyboard_snapshot import set_keys
from run_buddy_tests import screenshot_png_stdlib
from vice_binary import ViceBinary
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'benchmarks'))
from timing import take_clock
ViceBinary.screenshot=screenshot_png_stdlib
p=argparse.ArgumentParser();p.add_argument('--rr',type=Path);p.add_argument('--kernal',action='store_true');p.add_argument('--drive-type',type=int,choices=[1541,1542],default=1541);p.add_argument('--out',type=Path,required=True)
a=p.parse_args();out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
image=ROOT/'build/frozen-menu-start-v043-final/katakis-auto.d64';mp=image.parent/'manifest-auto.json';m=json.loads(mp.read_text())
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert sha(image)==m['disk_sha256']
media=out/'working.d64';shutil.copyfile(image,media)
f=m['frontend']['symbols'];b=m['backend']['symbols']
extra=['-drive8idle','0','-drive8rpm','30000','+trapdevice8','+busdevice8','-parallel8','0']
if a.rr:extra += ['-cartrr',str(a.rr.resolve()),'+rrbioswrite']
v=HiddenViceBinary(Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe'),out/'vice.log',extra_cli=['-drive8type',str(a.drive_type),'-drive8truedrive','-8',str(media),'+autostart-handle-tde']+extra)
r=dict(status='running',image_sha256=sha(image),manifest_sha256=sha(mp),force_kernal=a.kernal,drive_type=a.drive_type,script_sha256=sha(__file__),pal_cpu_hz=985248,game_ram_writes=False,game_register_writes=False,events=[],inputs=[],resources={},cartridge=str(a.rr.resolve()) if a.rr else None,cartridge_sha256=sha(a.rr) if a.rr else None)
def save():(out/'result.json').write_text(json.dumps(r,indent=2)+'\n')
def point(pc,label):
 v.resume_until(pc,120);regs=v.registers();clk=take_clock(v,out/(label+'.vsf'))
 row=dict(label=label,pc=regs['PC'],clock=clk,registers=regs,backend_mode=v.memory(b['loaderMode'],b['loaderMode'],'ram')[0],backend_raw_hex=v.memory(b['BackendLoadRaw'],b['BackendLoadRaw']+2,'ram').hex(),iec_dd00=v.memory(0xdd00,0xdd00,'io')[0])
 if r['events']:row.update(cycles=clk-r['events'][-1]['clock'],pal_seconds=(clk-r['events'][-1]['clock'])/985248)
 r['events'].append(row);save();print(label,hex(pc),row.get('pal_seconds'),flush=True)
 return row
try:
 v.__enter__()
 for name in ('TrapDevice8','BusDevice8','Drive8IdleMethod','Drive8RPM','Drive8WobbleFrequency','Drive8WobbleAmplitude','Drive8ParallelCable','Drive8RAM2000','Drive8RAM4000','Drive8RAM6000','Drive8RAM8000','Drive8RAMA000','RRrevision','RRBiosWrite'):
  q=name.encode();reply=v.request(0x51,bytes([len(q)])+q);r['resources'][name]=int.from_bytes(reply[2:2+reply[1]],'little')
 save()
 if a.rr:
  for _ in range(16):v.run_instructions(65535)
  v.screenshot(out/'RetroReplay-boot-menu.png');v.snapshot(out/'RetroReplay-boot-menu.vsf')
  r['inputs'].append(set_keys(v,out,'RR-install-fastload-F7',['F7']))
 point(0xa474,'BASIC')
 if a.rr:r['inputs'].append(set_keys(v,out,'RR-F7-release'))
 v.key_buffer(b'LOAD"*",8,1\rRUN\r');point(f['FrontendWait'],'cold-menu')
 if a.kernal:
  r['inputs'].append(set_keys(v,out,'select-KERNAL',['8']));point(f['FrontendRender'],'KERNAL-selected');r['inputs'].append(set_keys(v,out,'option-release'));point(f['FrontendWait'],'KERNAL-menu')
 r['inputs'].append(set_keys(v,out,'press-Return',['RETURN']));point(f['FrontendStartGame'],'Return-accepted')
 r['inputs'].append(set_keys(v,out,'release-Return'))
 phases=[(f,'StartGameAction','start-loading'),(f,'EnsureHighscores','score-request'),(b,'BackendLoadRaw','score-raw-entry'),(f,'ScoresLoadedNow','scores-read'),(f,'EnsureLoader','loader-request'),(b,'InitLoader','init-entry'),(b,'ReleaseBus','bus-release-entry'),(b,'BusReleased','bus-release-done'),(b,'DetectVideo','video-detect')]
 if not a.kernal:phases += [(b,'install','native-install')]
 phases += [(b,'SetMode','mode-selected'),(f,'LoadBaselineLow','low-request'),(b,'BackendLoadRaw','low-raw-entry'),(f,'MenuBufferDone','low-read'),(f,'MenuMemDepack','low-depack-entry'),(f,'FrontendBaselineRestored','low-depack-done'),(f,'ApplyOptions','options-entry'),(f,'FE_ShowIntro','options-done'),(b,'BackendLoadPacked','intro-packed-entry')]
 for table,key,label in phases:point(table[key],label)
 point(0xa28c,'original-intro-entry');v.screenshot(out/'original-intro-entry.png')
 for pc,label in [(0xc219,'intro-copy-done'),(0xc2f4,'intro-display-configured'),(0xc21d,'intro-display-setup-return'),(0xc220,'intro-data-setup-done'),(0xc223,'intro-original-delay-done'),(0xc226,'intro-frame-animation-done'),(0xc229,'intro-glyph-drawing-done'),(0xc22c,'intro-IRQ-installed'),(0xc22f,'intro-first-logo-motion-done'),(0xc232,'intro-second-logo-motion-done'),(0xc77a,'original-intro-input')]:
  point(pc,label);v.screenshot(out/(label+'.png'))
 r['status']='pass';start=next(e['clock'] for e in r['events'] if e['label']=='start-loading');r['start_to_intro_entry_pal_seconds']=(next(e['clock'] for e in r['events'] if e['label']=='original-intro-entry')-start)/985248;r['start_to_intro_input_pal_seconds']=(r['events'][-1]['clock']-start)/985248
except BaseException as e:
 r.update(status='fail',error=repr(e));raise
finally:
 r['closure']=v.close();r['source_unchanged']=sha(image)==m['disk_sha256'];r['private_media_unchanged']=sha(media)==m['disk_sha256'];r['cartridge_unchanged']=not a.rr or sha(a.rr)==r['cartridge_sha256'];save()
print(json.dumps({k:v for k,v in r.items() if k not in ('events','inputs')},indent=2))
