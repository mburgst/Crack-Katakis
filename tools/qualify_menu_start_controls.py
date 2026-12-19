"""Native main-menu start controls, release guards, dialogs and original intro.

Real BASIC LOAD/RUN and external keyboard/joystick input only. Private D64
score-file fixtures prove V/reset-cancel; the 1581 D81 remains clean. A held
start must wait before any game I/O, then show the original intro after release.
The KERNAL9 Space case exercises E/cached return and KERNAL-to-AUTO warm load.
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
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def dump(path,value):Path(path).write_text(json.dumps(value,indent=2)+'\n')


def run_case(a,m,mraw,pinned):
    out=a.folder.resolve();out.mkdir(parents=True,exist_ok=False)
    image=a.image.resolve();f=m['frontend']['symbols'];b=m['backend']['symbols'];contract=BackendContract(m)
    media,receipt=prepare_media(image,out,m,a.drive_type);clean_hash=sha(media)
    expected_hi=read_disk(image.read_bytes())['1F']
    if a.drive_type!=1581:
        seed=bytearray(expected_hi);seed[6:16]=bytes(x&63 if 65<=x<=90 else x for x in b'MENU TEST ')
        expected_hi=bytes(seed);media.write_bytes(replace_file(media.read_bytes(),'1F',expected_hi))
    initial=sha(media)
    r=dict(status='running',case=a.name,control=a.control,machine=a.machine,device=a.device,passive_device=a.passive,
        drive_type=a.drive_type,kernal=a.kernal,history=a.history,image=str(image),source_sha256=m['disk_sha256'],
        image_sha256=m['disk_sha256'],manifest_sha256=hashlib.sha256(mraw).hexdigest(),script_sha256=sha(__file__),
        media=receipt,clean_media_sha256=clean_hash,private_media_initial_sha256=initial,
        valid_score_fixture_seeded=a.drive_type!=1581,scope=__doc__,game_ram_writes=False,game_register_writes=False,
        events=[],inputs=[],checks={},negative_inputs=[],backend_runtime_checks=[])
    cli=['-drive8type','0','-drive9type','0','-drive10type','0','-drive11type','0',f'-drive{a.device}type',str(a.drive_type),
        f'-drive{a.device}truedrive',f'-{a.device}',str(media),'+autostart-handle-tde']
    if a.passive:cli += [f'-drive{a.passive}type','1541',f'-drive{a.passive}truedrive']
    v=HiddenViceBinary(a.vice,out/'vice.log',machine=a.machine,extra_cli=cli)
    def save():dump(out/'result.json',r)
    def resource(name,value):
        q=name.encode();v.request(0x52,bytes([1,len(q)])+q+b'\4'+struct.pack('<I',value))
    def capture(label):
        state=v.memory(0,65535,'ram');regs=v.registers();v.snapshot(out/(label+'.vsf'));v.screenshot(out/(label+'.png'))
        (out/(label+'.bin')).write_bytes(state)
        io={n:v.memory(at,at,'io')[0] for n,at in [('dc00',0xdc00),('dc01',0xdc01),('dc02',0xdc02),('dc03',0xdc03),
            ('d011',0xd011),('d018',0xd018),('dd00',0xdd00)]}
        io['cia1_latches']=cia1_latches(out/(label+'.vsf'))
        r['events'].append(dict(label=label,registers=regs,io=io,options_hex=state[0x65f2:0x65ff].hex(),
            ram_sha256=hashlib.sha256(state).hexdigest()));save();return state,regs,io
    def until(pc,label=None,timeout=180):
        v.resume_until(pc,timeout);return capture(label) if label else None
    def keys(tag,names=()):r['inputs'].append(set_keys(v,out,tag,names));save()
    def release(tag):
        keys(tag)
        for port in (0,1):v.joystick(port,255);resource('JoyPort'+str(port+1)+'Device',0)
    def hold(control,tag):
        if control in ('return','space'):keys(tag,['RETURN' if control=='return' else 'SPACE'])
        else:
            port=0 if control=='port1' else 1;resource('JoyPort'+str(port+1)+'Device',37);v.joystick(port,239)
            r['inputs'].append(dict(tag=tag,port=port+1,action='fire held',value=239));save()
    def option(key,tag):
        keys(tag,[key]);until(f['FrontendRender']);keys(tag+'-release');until(f['FrontendWait'])
    def watches(items):return {n:v.checkpoint(pc,stop=False,operation=4) for n,pc in items}
    def disk_watch():return watches([('kernal-load',0xffd5),('backend-raw',b['BackendLoadRaw']),('backend-packed',b['BackendLoadPacked'])])
    def counts(w,delete=True):
        hits={n:v.checkpoint_info(i)['hits'] for n,i in w.items()}
        if delete:
            for i in w.values():v.delete_checkpoint(i)
        return hits
    def run_batches(number):
        for _ in range(number):v.run_instructions(65535)
    def menu_return(tag):
        keys(tag,['RETURN']);until(f['FrontendRender']);keys(tag+'-release');until(f['FrontendWait'])
    def dialog_negative(tag,wait):
        control='space' if a.control=='return' else a.control
        exits=watches([('menu-render',f['FrontendRender']),('start',f['FrontendStartGame'])])
        hold(control,tag+'-held');run_batches(2);hits=counts(exits);assert not any(hits.values()),(tag,hits)
        release(tag+'-release');until(wait);r['negative_inputs'].append(dict(name=tag,control=control,no_action=True))
    def no_start(tag,number=2):
        run_batches(number);hits=counts(start_watch,False);assert hits['start']==0,(tag,hits)
        r['negative_inputs'].append(dict(name=tag,native_instructions=number*65535,no_start=True));save()
    save()
    try:
        v.__enter__()
        for name in ('JoyPort1Device','JoyPort2Device'):resource(name,0)
        until(0xa474);v.key_buffer(f'LOAD"*",{a.device},1\rRUN\r'.encode())
        until(f['FrontendRender'],'actual-cold-menu-entry')
        start_watch=watches([('start',f['FrontendStartGame'])]);cold_disk=disk_watch()
        hold(a.control,'held-on-cold-menu-entry');no_start('held control on cold menu entry',4)
        capture('cold-menu-held-control-blocked');assert not any(counts(cold_disk).values())
        release('cold-entry-input-release');state,_,_=until(f['FrontendWait'],'cold-menu-released')
        assert state[0x65f2:0x65ff]==bytes(13) and state[f['GameBootDevice']]==a.device
        r['checks']['cold_entry_requires_release_before_fresh_start']=True
        # Direction-only inputs must never enter the game; record any ordinary
        # C64 keyboard/joystick matrix interaction before selecting test settings.
        for port in (0,1):
            resource('JoyPort'+str(port+1)+'Device',37);v.joystick(port,254)
            no_start('port'+str(port+1)+' direction only');release('direction-'+str(port+1)+'-release');until(f['FrontendWait'])
        keys('unknown-key-N',['N']);no_start('ordinary non-start N');keys('unknown-key-N-release');until(f['FrontendWait'])
        state,_,_=capture('direction-and-key-negatives-complete')
        r['checks']['neutral_nonstart_keys_and_directions_do_not_start']=True
        # Choose real nondefault settings without RAM fixtures. Master/lives/pod
        # stay selected, with level1/AUTO/SHOW; only KERNAL9 starts in KERNAL.
        wanted={0x65f2:1,0x65f3:1,0x65fb:1,0x65f7:0,0x65fd:int(a.kernal),0x65fe:0}
        for address,key in [(0x65f2,'1'),(0x65f3,'2'),(0x65fb,'S'),(0x65fd,'8'),(0x65fe,'9')]:
            if state[address]!=wanted[address]:option(key,'setting-'+key);state=v.memory(0,65535,'ram')
        while state[0x65f7]:option('7','setting-level-'+str(state[0x65f7]));state=v.memory(0,65535,'ram')
        assert all(state[at]==value for at,value in wanted.items()) and counts(start_watch,False)['start']==0
        options=state[0x65f2:0x65ff];r['checks']['ordinary_setting_keys_preserve_selected_options_without_starting']=True
        keys('help-H',['H']);until(f['FrontendHelp']);keys('help-H-release');until(f['FE_ReturnWait'])
        dialog_negative('help-control-not-start',f['FE_ReturnWait']);state,_,_=capture('help-retains-return-only-navigation')
        assert b'KATAKIS - CONTROLS' in bytes(x+64 if x<32 else x for x in state[0x400:0x7e8])
        menu_return('help-return')
        keys('scores-V',['V']);until(f['ScoreWait']);keys('scores-V-release');until(f['FE_ReturnWait'])
        dialog_negative('score-control-not-start',f['FE_ReturnWait']);state,_,_=capture('current-score-view')
        assert state[0x670d:0x6800]==expected_hi and state[f['ScoresLoaded']]==1
        assert all(state[0x400+(i+3)*40:0x400+(i+3)*40+len(line)]==line for i,line in enumerate(expected_score_lines(expected_hi[2:])))
        menu_return('score-return');disk_before=sha(media)
        keys('reset-R',['R']);until(f['ResetScores']);keys('reset-R-release');until(f['ResetConfirm'])
        reset_actions=watches([('cancel',f['ResetCancelled']),('accepted',f['ResetAlreadyDefault']),('start',f['FrontendStartGame'])])
        hold('space' if a.control=='return' else a.control,'reset-control-not-confirmation');run_batches(2)
        assert not any(counts(reset_actions).values());release('reset-control-release');until(f['ResetConfirm'])
        keys('reset-cancel-N',['N']);until(f['ResetCancelled']);keys('reset-cancel-N-release');until(f['FrontendWait'])
        state,_,_=capture('reset-cancel-preserves-scores-settings-and-disk')
        assert state[0x670d:0x6800]==expected_hi and state[0x65f2:0x65ff]==options and sha(media)==disk_before
        r['checks']['score_help_and_reset_cancel_keep_original_navigation_and_data']=True
        if a.history:
            keys('history-KERNAL-E',['E']);until(f['PreviewEnding']);keys('history-KERNAL-E-release')
            state,_,_=until(0x73f9,'history-KERNAL-ending-entry');exact=comparison('ending',state,pinned)
            assert exact['matches_candidate_expected'];r['ending_resource']=exact
            r['backend_runtime_checks'].append(contract.check(state,'kernal',a.device));until(0x83ab)
            held_disk=disk_watch();hold('space','history-ending-Space-held');until(0x83b5);until(0xc003)
            assert not any(counts(held_disk).values())
            until(f['WaitRelease']);no_start('held ending Space on cached menu return',4)
            state,_,_=capture('history-ending-held-Space-cannot-autostart')
            assert state[0x65f2:0x65ff]==options and state[0x670d:0x6800]==expected_hi and state[f['GameBootDevice']]==a.device
            release('history-ending-Space-release');until(f['FrontendWait']);option('8','history-select-AUTO')
            state=v.memory(0,65535,'ram');assert not state[0x65fd];options=state[0x65f2:0x65ff]
            r['checks']['held_ending_return_requires_release_and_fresh_start']=True
        warm_watch=watches([('reload-bootstrap',f['ReloadWarmBootstrap']),('warm-entry',f['FrontendWarmActual'])])
        guard_disk=disk_watch();intro_watch=watches([('intro-entry',0xa28c),('intro-return',0x64c7)])
        hold(a.control,'fresh-positive-start-held');until(f['FrontendStartGame'],'accepted-main-menu-start')
        until(f['WaitRelease']);run_batches(4);capture('accepted-start-held-before-any-game-load')
        guard_counts=counts(guard_disk);assert not any(guard_counts.values()) and not any(counts(intro_watch,False).values())
        assert counts(start_watch,False)['start']==1
        r['held_start_disk_call_counts']=guard_counts;r['checks']['fresh_selected_start_accepted_once_and_waits_for_release_before_loading']=True
        release('fresh-start-input-release');state,_,_=until(0xa28c,'original-intro-loaded-after-start-release')
        exact=comparison('intro',state,pinned);assert exact['matches_candidate_expected'];r['intro_resource']=exact
        warm=counts(warm_watch);r['warm_history_counts']=warm
        assert all(warm.values()) if a.history else not any(warm.values())
        mode='fast' if a.history or not a.kernal else 'kernal'
        r['backend_runtime_checks'].append(contract.check(state,mode,a.device))
        assert state[0x65f2:0x65ff]==options and state[0x670d:0x6800]==expected_hi and not state[0x65fe]
        r['checks']['release_launches_exact_original_intro_with_selected_settings_and_scores']=True
        state,pre,ports=until(0xc77a,'original-intro-neutral-wait')
        irq=state[0x314]|state[0x315]<<8
        active=watches([('original-irq',irq)]);vic=v.checkpoint(0xd000,0xd02e,stop=False,operation=2)
        run_batches(8);activity=counts(active);vic_hits=v.checkpoint_info(vic)['hits'];v.delete_checkpoint(vic)
        assert activity['original-irq']>0 and vic_hits>0 and counts(intro_watch,False)==dict(**{'intro-entry':1,'intro-return':0})
        state,pre,ports=until(0xc77a,'original-intro-shown-awaiting-fresh-exit')
        assert ports['d011']&16 and state[0x65f2:0x65ff]==options
        r['intro_activity']=dict(irq_executions=activity['original-irq'],vic_writes=vic_hits,native_instructions=8*65535)
        r['checks']['original_intro_is_shown_and_not_skipped_by_held_start']=True
        exit_control={'return':'space','space':'port2','port1':'space','port2':'port1'}[a.control]
        hold(exit_control,'fresh-intro-exit-'+exit_control);_,post,accepted=until(0xc77d,'fresh-intro-exit-accepted')
        assert post['A']&16==0 and accepted['cia1_latches']==ports['cia1_latches']
        assert all(post[k]==pre[k] for k in ('X','Y','SP','01')) and post['FL']&0x7d==pre['FL']&0x7d
        release('fresh-intro-exit-release');until(0x64c7,'original-intro-return')
        assert counts(intro_watch)==dict(**{'intro-entry':1,'intro-return':1});counts(start_watch)
        state,_,_=until(0x899,'original-game-entry');high=comparison('game-core-high',state,pinned)
        assert high['matches_candidate_expected'];r['high_core']=high
        r['backend_runtime_checks'].append(contract.check(state,mode,a.device))
        assert all(state[at]==(0 if a.history and at==0x65fd else value) for at,value in wanted.items())
        r['checks']['fresh_intro_exit_preserves_cia_and_selected_game_backend']=True
        until(0x6d1d);keys('original-title-F1',['F1']);until(0x8f0);keys('original-title-F1-release')
        state,_,_=until(0x923,'original-level01-loaded');assert state[0x200]==0
        exact=[comparison('level01-'+part,state,pinned) for part in ('main','companion')]
        assert all(x['matches_candidate_expected'] for x in exact);r['first_level_resources']=exact
        r['checks']['original_title_F1_and_level01_resources_exact']=True
        for _ in range(3):until(0xf41);v.run_instructions(65535)
        state,_,_=capture('ordinary-level01-gameplay');assert state[0x200]==0
        r['checks']['ordinary_gameplay_continues']=True
        if a.history:r['checks']['KERNAL_ending_to_AUTO_warm_start_preserves_scores_device_and_exact_level01']=True
        r['status']='pass'
    except BaseException as error:
        r.update(status='fail',error=repr(error))
        try:
            if v.sock:capture('failure')
        except BaseException:pass
    finally:
        r['closure']=v.close();r['source_image_unchanged']=r['input_image_unchanged']=sha(image)==m['disk_sha256']
        r['private_media_final_sha256']=sha(media)
        r['checks']['private_media_unchanged']=sha(media)==initial;r['checks']['source_image_unchanged']=r['source_image_unchanged']
        r['checks']['owned_process_closed_normally']=bool(r['closure'].get('process_closed') and not r['closure'].get('kill_used'))
        if r['status']=='pass' and not all(r['checks'].values()):r['status']='fail'
        save()
    return r


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--image',type=Path,required=True);p.add_argument('--manifest',type=Path);p.add_argument('--vice',type=Path)
    p.add_argument('--folder',type=Path);p.add_argument('--out',type=Path);p.add_argument('--matrix',action='store_true')
    p.add_argument('--jobs',type=int,choices=range(1,4),default=2);p.add_argument('--control',choices=['return','space','port1','port2'],default='space')
    p.add_argument('--machine',choices=['pal','ntsc'],default='pal');p.add_argument('--device',type=int,choices=range(8,12),default=8)
    p.add_argument('--passive',type=int,choices=range(8,12));p.add_argument('--kernal',action='store_true');p.add_argument('--history',action='store_true')
    p.add_argument('--drive-type',type=int,choices=[1541,1581],default=1541)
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
    for name,control,machine,device,passive,kernal,drive,history in [
        ('pal8-return','return','pal',8,None,False,1541,False),('pal8-space','space','pal',8,None,False,1541,False),
        ('pal8-port1','port1','pal',8,None,False,1541,False),('pal8-port2','port2','pal',8,None,False,1541,False),
        ('ntsc8-space','space','ntsc',8,None,False,1541,False),('ntsc8-port2','port2','ntsc',8,None,False,1541,False),
        ('kernal9-space','space','pal',9,8,True,1541,True),('kernal9-return','return','pal',9,8,True,1541,False),
        ('1581-port2','port2','pal',8,None,False,1581,False)]:
        case=argparse.Namespace(**vars(a));case.name=name;case.control=control;case.machine=machine;case.device=device
        case.passive=passive;case.kernal=kernal;case.drive_type=drive;case.history=history;case.folder=out/name;cases.append(case)
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as pool:
        work={pool.submit(run_case,c,m,mraw,pinned):c for c in cases}
        for future in concurrent.futures.as_completed(work):
            case=work[future]
            try:
                r=future.result();proof=case.folder/'result.json';row=dict(name=case.name,status=r['status'],evidence=str(proof),
                    proof_sha256=sha(proof),checks=r['checks'],closure=r['closure'])
            except BaseException as error:row=dict(name=case.name,status='fail',error=repr(error))
            summary['cases'].append(row);dump(out/'SUMMARY.json',summary);print(case.name,row['status'],flush=True)
    summary['source_image_unchanged']=sha(a.image)==m['disk_sha256']
    summary['all_owned_processes_closed_normally']=all(c.get('closure',{}).get('process_closed') and not c.get('closure',{}).get('kill_used') for c in summary['cases'])
    summary['status']='pass' if summary['source_image_unchanged'] and summary['all_owned_processes_closed_normally'] and all(c['status']=='pass' for c in summary['cases']) else 'fail'
    dump(out/'SUMMARY.json',summary);print(json.dumps(dict(status=summary['status'],cases=len(cases),summary=str(out/'SUMMARY.json')),indent=2))
    if summary['status']!='pass':raise SystemExit(1)
if __name__=='__main__':main()
