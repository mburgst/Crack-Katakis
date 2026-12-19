"""Native F3/F5 free play and P2 HUD observation, using controls only.

Unlike stopped CPU fixtures this never edits game RAM or CPU registers. VICE
KEYBOARD-module changes simulate held keys; BASIC LOAD uses keyboard-buffer
input. The source image is copied and never attached directly.
"""
from pathlib import Path
import argparse,hashlib,json,shutil,struct,time
from hidden_vice import HiddenViceBinary
from keyboard_snapshot import set_keys

ROOT=Path(__file__).resolve().parents[1]
VICE=Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--image',type=Path,default=ROOT/'build/game/katakis-auto.d64')
    p.add_argument('--manifest',type=Path,help='Pinned build manifest; defaults beside the input disk.')
    p.add_argument('--folder',type=Path,required=True)
    p.add_argument('--mode',choices=['F3','F5'],default='F3')
    p.add_argument('--frontend',action='store_true',help='Press RETURN in the default all-off frontend.')
    p.add_argument('--device',type=int,default=8)
    p.add_argument('--timeout',type=float,default=45)
    a=p.parse_args();folder=a.folder.resolve();folder.mkdir(parents=True,exist_ok=False)
    source=a.image.resolve();media=folder/'working-copy.d64';shutil.copyfile(source,media)
    manifest_path=a.manifest or source.parent/'manifest-auto.json'
    manifest=json.loads(manifest_path.read_text())if manifest_path.exists()else None
    high_row=next(r for r in manifest['resources']if r['role']=='game-core-high')if manifest else None
    high_path=ROOT/high_row['source']if high_row else ROOT/'build/game/resources/01-game-core-high.prg'
    if manifest:assert manifest['disk_sha256']==sha(source),'Image differs from adjacent frozen manifest'
    front=None
    if a.frontend:
        front=manifest['frontend']if manifest else json.loads((ROOT/'build/frontend/manifest.json').read_text())
        (folder/'frontend-build.json').write_text(json.dumps(front,indent=2)+'\n')
    high=high_path.read_bytes();(folder/'expected-high-core.prg').write_bytes(high)
    if high_row:assert hashlib.sha256(high).hexdigest()==high_row['patched_prg_sha256']
    catalog=json.loads((ROOT/'analysis/resource-extraction/catalog.json').read_text())['resources']
    expected=[]
    for role in ('level01-main','level01-companion'):
        row=next(r for r in catalog if r['role']==role);data=Path(row['output']).read_bytes();expected.append((role,data))
    report=dict(image=str(source),input_sha256=sha(source),working_copy_initial_sha256=sha(media),mode=a.mode,
                frontend_default_all_off=a.frontend,device=a.device,scope='Natural controls; actual first-level load and optional P2 HUD handoff',
                game_memory_writes=False,game_register_writes=False,events=[],inputs=[],status='running')
    if manifest:report.update(frozen_manifest=str(manifest_path),frozen_manifest_sha256=sha(manifest_path),expected_high_core=str(high_path))
    cli=['-drive8type','0','-drive9type','0',f'-drive{a.device}type','1541',f'-drive{a.device}truedrive',
         f'-{a.device}',str(media),'+autostart-handle-tde']
    v=HiddenViceBinary(VICE,folder/'vice.log',extra_cli=cli)
    def save():(folder/'probe.json').write_text(json.dumps(report,indent=2)+'\n')
    def resource(name,value):
        key=name.encode();v.request(0x52,bytes([1,len(key)])+key+b'\4'+struct.pack('<I',value))
    def capture(label):
        ram=v.memory(0,65535,'ram');regs=v.registers();(folder/(label+'.bin')).write_bytes(ram)
        v.screenshot(folder/(label+'.png'));v.snapshot(folder/(label+'.vsf'))
        report['events'].append(dict(label=label,registers=regs,ram_sha256=hashlib.sha256(ram).hexdigest(),
                                    game_mode=ram[0x2ea3],current_player=ram[0x40d2],lives=[ram[0x40d6],ram[0x2905]],
                                    level=ram[0x200],life_hud=list(ram[0xcf76:0xcf78]),trainer_flags=list(ram[0x65f2:0x65ff])))
        save();print(label,hex(regs['PC']),flush=True);return ram,regs
    def until(pc,label):v.resume_until(pc,a.timeout);return capture(label)
    try:
        v.__enter__();resource('Speed',0)
        v.resume_until(0xa474,30);v.key_buffer(f'LOAD"*",{a.device},1\rRUN\r'.encode())
        if front:
            until(front['symbols']['FrontendWait'],'frontend-defaults')
            v.key_buffer(b'\r');report['inputs'].append(dict(type='GETIN keyboard buffer',key='RETURN',purpose='start all-off defaults'))
        until(0xc77a,'intro-wait');resource('JoyPort1Device',37);v.joystick(0,239)
        report['inputs'].append(dict(type='joystick',port=1,value=239))
        # Resident handoff remains valid after disposable boot/menu code moves.
        until(0x64c7,'intro-return');v.joystick(0,255)
        resource('JoyPort1Device',0);resource('JoyPort2Device',0)
        entry,_=until(0x899,'game-entry');start=int.from_bytes(high[:2],'little')
        report['high_core_exact_before_title']=entry[start:start+len(high)-2]==high[2:]
        assert report['high_core_exact_before_title']
        until(0x6d1d,'title');report['inputs'].append(set_keys(v,folder,'mode-down',[a.mode]))
        selected,_=until(0x8f0,'mode-selected');report['inputs'].append(set_keys(v,folder,'mode-up'))
        assert selected[0x2ea3]==(1 if a.mode=='F3' else 0x80) and selected[0x40d2]==0
        loaded,_=until(0x923,'first-level-loaded');comparisons=[]
        for role,data in expected:
            start=int.from_bytes(data[:2],'little');actual=loaded[start:start+len(data)-2]
            comparisons.append(dict(role=role,exact=actual==data[2:],expected_sha256=hashlib.sha256(data[2:]).hexdigest(),actual_sha256=hashlib.sha256(actual).hexdigest()))
        report['first_level_comparisons']=comparisons;assert all(c['exact']for c in comparisons)
        resource('Speed',100)
        if a.mode=='F3':
            handoff,_=until(0x291b,'natural-player2-handoff');assert handoff[0x40d2]==1
            selected,regs=until(0x291e,'player2-life-selector-result');expected_lives=selected[0x2905]
            report['p2_life_selector']=dict(actual_A=regs['A'],expected_lives=expected_lives,correct=regs['A']==expected_lives)
            assert report['p2_life_selector']['correct']
            rendered,_=until(0x2921,'player2-hud-rendered')
            expected_tiles=[0x2f+(expected_lives>=10),0x2f+(expected_lives%10)]
            report['p2_hud_tiles']=dict(actual=list(rendered[0xcf76:0xcf78]),expected=expected_tiles,correct=list(rendered[0xcf76:0xcf78])==expected_tiles)
            assert report['p2_hud_tiles']['correct']
        for sample in range(6):
            v.request(0xaa);time.sleep(.25);capture(f'free-play-{sample:02}')
        report['status']='natural F3 P2 handoff and HUD verified'if a.mode=='F3'else'natural F5 teamwork startup and gameplay sampled'
    except BaseException as error:
        report['error']=repr(error);report['status']='incomplete native multiplayer observation'
        if v.sock:
            try:capture('failure')
            except BaseException as second:report['capture_error']=repr(second)
        raise
    finally:
        report['closure']=v.close();report['source_image_unchanged']=sha(source)==report['input_sha256'];report['working_copy_final_sha256']=sha(media);save()

if __name__=='__main__':main()
