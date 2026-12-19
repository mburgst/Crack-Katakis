"""Trace cold/warm loader initialization with screenshot settings and optional RR3.8Q.

BASIC load/run, real keyboard-module input, optional F7 RetroReplay menu input.
No game RAM/register writes. Each run uses private media and an external ROM.
"""
from pathlib import Path
import argparse,hashlib,json,shutil,struct,sys
from hidden_vice import HiddenViceBinary
from keyboard_snapshot import set_keys
from run_buddy_tests import screenshot_png_stdlib
from vice_binary import ViceBinary
from qualify_levels import prepared_inputs,comparison
from qualify_combined_loader import read_disk
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'benchmarks'))
from timing import take_clock
ViceBinary.screenshot=screenshot_png_stdlib
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--image',type=Path,required=True);p.add_argument('--manifest',type=Path)
 p.add_argument('--rr',type=Path);p.add_argument('--scenario',choices=['cold-auto','cold-kernal','kernal-auto','auto-kernal'],default='cold-auto')
 p.add_argument('--out',type=Path,required=True);p.add_argument('--vice',type=Path,default=Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe'))
 a=p.parse_args();image=a.image.resolve();mp=(a.manifest or image.parent/'manifest-auto.json').resolve()
 m,mraw,pinned=prepared_inputs(image,mp);out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
 media=out/'working.d64';shutil.copyfile(image,media);f=m['frontend']['symbols'];b=m['backend']['symbols']
 old_policy=int(a.scenario in ('cold-kernal','kernal-auto'));new_policy=int(a.scenario in ('cold-kernal','auto-kernal'));history=a.scenario in ('kernal-auto','auto-kernal')
 extra=['-drive8type','1542','-drive8truedrive','-drive8idle','0','-drive8rpm','30000','+trapdevice8','+busdevice8','-parallel8','0','-8',str(media),'+autostart-handle-tde']
 if a.rr:
  a.rr=a.rr.resolve();assert a.rr.stat().st_size==65536
  extra+=['-cartrr',str(a.rr),'+rrbioswrite']
 v=HiddenViceBinary(a.vice,out/'vice.log',extra_cli=extra)
 r=dict(status='running',scope=__doc__,image=str(image),image_sha256=sha(image),manifest_sha256=sha(mp),script_sha256=sha(__file__),
  scenario=a.scenario,initial_policy=old_policy,requested_policy=new_policy,history=history,drive_type=1542,device=8,
  cartridge=str(a.rr) if a.rr else None,cartridge_sha256=sha(a.rr) if a.rr else None,game_ram_writes=False,game_register_writes=False,
  pal_cpu_hz=985248,emulated_cpu_clocks=True,host_warp_timing_used=False,events=[],inputs=[],resources={},checks={})
 def save():(out/'result.json').write_text(json.dumps(r,indent=2)+'\n')
 def capture(label,pixels=False):
  regs=v.registers();clk=take_clock(v,out/(label+'.vsf'));ram=v.memory(0,65535,'ram')
  row=dict(label=label,pc=regs['PC'],clock=clk,registers=regs,backend_mode=ram[b['loaderMode']],backend_raw_hex=ram[b['BackendLoadRaw']:b['BackendLoadRaw']+3].hex(),iec_dd00=v.memory(0xdd00,0xdd00,'io')[0],init_available=ram[f['InitAvailable']],scores_loaded=ram[f['ScoresLoaded']],rr_load_save_hooks=ram[0x330:0x334].hex())
  if r['events']:row.update(cycles=clk-r['events'][-1]['clock'],pal_seconds=(clk-r['events'][-1]['clock'])/985248)
  if pixels:v.screenshot(out/(label+'.png'))
  r['events'].append(row);save();print(label,hex(regs['PC']),row.get('pal_seconds'),flush=True);return ram,row
 def point(pc,label,pixels=False):v.resume_until(pc,180);return capture(label,pixels)
 def keys(tag,names=()):r['inputs'].append(set_keys(v,out,tag,names));save()
 def option(key,tag):keys(tag,[key]);point(f['FrontendRender'],tag+'-accepted');keys(tag+'-release');point(f['FrontendWait'],tag+'-menu')
 def disk_watch():return {name:v.checkpoint(pc,stop=False) for name,pc in [('rom',0xffd5),('raw',b['BackendLoadRaw']),('packed',b['BackendLoadPacked'])]}
 def finish_watch(w):
  hits={name:v.checkpoint_info(cp)['hits'] for name,cp in w.items()}
  for cp in w.values():v.delete_checkpoint(cp)
  return hits
 def dt(first,last):
  ev={e['label']:e for e in r['events']};return (ev[last]['clock']-ev[first]['clock'])/985248
 save()
 try:
  v.__enter__();r['command_line']=v.command_line
  for name in ('TrapDevice8','BusDevice8','Drive8IdleMethod','Drive8RPM','Drive8WobbleFrequency','Drive8WobbleAmplitude','Drive8ParallelCable','Drive8RAM2000','Drive8RAM4000','Drive8RAM6000','Drive8RAM8000','Drive8RAMA000','RRrevision','RRBiosWrite'):
   q=name.encode();reply=v.request(0x51,bytes([len(q)])+q);r['resources'][name]=int.from_bytes(reply[2:2+reply[1]],'little')
  assert all(r['resources'][k]==value for k,value in {'TrapDevice8':0,'BusDevice8':0,'Drive8IdleMethod':0,'Drive8RPM':30000,'Drive8WobbleFrequency':75,'Drive8WobbleAmplitude':200,'Drive8ParallelCable':0,'Drive8RAM2000':0,'Drive8RAM4000':0,'Drive8RAM6000':0,'Drive8RAM8000':0,'Drive8RAMA000':0}.items())
  r['checks']['screenshot_drive_settings_exact']=True
  if a.rr:
   for _ in range(16):v.run_instructions(65535)
   v.screenshot(out/'RR-boot-menu.png');keys('RR-install-fastload-F7',['F7'])
   for _ in range(4):v.run_instructions(16384)
   keys('RR-F7-release')
   ready=bytes([18,5,1,4,25,46])
   for _ in range(128):
    v.run_instructions(16384)
    if ready in v.memory(0x400,0x7e7,'ram'):break
   else:raise RuntimeError('RetroReplay did not reach a READY prompt after released F7')
   ram,_=capture('BASIC',True)
  else:ram,_=point(0xa474,'BASIC')
  hooks=ram[0x330:0x334];r['initial_load_save_hooks']=hooks.hex()
  v.key_buffer(b'LOAD"*",8,1\rRUN\r');ram,_=point(f['FrontendWait'],'cold-menu',True)
  assert ram[f['ScoresLoaded']]==0 and ram[0x65f2:0x65ff]==bytes(13)
  r['checks']['cold_menu_defaults_and_scores_deferred']=True
  if old_policy:option('8','initial-select-KERNAL')
  expected_scores=read_disk(image.read_bytes())['1F'];before_options=v.memory(0x65f2,0x65fe,'ram')
  if history:
   keys('preview-E',['E']);point(f['PreviewEnding'],'history-E-accepted');keys('preview-E-release')
   ram,_=point(0x73f9,'history-original-ending-entry',True);exact=comparison('ending',ram,pinned);assert exact['matches_candidate_expected'];r['history_ending_resource']=exact
   point(0x83ab,'history-original-ending-final');watch=disk_watch();keys('history-ending-Space-held',['SPACE'])
   point(0x83b5,'history-cached-return');point(0xc003,'history-menu-reentry');point(f['WaitRelease'],'history-held-release-wait')
   started=v.checkpoint(f['FrontendStartGame'],stop=False)
   for _ in range(4):v.run_instructions(65535)
   assert v.checkpoint_info(started)['hits']==0;v.delete_checkpoint(started);r['history_return_disk_calls']=finish_watch(watch);assert not any(r['history_return_disk_calls'].values())
   ram,_=capture('history-held-Space-blocked',True);assert ram[0x65f2:0x65ff]==before_options and ram[0x670d:0x6800]==expected_scores and ram[b['GameBootDevice']]==8
   keys('history-ending-Space-release');point(f['FrontendWait'],'history-menu-released');option('8','history-change-policy')
   r['checks']['actual_ending_cached_return_preserves_state_and_requires_fresh_start']=True
  options=v.memory(0x65f2,0x65fe,'ram');assert options[11]==new_policy and options[12]==0
  keys('press-Return',['RETURN']);point(f['FrontendStartGame'],'Return-accepted');keys('release-Return')
  phases=[(f,'StartGameAction','start-loading'),(f,'EnsureHighscores','score-request'),(b,'BackendLoadRaw','score-raw-entry'),(f,'ScoresLoadedNow','scores-read'),(f,'EnsureLoader','loader-request')]
  for table,key,label in phases:point(table[key],label)
  if history:
   point(f['ReloadWarmBootstrap'],'warm-bootstrap-request');point(b['BackendLoadRaw'],'warm-bootstrap-raw-entry');point(f['FrontendWarmActual'],'warm-bootstrap-restored');point(f['StartGameAction'],'warm-start-action');point(f['EnsureLoader'],'warm-loader-request')
  point(b['InitLoader'],'init-entry');point(b['ReleaseBus'],'bus-release-entry')
  waited=v.checkpoint(b['BusWaitRound'],stop=False);point(b['BusReleased'],'bus-release-done');r['poll_round_entries']=v.checkpoint_info(waited)['hits'];v.delete_checkpoint(waited)
  expected_flag=2 if a.scenario=='auto-kernal' else 1
  bus=next(e for e in r['events'] if e['label']=='bus-release-entry');assert bus['init_available']==expected_flag
  if expected_flag==1:assert not r['poll_round_entries'] and dt('bus-release-entry','bus-release-done')<.001
  else:assert r['poll_round_entries']>0
  r['checks']['init_policy_skips_only_unnecessary_poll_and_preserves_native_reinstall_poll']=True
  point(b['DetectVideo'],'video-detect')
  if not new_policy:point(b['install'],'native-install')
  point(b['SetMode'],'mode-selected');ram,_=point(f['LoadBaselineLow'],'low-request');assert ram[b['loaderMode']]==(0 if new_policy else 255)
  r['checks']['actual_requested_backend_selected']=True
  for table,key,label in [(b,'BackendLoadRaw','low-raw-entry'),(f,'MenuBufferDone','low-read'),(f,'MenuMemDepack','low-depack-entry'),(f,'FrontendBaselineRestored','low-depack-done'),(f,'ApplyOptions','options-entry'),(f,'FE_ShowIntro','options-done'),(b,'BackendLoadPacked','intro-packed-entry')]:point(table[key],label)
  ram,_=point(0xa28c,'original-intro-entry',True);exact=comparison('intro',ram,pinned);assert exact['matches_candidate_expected'];r['intro_resource']=exact
  assert ram[0x65f2:0x65ff]==options and ram[0x670d:0x6800]==expected_scores
  r['checks']['original_intro_options_and_scores_exact']=True
  for pc,label in [(0xc219,'intro-copy-done'),(0xc2f4,'intro-display-configured'),(0xc220,'intro-data-setup-done'),(0xc223,'intro-original-delay-done'),(0xc226,'intro-frame-animation-done'),(0xc229,'intro-glyph-drawing-done'),(0xc22c,'intro-IRQ-installed'),(0xc22f,'intro-first-logo-motion-done'),(0xc232,'intro-second-logo-motion-done'),(0xc77a,'original-intro-input')]:point(pc,label,label in ('intro-glyph-drawing-done','original-intro-input'))
  keys('intro-Space',['SPACE']);point(0xc77d,'intro-exit-accepted');keys('intro-Space-release');point(0x64c7,'original-intro-return')
  ram,_=point(0x899,'original-game-entry',True);exact=comparison('game-core-high',ram,pinned);assert exact['matches_candidate_expected'];r['high_core_resource']=exact
  point(0x6d1d,'original-title-options',True);keys('title-F1',['F1']);point(0x8f0,'original-title-start');keys('title-F1-release')
  ram,_=point(0x923,'original-level01-loaded',True);assert ram[0x200]==0
  exact=[comparison('level01-'+part,ram,pinned) for part in ('main','companion')];assert all(e['matches_candidate_expected'] for e in exact);r['level01_resources']=exact
  for _ in range(3):point(0xf41,'level01-frame-'+str(_));v.run_instructions(65535)
  ram,_=capture('ordinary-level01-gameplay',True);assert ram[0x200]==0
  r['checks']['fresh_intro_exit_original_title_and_level01_exact']=True
  assert all(e['rr_load_save_hooks']==hooks.hex() for e in r['events']);r['checks']['load_save_hooks_preserved']=True
  r['checks']['settings_and_scores_preserved_into_intro']=True
  r['start_to_intro_entry_pal_seconds']=dt('start-loading','original-intro-entry');r['start_to_logo_pal_seconds']=dt('start-loading','intro-glyph-drawing-done');r['start_to_intro_input_pal_seconds']=dt('start-loading','original-intro-input');r['bus_wait_pal_seconds']=dt('bus-release-entry','bus-release-done')
  r['status']='pass'
 except BaseException as e:
  r.update(status='fail',error=repr(e))
  try:capture('failure',True)
  except BaseException:pass
 finally:
  r['closure']=v.close();r['source_unchanged']=sha(image)==m['disk_sha256'];r['private_media_unchanged']=sha(media)==m['disk_sha256'];r['cartridge_unchanged']=not a.rr or sha(a.rr)==r['cartridge_sha256']
  r['checks']['input_files_unchanged']=r['source_unchanged'] and r['private_media_unchanged'] and r['cartridge_unchanged'];r['checks']['owned_process_closed_normally']=r['closure']['process_closed'] and not r['closure']['kill_used']
  if r['status']=='pass' and not all(r['checks'].values()):r['status']='fail'
  save()
 print(json.dumps({k:v for k,v in r.items() if k not in ('events','inputs','command_line','resources')},indent=2))
 if r['status']!='pass':raise SystemExit(1)
if __name__=='__main__':main()
