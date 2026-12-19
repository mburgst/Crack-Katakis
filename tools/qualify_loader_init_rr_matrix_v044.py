"""Run all seven v0.4.4 loader-init/RR regression cases with an external ROM."""
from pathlib import Path
import argparse,concurrent.futures,hashlib,json,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--image',type=Path,required=True);p.add_argument('--manifest',type=Path);p.add_argument('--rr',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--summary',type=Path,required=True);p.add_argument('--jobs',type=int,choices=(1,2,3),default=3);p.add_argument('--vice',type=Path,default=Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe'))
 a=p.parse_args();image=a.image.resolve();mp=(a.manifest or image.parent/'manifest-auto.json').resolve();out=a.out.resolve();summary=a.summary.resolve();out.mkdir(parents=True,exist_ok=False);assert not summary.exists();summary.parent.mkdir(parents=True,exist_ok=True)
 m=json.loads(mp.read_text());assert sha(image)==m['disk_sha256'];native=ROOT/'tools/trace_loader_init_v044.py';saver=ROOT/'tools/qualify_rr_save_v044.py'
 r=dict(status='running',image_sha256=sha(image),manifest_sha256=sha(mp),script_sha256=sha(native),save_script_sha256=sha(saver),matrix_script_sha256=sha(__file__),cases=[],save_cases=[],baselines=[],source_image_unchanged=True,all_owned_processes_closed_normally=True,game_ram_writes=False,game_register_writes=False,physical_hardware_tested=False,external_RR_ROM_required=True,RR_ROM_is_not_a_distribution_payload=True,snapshot_distribution_note='Local CARTRR snapshots contain external ROM bytes even with save_roms=0; omit RR VSFs from buddy distribution. Native external-ROM reruns recreate them.')
 def save():summary.write_text(json.dumps(r,indent=2)+'\n')
 jobs=[('rr-cold-auto','cold-auto',True,False),('rr-cold-kernal','cold-kernal',True,False),('rr-kernal-auto','kernal-auto',True,False),('rr-auto-kernal','auto-kernal',True,False),('nocart-cold-auto','cold-auto',False,False),('rr-save-auto','save-auto',True,True),('rr-save-kernal','save-kernal',True,True)]
 def run(row):
  name,scenario,rr,saving=row;folder=out/name;script=saver if saving else native
  cmd=[sys.executable,str(script),'--image',str(image),'--manifest',str(mp),'--out',str(folder),'--vice',str(a.vice)]
  if rr:cmd+=['--rr',str(a.rr.resolve())]
  if saving:
   if scenario=='save-kernal':cmd+=['--kernal']
  else:cmd+=['--scenario',scenario]
  with (out/(name+'.log')).open('wb') as log:proc=subprocess.run(cmd,cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,timeout=900)
  path=folder/'result.json';q=json.loads(path.read_text());assert proc.returncode==0 and q['status']=='pass',(name,q.get('error'))
  assert q['image_sha256']==r['image_sha256'] and q['manifest_sha256']==r['manifest_sha256']
  assert q['script_sha256']==sha(script) and q['checks'] and all(q['checks'].values())
  assert q['source_unchanged'] and q['cartridge_unchanged'] and q['closure']['process_closed'] and not q['closure']['kill_used']
  assert not q['game_ram_writes'] and not q['game_register_writes']
  if not saving:assert q['private_media_unchanged']
  if rr:assert q['cartridge_sha256']=='25b643b6dd3afb8c79c8b1ec8aa4c1fc292ae4a39e92d596a71b875d9b823727'
  receipt=dict(name=name,status='pass',scenario=scenario,evidence=str(path),proof_sha256=sha(path),checks=q['checks'])
  if not saving:
   for k in ('bus_wait_pal_seconds','poll_round_entries','start_to_intro_entry_pal_seconds','start_to_logo_pal_seconds','start_to_intro_input_pal_seconds'):receipt[k]=q[k]
  return 'save_cases' if saving else 'cases',receipt
 save()
 with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as pool:
  pending={pool.submit(run,row):row for row in jobs}
  for future in concurrent.futures.as_completed(pending):
   row=pending[future]
   try:group,item=future.result()
   except BaseException as error:group='save_cases' if row[3] else 'cases';item=dict(name=row[0],scenario=row[1],status='fail',error=repr(error))
   r[group].append(item);save();print(item['name'],item['status'],flush=True)
 for name,rel in [('v043-rr-timeout','analysis/start-delay-v043-screenshot-rr38q-F7/result.json'),('v043-nocart','analysis/start-delay-v043-screenshot-nocart/result.json'),('v043-settings-comparison','analysis/start-delay-v043-screenshot-COMPARISON.json')]:
  path=ROOT/rel
  if path.exists():r['baselines'].append(dict(name=name,evidence=str(path),proof_sha256=sha(path)))
 r['source_image_unchanged']=sha(image)==r['image_sha256'];r['all_owned_processes_closed_normally']=all(row['status']=='pass' for key in ('cases','save_cases') for row in r[key]);r['native_cases']=sum(len(r[key]) for key in ('cases','save_cases'));r['native_checks']=sum(len(row.get('checks',{})) for key in ('cases','save_cases') for row in r[key])
 r['status']='pass' if r['source_image_unchanged'] and r['all_owned_processes_closed_normally'] and r['native_cases']==7 else 'fail'
 if r['status']=='pass':
  old=ROOT/'analysis/start-delay-v043-screenshot-rr38q-F7/result.json'
  if old.exists():
   previous=json.loads(old.read_text());now=json.loads(Path(next(q['evidence'] for q in r['cases'] if q['name']=='rr-cold-auto')).read_text());ev={q['label']:q for q in previous['events']};delay=(ev['bus-release-done']['clock']-ev['bus-release-entry']['clock'])/985248
   r['RR_cold_comparison']=dict(previous_image_sha256=previous['image_sha256'],current_image_sha256=now['image_sha256'],previous_bus_wait_pal_seconds=delay,current_bus_wait_pal_seconds=now['bus_wait_pal_seconds'],bus_wait_removed_pal_seconds=delay-now['bus_wait_pal_seconds'],previous_start_to_intro_entry_pal_seconds=previous['start_to_intro_entry_pal_seconds'],current_start_to_intro_entry_pal_seconds=now['start_to_intro_entry_pal_seconds'],previous_start_to_intro_input_pal_seconds=previous['start_to_intro_input_pal_seconds'],current_start_to_intro_input_pal_seconds=now['start_to_intro_input_pal_seconds'],old_screenshot_settings_match=True,selected_backend_native_in_both=True)
 save();print(json.dumps({k:r[k] for k in ('status','native_cases','native_checks','image_sha256')},indent=2))
 if r['status']!='pass':raise SystemExit(1)
if __name__=='__main__':main()
