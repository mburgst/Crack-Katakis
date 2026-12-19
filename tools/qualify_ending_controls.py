"""Actual-control ending exits, cached return, held-input safety and restart.

No C64 RAM/CPU fixtures. D64 cases seed only a valid private score file before
boot; the 1581 case keeps its clean exact-file D81 for distribution. The PAL8
Space case reaches the ending through selected level12 and the actual trainer
F1/original completion; remaining cases use the original E preview.
"""
from pathlib import Path
import argparse,concurrent.futures,hashlib,json,struct,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from hidden_vice import HiddenViceBinary
from vice_binary import ViceBinary
from keyboard_snapshot import set_keys
from backend_contract import BackendContract
from qualify_intro_controls import cia1_latches
from qualify_menu_features import replace_file,expected_score_lines
from qualify_combined_loader import read_disk
import qualify_levels
from qualify_levels import prepared_inputs,prepare_media,comparison
from run_buddy_tests import screenshot_png_stdlib
from vice_location import locate_vice
ROOT=Path(__file__).resolve().parents[1]
ViceBinary.screenshot=screenshot_png_stdlib
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dump(p,r):Path(p).write_text(json.dumps(r,indent=2)+'\n')

def run_case(a,m,mraw,pinned):
    out=a.folder.resolve();out.mkdir(parents=True,exist_ok=False)
    image=a.image.resolve();f=m['frontend']['symbols'];b=m['backend']['symbols'];contract=BackendContract(m)
    media,receipt=prepare_media(image,out,m,a.drive_type)
    clean_media_hash=sha(media);original_hi=read_disk(image.read_bytes())['1F'];expected_hi=original_hi
    if a.drive_type!=1581:
        seed=bytearray(original_hi);seed[6:16]=bytes(x&63 if 65<=x<=90 else x for x in b'END TEST  ')
        for i in range(10):seed[2+i*24+15:2+i*24+21]=b'999999'
        expected_hi=bytes(seed);media.write_bytes(replace_file(media.read_bytes(),'1F',expected_hi))
    initial=sha(media)
    r=dict(status='running',case=a.name,route=a.route,control=a.control,machine=a.machine,device=a.device,
        passive_device=a.passive,drive_type=a.drive_type,kernal=a.kernal,image=str(image),image_sha256=m['disk_sha256'],
        source_sha256=m['disk_sha256'],manifest_sha256=hashlib.sha256(mraw).hexdigest(),media=receipt,
        clean_media_sha256=clean_media_hash,private_media_initial_sha256=initial,valid_score_fixture_seeded=a.drive_type!=1581,
        script_sha256=sha(__file__),game_ram_writes=False,game_register_writes=False,
        scope=__doc__,events=[],inputs=[],checks={},negative_inputs=[])
    cli=['-drive8type','0','-drive9type','0','-drive10type','0','-drive11type','0',f'-drive{a.device}type',str(a.drive_type),
        f'-drive{a.device}truedrive',f'-{a.device}',str(media),'+autostart-handle-tde']
    if a.passive:cli += [f'-drive{a.passive}type','1541',f'-drive{a.passive}truedrive']
    v=HiddenViceBinary(a.vice,out/'vice.log',machine=a.machine,extra_cli=cli)
    def save():dump(out/'result.json',r)
    def resource(n,x):
        q=n.encode();v.request(0x52,bytes([1,len(q)])+q+b'\4'+struct.pack('<I',x))
    def capture(label):
        ram=v.memory(0,65535,'ram');regs=v.registers();v.snapshot(out/(label+'.vsf'));v.screenshot(out/(label+'.png'))
        (out/(label+'.bin')).write_bytes(ram)
        ports={n:v.memory(at,at,'io')[0] for n,at in [('dc00',0xdc00),('dc01',0xdc01),('dc02',0xdc02),('dc03',0xdc03),
            ('d011',0xd011),('d018',0xd018),('dd00',0xdd00)]}
        ports['cia1_latches']=cia1_latches(out/(label+'.vsf'))
        r['events'].append(dict(label=label,registers=regs,io=ports,ram_sha256=hashlib.sha256(ram).hexdigest()));save()
        return ram,regs,ports
    def until(pc,label=None,timeout=180):
        v.resume_until(pc,timeout)
        return capture(label) if label else None
    def keys(tag,values=()):r['inputs'].append(set_keys(v,out,tag,values));save()
    def option(key,index):
        keys('option-'+str(index),[key]);until(f['FrontendRender']);keys('option-release-'+str(index));until(f['FrontendWait'])
    def watch_disk():return {n:v.checkpoint(at,stop=False,operation=4) for n,at in
        [('kernal-load',0xffd5),('backend-raw',b['BackendLoadRaw']),('backend-packed',b['BackendLoadPacked'])]}
    def finish_watch(w):
        hits={n:v.checkpoint_info(i)['hits'] for n,i in w.items()}
        for i in w.values():v.delete_checkpoint(i)
        return hits
    def no_exit(label,count,exit_point):
        for _ in range(count):
            v.run_instructions(65535)
            assert v.checkpoint_info(exit_point)['hits']==0,(label,'Unexpected ending exit')
        until(0x83ab)
        r['negative_inputs'].append(dict(name=label,native_instructions=count*65535,minimum_cpu_cycles=count*131070,no_exit=True));save()
    save()
    try:
        v.__enter__()
        for n in ('JoyPort1Device','JoyPort2Device'):resource(n,0)
        until(0xa474);v.key_buffer(f'LOAD"*",{a.device},1\rRUN\r'.encode())
        until(f['FrontendWait'],'trainer-defaults')
        for i,key in enumerate('1S9'+('8' if a.kernal else '')):option(key,i)
        if a.route=='level12':
            for i in range(11):option('7',10+i)
        before,_,_=capture('selected-settings-before-ending')
        assert before[0x65f2] and before[0x65fb]&1 and before[0x65fe]
        options=before[0x65f2:0x65ff]
        if a.route=='level12':
            keys('game-start',['RETURN']);until(f['FrontendStartGame']);keys('game-start-release')
            until(0x64c7);until(0x899,'selected-level12-game-entry');until(0x6d1d)
            keys('level12-title-F1',['F1']);until(0x8f0);keys('level12-title-F1-release')
            state,_,_=until(0x923,'actual-level12-loaded');assert state[0x200]==11
            exact=[comparison('level12-'+p,state,pinned) for p in ('main','companion')]
            assert all(x['matches_candidate_expected'] for x in exact);r['level12_resources']=exact
            for _ in range(1500):
                until(0xf41);state=v.memory(0,65535,'ram')
                if state[0x1319]==0x80 and not state[0x236] and not state[0x232] and not state[0xbf0]:break
            else:raise AssertionError('Selected level12 never became active')
            keys('level12-real-F1',['F1']);until(m['trainer']['symbols']['SkipLevel']);keys('level12-real-F1-release')
            until(0x5f0b,'original-level12-completion');until(0xab9,'actual-game-ending-loaded')
            r['checks']['actual_selected_level12_and_original_completion']=True
        else:
            keys('preview-E',['E']);until(f['PreviewEnding']);keys('preview-E-release')
        state,_,entry_ports=until(0x73f9,'original-ending-entry')
        exact=comparison('ending',state,pinned);assert exact['matches_candidate_expected'];r['ending_resource']=exact
        r['backend_runtime']=contract.check(state,'kernal' if a.kernal else 'fast',a.device)
        # F1 records the real trainer use in SessionCheated ($65fa). All user
        # settings remain exact; the cached return must preserve that real
        # ending-entry cheat state too, rather than the pre-game value.
        ending_options=state[0x65f2:0x65ff]
        assert all(ending_options[i]==options[i] for i in range(13) if i!=8)
        assert ending_options[8]==(0x10 if a.route=='level12' else options[8])
        r['settings_preservation']=dict(selected_before_game_hex=options.hex(),ending_entry_hex=ending_options.hex(),
            dynamic_field='SessionCheated $65fa: actual trainer F1 records $10 on the level12 route')
        options=ending_options
        score_before=state[0x670d:0x6800];loaded_before=state[f['ScoresLoaded']]
        r['checks']['ending_route_resource_and_backend_exact']=True
        state,_,ports=until(0x83ab,'original-final-ending-wait')
        assert state[0x83ab:0x83b0]==bytes.fromhex('20e783eaea') and state[0x83e7:0x83f0]==bytes.fromhex('ad00dc2d01dc291060')
        # Original game input leaves PRB's output latch at $ff, whereas E
        # preview leaves it at $00. DDRB=0 makes both ordinary input states.
        # Compare this route's actual latches, without imposing preview's PRB.
        assert ports['cia1_latches']==entry_ports['cia1_latches']
        assert all(ports['cia1_latches'][k]==value for k,value in dict(pra=0x7f,ddra=255,ddrb=0).items())
        r['checks']['minimal_helper_and_actual_cia_state_exact']=True
        exit_point=v.checkpoint(0x83b2,stop=False,operation=4)
        no_exit('neutral',8,exit_point)
        for key in ('1','N'):
            keys('negative-'+key,[key]);no_exit('non-Space '+key,2,exit_point);keys('negative-release-'+key)
        for port in (0,1):
            resource('JoyPort'+str(port+1)+'Device',37);v.joystick(port,254)
            r['inputs'].append(dict(port=port+1,action='direction-only up',value=254));no_exit('port'+str(port+1)+' direction',2,exit_point)
            v.joystick(port,255);resource('JoyPort'+str(port+1)+'Device',0)
        until(0x83ab);state,pre,latches=capture('negative-inputs-complete')
        assert latches['cia1_latches']==ports['cia1_latches']
        screen=(3-(latches['dd00']&3))*0x4000+((latches['d018']>>4)&15)*0x400
        def char(x):
            x&=127;return chr(x+64) if x<32 else chr(x) if x<96 else '.'
        text=''.join(char(x) for x in state[screen:screen+1000])
        assert 'THE EVENTS IN THIS MOTION PICTURE' in text and 'ON SELECTED COMPUTERS' in text
        r['checks']['original_final_screen_visible_and_negative_inputs_rejected']=True
        disk_watch=watch_disk()
        if a.control=='space':keys('positive-Space-held',['SPACE'])
        else:
            port=0 if a.control=='port1' else 1
            resource('JoyPort'+str(port+1)+'Device',37);v.joystick(port,239)
            r['inputs'].append(dict(port=port+1,action='fire held',value=239))
        _,post,held=until(0x83ae,'accepted-held-control-poll')
        assert post['A']&16==0 and all(post[k]==pre[k] for k in ('X','Y','SP','01'))
        assert post['FL']&0x7d==pre['FL']&0x7d and held['cia1_latches']==ports['cia1_latches']
        r['checks']['held_control_accepted_with_cpu_and_cia_latches_preserved']=True
        until(0x83b5,'cached-return-helper');until(0xc003,'cached-menu-restored')
        hits=finish_watch(disk_watch);assert not any(hits.values());r['ending_return_disk_call_counts']=hits
        assert v.checkpoint_info(exit_point)['hits']==1
        r['checks']['cached_menu_return_uses_zero_disk_calls']=True
        actions={n:v.checkpoint(f[n],stop=False,operation=4) for n in ('FrontendStartGame','PreviewEnding','ShowScores','ResetScores')}
        flag_watch=v.checkpoint(0x65f2,0x65fe,stop=False,operation=2)
        until(f['WaitRelease'],'menu-drawn-control-still-held')
        for _ in range(4):v.run_instructions(65535)
        state,_,_=capture('held-control-menu-safety')
        action_hits=finish_watch(actions);flag_hits=v.checkpoint_info(flag_watch)['hits'];v.delete_checkpoint(flag_watch)
        assert not any(action_hits.values()) and flag_hits==0,(action_hits,flag_hits)
        assert state[0x65f2:0x65ff]==options and state[0x670d:0x6800]==score_before and state[f['GameBootDevice']]==a.device
        assert state[f['ScoresLoaded']]==loaded_before
        r['held_menu_safety']=dict(action_hits=action_hits,option_writes=flag_hits,selected_input_still_held=True)
        r['checks']['held_input_does_not_trigger_menu_actions_or_modify_state']=True
        keys('ending-input-key-release')
        for port in (0,1):v.joystick(port,255);resource('JoyPort'+str(port+1)+'Device',0)
        state,_,_=until(f['FrontendWait'],'released-normal-menu')
        assert state[0x65f2:0x65ff]==options and state[0x670d:0x6800]==score_before
        r['checks']['released_input_returns_to_normal_menu']=True
        view_watch=watch_disk();keys('view-current-V',['V']);until(f['ScoreWait']);keys('view-current-V-release');until(f['FE_ReturnWait'])
        v.run_instructions(40000);state,_,_=capture('current-persistent-highscores')
        view_hits=finish_watch(view_watch);r['post_ending_view_disk_call_counts']=view_hits
        assert view_hits['backend-raw']==int(not loaded_before) and view_hits['backend-packed']==0
        assert state[0x670d:0x6800]==expected_hi and state[f['ScoresLoaded']]==1
        assert all(state[0x400+(i+3)*40:0x400+(i+3)*40+len(line)]==line for i,line in enumerate(expected_score_lines(expected_hi[2:])))
        r['checks']['view_displays_current_persistent_scores']=True
        keys('view-return',['RETURN']);until(f['FrontendRender']);keys('view-return-release');until(f['FrontendWait'])
        option('1',99)
        keys('restart-master-off',['RETURN']);until(f['FrontendStartGame']);keys('restart-master-off-release')
        until(0x64c7);state,_,_=until(0x899,'restarted-game-entry')
        assert not state[0x65f2] and not state[0x65f7] and not state[0x65fb]
        exact=comparison('game-core-high',state,pinned);assert exact['matches_candidate_expected'];r['restarted_high_core']=exact
        r['checks']['master_off_restart_and_high_core_exact']=True
        until(0x6d1d);keys('restart-title-F1',['F1']);until(0x8f0);keys('restart-title-F1-release')
        state,_,_=until(0x923,'restarted-level01-loaded');assert state[0x200]==0
        exact=[comparison('level01-'+p,state,pinned) for p in ('main','companion')]
        assert all(x['matches_candidate_expected'] for x in exact);r['first_level_resources']=exact
        r['checks']['original_title_F1_and_level01_resources_exact']=True
        for _ in range(3):until(0xf41);v.run_instructions(65535)
        state,_,_=capture('ordinary-level01-gameplay');assert state[0x200]==0
        r['checks']['ordinary_gameplay_continues']=True
        v.delete_checkpoint(exit_point);r['status']='pass'
    except BaseException as error:
        r.update(status='fail',error=repr(error))
        try:
            if v.sock:capture('failure')
        except BaseException:pass
    finally:
        r['closure']=v.close();r['source_image_unchanged']=r['input_image_unchanged']=sha(image)==m['disk_sha256']
        r['private_media_final_sha256']=sha(media)
        r['checks']['private_media_unchanged']=sha(media)==initial
        r['checks']['source_image_unchanged']=r['source_image_unchanged']
        r['checks']['owned_process_closed_normally']=bool(r['closure'].get('process_closed') and not r['closure'].get('kill_used'))
        if r['status']=='pass' and not all(r['checks'].values()):r['status']='fail'
        save()
    return r

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--image',type=Path,required=True);p.add_argument('--manifest',type=Path);p.add_argument('--vice',type=Path)
    p.add_argument('--folder',type=Path);p.add_argument('--out',type=Path);p.add_argument('--matrix',action='store_true')
    p.add_argument('--jobs',type=int,choices=range(1,4),default=2);p.add_argument('--control',choices=['space','port1','port2'],default='space')
    p.add_argument('--route',choices=['preview','level12'],default='preview');p.add_argument('--machine',choices=['pal','ntsc'],default='pal')
    p.add_argument('--device',type=int,choices=range(8,12),default=8);p.add_argument('--passive',type=int,choices=range(8,12))
    p.add_argument('--kernal',action='store_true');p.add_argument('--drive-type',type=int,choices=[1541,1581],default=1541)
    a=p.parse_args();a.image=a.image.resolve();mp=(a.manifest or a.image.parent/'manifest-auto.json').resolve()
    m,mraw,pinned=prepared_inputs(a.image,mp);a.vice=locate_vice(a.vice,ROOT,prompt=False,require_c1541=a.matrix or a.drive_type==1581)
    qualify_levels.C1541=a.vice.with_name('c1541.exe')
    if not a.matrix:
        assert a.folder,'--folder required';a.name=a.control;r=run_case(a,m,mraw,pinned)
        print(json.dumps(dict(status=r['status'],case=a.name,folder=str(a.folder)),indent=2))
        if r['status']!='pass':raise SystemExit(1)
        return
    assert a.out,'--out required';out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    summary=dict(status='running',image_sha256=m['disk_sha256'],manifest_sha256=hashlib.sha256(mraw).hexdigest(),
        cases=[],game_ram_writes=False,game_register_writes=False,physical_hardware_tested=False,scope=__doc__)
    dump(out/'SUMMARY.json',summary);cases=[]
    for name,control,machine,device,passive,kernal,drive,route in [
        ('pal8-space','space','pal',8,None,False,1541,'level12'),('pal8-port1','port1','pal',8,None,False,1541,'preview'),
        ('pal8-port2','port2','pal',8,None,False,1541,'preview'),('ntsc8-space','space','ntsc',8,None,False,1541,'preview'),
        ('ntsc8-port2','port2','ntsc',8,None,False,1541,'preview'),('kernal9-space','space','pal',9,8,True,1541,'preview'),
        ('1581-port2','port2','pal',8,None,False,1581,'preview')]:
        case=argparse.Namespace(**vars(a));case.name=name;case.control=control;case.machine=machine;case.device=device
        case.passive=passive;case.kernal=kernal;case.drive_type=drive;case.route=route;case.folder=out/name;cases.append(case)
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as pool:
        work={pool.submit(run_case,c,m,mraw,pinned):c for c in cases}
        for future in concurrent.futures.as_completed(work):
            case=work[future]
            try:
                r=future.result();proof=case.folder/'result.json';row=dict(name=case.name,status=r['status'],route=case.route,
                    evidence=str(proof),proof_sha256=sha(proof),checks=r['checks'],closure=r['closure'])
            except BaseException as error:row=dict(name=case.name,status='fail',error=repr(error))
            summary['cases'].append(row);dump(out/'SUMMARY.json',summary);print(case.name,row['status'],flush=True)
    summary['source_image_unchanged']=sha(a.image)==m['disk_sha256']
    summary['all_owned_processes_closed_normally']=all(c.get('closure',{}).get('process_closed') and not c.get('closure',{}).get('kill_used') for c in summary['cases'])
    summary['status']='pass' if summary['source_image_unchanged'] and summary['all_owned_processes_closed_normally'] and all(c['status']=='pass' for c in summary['cases']) else 'fail'
    dump(out/'SUMMARY.json',summary);print(json.dumps(dict(status=summary['status'],cases=len(cases),summary=str(out/'SUMMARY.json')),indent=2))
    if summary['status']!='pass':raise SystemExit(1)
if __name__=='__main__':main()
