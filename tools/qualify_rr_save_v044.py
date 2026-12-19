"""Exercise actual RR3.8Q menu reset saving and readback, using private valid scores."""
from pathlib import Path
import argparse,hashlib,json,shutil,sys
from hidden_vice import HiddenViceBinary
from keyboard_snapshot import set_keys
from run_buddy_tests import screenshot_png_stdlib
from vice_binary import ViceBinary
from qualify_menu_features import replace_file
from qualify_combined_loader import read_disk
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'benchmarks'))
from timing import take_clock
ViceBinary.screenshot=screenshot_png_stdlib
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--image',type=Path,required=True);p.add_argument('--manifest',type=Path);p.add_argument('--rr',type=Path,required=True);p.add_argument('--kernal',action='store_true');p.add_argument('--out',type=Path,required=True);p.add_argument('--vice',type=Path,default=Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe'))
 a=p.parse_args();image=a.image.resolve();mp=(a.manifest or image.parent/'manifest-auto.json').resolve();m=json.loads(mp.read_text());assert sha(image)==m['disk_sha256'];a.rr=a.rr.resolve();assert a.rr.stat().st_size==65536
 out=a.out.resolve();out.mkdir(parents=True,exist_ok=False);f=m['frontend']['symbols'];b=m['backend']['symbols']
 files=read_disk(image.read_bytes());factory=files['1F'];seed=bytearray(factory);seed[6:16]=bytes(x&63 if 65<=x<=90 else x for x in b'RR SAVE 01');seed=bytes(seed);assert seed!=factory
 media=out/'working.d64';media.write_bytes(replace_file(image.read_bytes(),'1F',seed));initial=sha(media)
 assert {name for name in files if files[name]!=read_disk(media.read_bytes())[name]}=={'1F'}
 extra=['-drive8type','1542','-drive8truedrive','-drive8idle','0','-drive8rpm','30000','+trapdevice8','+busdevice8','-parallel8','0','-8',str(media),'+autostart-handle-tde','-cartrr',str(a.rr),'+rrbioswrite']
 v=HiddenViceBinary(a.vice,out/'vice.log',extra_cli=extra)
 r=dict(status='running',scenario='save-kernal' if a.kernal else 'save-auto',scope=__doc__,image_sha256=sha(image),manifest_sha256=sha(mp),script_sha256=sha(__file__),cartridge_sha256=sha(a.rr),source_image=str(image),private_media_initial_sha256=initial,valid_private_score_fixture=True,fixture_changes_only_1F=True,requested_policy=int(a.kernal),game_ram_writes=False,game_register_writes=False,events=[],inputs=[],checks={})
 def save():(out/'result.json').write_text(json.dumps(r,indent=2)+'\n')
 def capture(label,pixels=False):
  regs=v.registers();clk=take_clock(v,out/(label+'.vsf'));ram=v.memory(0,65535,'ram');row=dict(label=label,clock=clk,registers=regs,backend_mode=ram[b['loaderMode']],hooks=ram[0x330:0x334].hex(),init_available=ram[f['InitAvailable']],scores_sha256=hashlib.sha256(ram[0x670d:0x6800]).hexdigest())
  if pixels:v.screenshot(out/(label+'.png'))
  r['events'].append(row);save();print(label,hex(regs['PC']),flush=True);return ram,row
 def point(pc,label,pixels=False):v.resume_until(pc,180);return capture(label,pixels)
 def keys(tag,names=()):r['inputs'].append(set_keys(v,out,tag,names));save()
 save()
 try:
  v.__enter__();r['command_line']=v.command_line
  for _ in range(16):v.run_instructions(65535)
  v.screenshot(out/'RR-boot-menu.png');keys('RR-install-fastload-F7',['F7'])
  for _ in range(4):v.run_instructions(16384)
  keys('RR-F7-release');ready=bytes([18,5,1,4,25,46])
  for _ in range(128):
   v.run_instructions(16384)
   if ready in v.memory(0x400,0x7e7,'ram'):break
  else:raise RuntimeError('No READY after released F7')
  ram,_=capture('BASIC',True);hooks=ram[0x330:0x334];r['initial_load_save_hooks']=hooks.hex()
  v.key_buffer(b'LOAD"*",8,1\rRUN\r');point(f['FrontendWait'],'cold-menu',True)
  if a.kernal:
   keys('select-KERNAL',['8']);point(f['FrontendRender'],'KERNAL-selected');keys('8-release');point(f['FrontendWait'],'KERNAL-menu')
  keys('reset-R',['R']);point(f['ResetScores'],'reset-accepted');keys('reset-R-release');ram,_=point(f['ResetConfirm'],'reset-confirm',True);assert ram[0x670d:0x6800]==seed
  r['checks']['seeded_persistent_scores_loaded_exactly']=True
  keys('confirm-Y',['Y']);point(f['EnsureMenuLoader'],'reset-loader-request');keys('Y-release');point(b['InitLoader'],'init-entry');point(b['ReleaseBus'],'bus-release-entry')
  watched=v.checkpoint(b['BusWaitRound'],stop=False);point(b['BusReleased'],'bus-release-done');r['poll_round_entries']=v.checkpoint_info(watched)['hits'];v.delete_checkpoint(watched);assert not r['poll_round_entries']
  assert next(e for e in r['events'] if e['label']=='bus-release-entry')['init_available']==1
  point(b['SetMode'],'mode-selected');ram,_=point(f['MenuSaveScores'],'actual-menu-saver',True);assert ram[b['loaderMode']]==(0 if a.kernal else 255)
  point(0x8000,'actual-save-overlay-entry');ram,_=point(f['MenuVerified'],'poisoned-readback-and-local-verification');assert ram[0x670d:0x6800]==factory and v.registers()['X']==0
  point(f['ResetSaved'],'reset-reported-saved');ram,_=point(f['ResetStatusWait'],'reset-success-ui',True);assert ram[0x65fc]==0
  after=read_disk(media.read_bytes());assert after.keys()==files.keys() and after['1F']==factory
  assert all(after[name]==files[name] for name in files if name!='1F')
  r['checks'].update(cold_loader_skips_wait=True,actual_requested_backend_selected=True,actual_saver_and_poisoned_readback_succeeded=True,factory_score_file_persisted_exactly=True,all_non_score_files_unchanged=True,success_ui_and_zero_save_result=True)
  assert all(e['hooks']==hooks.hex() for e in r['events']);r['checks']['RR_load_save_hooks_preserved']=True
  r['score_file_after_sha256']=hashlib.sha256(after['1F']).hexdigest();r['expected_factory_prg_sha256']=hashlib.sha256(factory).hexdigest();r['status']='pass'
 except BaseException as e:
  r.update(status='fail',error=repr(e))
  try:capture('failure',True)
  except BaseException:pass
 finally:
  r['closure']=v.close();r['source_unchanged']=sha(image)==m['disk_sha256'];r['cartridge_unchanged']=sha(a.rr)==r['cartridge_sha256'];r['private_media_final_sha256']=sha(media)
  r['checks']['source_and_external_ROM_unchanged']=r['source_unchanged'] and r['cartridge_unchanged'];r['checks']['owned_process_closed_normally']=r['closure']['process_closed'] and not r['closure']['kill_used']
  if r['status']=='pass' and not all(r['checks'].values()):r['status']='fail'
  save()
 print(json.dumps(dict(status=r['status'],scenario=r['scenario'],checks=r['checks'],error=r.get('error')),indent=2))
 if r['status']!='pass':raise SystemExit(1)
if __name__=='__main__':main()
