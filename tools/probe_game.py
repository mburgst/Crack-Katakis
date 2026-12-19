"""Observe a built integration candidate through native controls and first load."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import struct
import time
from hidden_vice import HiddenViceBinary
from keyboard_snapshot import set_keys
from build_loader_probe import symbols

ROOT=Path(__file__).resolve().parents[1]
VICE=Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image',type=Path,default=ROOT/'build/game/katakis-auto.d64')
    parser.add_argument('--folder',type=Path,required=True)
    parser.add_argument('--device',type=int,default=8)
    parser.add_argument('--passive',type=int)
    parser.add_argument('--mode',choices=['F1','F3','F5'],default='F1')
    parser.add_argument('--settings',default='',help='Frontend digit keys before Return; e.g. 1234.')
    parser.add_argument('--hotkeys',action='store_true',help='Verify F5 and natural first-boss F3, with master and immunity selected.')
    args=parser.parse_args();folder=args.folder.resolve();folder.mkdir(parents=True,exist_ok=False)
    media=folder/'working-copy.d64';shutil.copyfile(args.image,media)
    report=dict(image=str(args.image.resolve()),image_sha256=sha(args.image),device=args.device,
                passive_device=args.passive,mode=args.mode,status='running',events=[],inputs=[],
                game_memory_writes=False,game_register_writes=False,
                scope='Actual BASIC LOAD, natural original-intro fire and title F-key, native first-level load/gameplay')
    cli=['-drive8type','0','-drive9type','0','-drive10type','0','-drive11type','0',
         f'-drive{args.device}type','1541',f'-drive{args.device}truedrive',
         f'-{args.device}',str(media),'+autostart-handle-tde']
    if args.passive:cli += [f'-drive{args.passive}type','1541',f'-drive{args.passive}truedrive']
    v=HiddenViceBinary(VICE,folder/'vice.log',extra_cli=cli)
    def save():(folder/'probe.json').write_text(json.dumps(report,indent=2)+'\n')
    def resource(name,value):
        key=name.encode();v.request(0x52,bytes([1,len(key)])+key+b'\4'+struct.pack('<I',value))
    def capture(label):
        ram=v.memory(0,65535,'ram');regs=v.registers()
        (folder/(label+'.bin')).write_bytes(ram);v.snapshot(folder/(label+'.vsf'));v.screenshot(folder/(label+'.png'))
        report['events'].append(dict(label=label,registers=regs,ram_sha256=hashlib.sha256(ram).hexdigest()))
        save();print(label,hex(regs['PC']),flush=True);return ram
    def until(address,label,timeout=90):v.resume_until(address,timeout);return capture(label)
    try:
        v.__enter__()
        v.resume_until(0xa474,30)
        v.key_buffer(f'LOAD"*",{args.device},1\rRUN\r'.encode())
        manifest=json.loads((args.image.parent/'manifest-auto.json').read_text())
        frontend=manifest['frontend']['symbols']
        until(frontend['FrontendWait'],'frontend')
        for index,key in enumerate(args.settings):
            report['inputs'].append(set_keys(v,folder,f'option-{index}',[key]))
            until(frontend['FrontendRender'],f'option-{index}-changed')
            report['inputs'].append(set_keys(v,folder,f'option-{index}-release'))
            v.request(0xaa);time.sleep(.04);v.registers()
            until(frontend['FrontendWait'],f'option-{index}-ready')
        report['inputs'].append(set_keys(v,folder,'start-frontend',['RETURN']))
        until(frontend['FrontendStartGame'],'frontend-start')
        report['inputs'].append(set_keys(v,folder,'start-frontend-release'))
        if args.settings.count('9')%2:
            until(0x64c7,'intro-skipped')
        else:
            until(0xc77a,'intro-wait')
            resource('JoyPort1Device',37);v.joystick(0,239)
            report['inputs'].append(dict(port=1,action='fire',value=239))
            until(0x64c7,'intro-return')
            v.joystick(0,255)
            resource('JoyPort1Device',0)
            report['inputs'].append(dict(port=1,action='release',value=255,device_disabled_for_keyboard=True))
        entry=until(0x899,'game-entry')
        manifest=json.loads((args.image.parent/'manifest-auto.json').read_text())
        high=(ROOT/next(r['source'] for r in manifest['resources'] if r['role']=='game-core-high')).read_bytes()
        start=int.from_bytes(high[:2],'little')
        report['high_core_exact_before_title']=entry[start:start+len(high)-2]==high[2:]
        assert report['high_core_exact_before_title'],'High core differs before its first instruction'
        until(0x6d1d,'title')
        report['inputs'].append(set_keys(v,folder,'choose-mode',[args.mode]))
        until(0x8f0,'mode-selected')
        report['inputs'].append(set_keys(v,folder,'release-mode'))
        ram=until(0x923,'level01-loaded')
        catalog=json.loads((ROOT/'analysis/resource-extraction/catalog.json').read_text())['resources']
        comparisons=[]
        first_level=ram[0x200]+1
        report['first_level']=first_level
        for role in (f'level{first_level:02}-main',f'level{first_level:02}-companion'):
            row=next(r for r in catalog if r['role']==role);prg=Path(row['output']).read_bytes()
            start=int.from_bytes(prg[:2],'little');actual=ram[start:start+len(prg)-2]
            comparisons.append(dict(role=role,exact=actual==prg[2:],expected_sha256=hashlib.sha256(prg[2:]).hexdigest(),actual_sha256=hashlib.sha256(actual).hexdigest()))
        report['first_level_resource_comparisons']=comparisons
        assert all(x['exact'] for x in comparisons)
        if args.hotkeys:
            trainer=symbols(ROOT/'build/trainers/runtime.sym')
            assert ram[0x65f2] and ram[0x3499]==0x60,'Select master and collision immunity'
            for frame in range(2000):
                v.resume_until(0xf41,30);state=v.memory(0,65535,'ram')
                targets=[x for x in range(15) if 0<state[0x56e+x]<128 and not 0x6f<=state[0xaf+x]<=0x71]
                if state[0x1319]==0x80 and targets:break
            else:raise AssertionError('No live enemies reached')
            report['inputs'].append(set_keys(v,folder,'F5-down',['F5']))
            before=until(trainer['NukeEnemies'],'F5-entered')
            expected=bytearray(before);changed=[]
            for x in range(15):
                if 0<before[0x56e+x]<128 and not 0x6f<=before[0xaf+x]<=0x71:
                    for address,value in ((0x56e,0x80),(0xbe,7),(0xaf,0x5e),(0x66d,2)):
                        expected[address+x]=value
                    changed.append(x)
            after=until(trainer['TrainerDone'],'F5-completed')
            assert after==expected,'Native F5 changed unexpected RAM'
            report['native_F5']=dict(exact=True,enemy_slots=changed,other_ram_unchanged=True)
            report['inputs'].append(set_keys(v,folder,'F5-release'))
            until(0xf41,'F5-next-field')
            until(0x5a83,'natural-first-boss',120)
            assert v.memory(0x24c,0x24c,'ram')[0]!=0,'Boss script did not activate'
            report['inputs'].append(set_keys(v,folder,'F3-down',['F3']))
            before=until(trainer['DefeatBoss'],'F3-entered')
            assert before[0x24c] and before[0x249]==0
            expected=bytearray(before);expected[0x249]=1
            after=until(trainer['TrainerDone'],'F3-completed')
            assert after==expected,'Native F3 changed unexpected RAM'
            report['native_F3']=dict(exact=True,natural_boss_active=True,other_ram_unchanged=True)
            report['inputs'].append(set_keys(v,folder,'F3-release'))
            until(0x5f0b,'boss-original-completion',120)
            until(0xb2a,'boss-next-level-loaded',120)
            report['native_F3']['original_victory_and_next_level']=True
        for index in range(6):
            v.request(0xaa);time.sleep(1);capture(f'play-{index:02}')
        report['status']='first-level resources exact; native gameplay sampled'
    except Exception as error:
        report['error']=repr(error);report['status']='failed before complete first-level qualification'
        if v.sock:
            try:capture('failure')
            except Exception as second:report['capture_error']=repr(second)
        raise
    finally:
        report['closure']=v.close();report['input_image_unchanged']=sha(args.image)==report['image_sha256']
        report['working_copy_sha256_after']=sha(media);save()


if __name__=='__main__':main()
