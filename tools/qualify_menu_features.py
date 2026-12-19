"""Native menu/score/ending qualification on private, hash-pinned disk copies.

Normal scenario writes no C64 RAM or registers. Reset scenarios seed only the
existing high-score file on a private D64 before BASIC boots; this declared valid
score fixture permits an observable reset. All actions use the native keyboard
matrix and original joystick fire path. No third-party game crack is used.
"""
from pathlib import Path
import argparse,hashlib,json,shutil,struct
from hidden_vice import HiddenViceBinary
from keyboard_snapshot import set_keys
from qualify_combined_loader import read_disk
from vice_location import locate_vice
from backend_contract import BackendContract

ROOT=Path(__file__).resolve().parents[1]
def sha(data):return hashlib.sha256(data).hexdigest()

def replace_file(data,name,replacement):
    """Same-length private fixture update; preserve directory and sector links."""
    data=bytearray(data)
    def count(t):return 21 if t<=17 else 19 if t<=24 else 18 if t<=30 else 17
    def pos(t,s):return (sum(count(i) for i in range(1,t))+s)*256
    t,s=18,1;entry=None
    while t:
        at=pos(t,s);t,s=data[at:at+2]
        for offset in range(0,256,32):
            e=data[at+offset:at+offset+32]
            if e[2] and e[5:21].rstrip(b'\xa0').decode('ascii')==name:entry=e
    assert entry is not None
    t,s=entry[3:5];offset=0
    while t:
        at=pos(t,s);t,s=data[at:at+2];n=254 if t else s-1
        assert len(replacement[offset:offset+n])==n
        data[at+2:at+2+n]=replacement[offset:offset+n];offset+=n
    assert offset==len(replacement)
    return bytes(data)

def screen_code(value):
    if 64<=value<=95:return value-64
    if 96<=value<=127:return value-32
    if 160<=value<=191:return value-64
    if 192<=value<=254:return value-128
    return value

def expected_score_lines(payload):
    rows=[]
    for index in range(10):
        row=payload[index*24:(index+1)*24]
        name=bytes(45 if b==44 else b+64 if b<32 else b for b in row[4:14])
        text=str(index+1).encode()+b' '+name+b' '+row[15:21]+b' '+row[22:24]
        rows.append(bytes(screen_code(b) for b in text))
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--image',type=Path,required=True);p.add_argument('--manifest',type=Path)
    p.add_argument('--folder',type=Path,required=True)
    p.add_argument('--scenario',choices=['view-cancel-ending','reset','reset-protected','kernal-to-auto','auto-to-kernal'],default='view-cancel-ending')
    p.add_argument('--device',type=int,choices=[8,9,10,11],default=8);p.add_argument('--passive',type=int)
    p.add_argument('--machine',choices=['pal','ntsc'],default='pal')
    p.add_argument('--ntsc',dest='machine',action='store_const',const='ntsc')
    p.add_argument('--vice',type=Path,help='User-installed x64sc executable; otherwise VICE_HOME or PATH')
    a=p.parse_args();folder=a.folder.resolve();folder.mkdir(parents=True,exist_ok=False)
    manifest_path=a.manifest or a.image.parent/'manifest-auto.json'
    manifest_bytes=manifest_path.read_bytes();m=json.loads(manifest_bytes);syms=m['frontend']['symbols']
    contract=BackendContract(m)
    lazy_highscores=bool(m.get('lazy_highscore_load',False))
    if lazy_highscores:assert 'ScoresLoaded' in syms,'Lazy score contract lacks its native loaded flag'
    cached_ending=bool(m.get('combined_ending_menu'))
    ending_bridge=m['ending_menu_return']['helper_address'] if cached_ending else 0x917
    if cached_ending:
        assert m['combined_ending_menu']['return_disk_reads']==m['ending_menu_return']['disk_reads_on_final_fire']==0
    baseline_restored=syms.get('FrontendBaselineRestored',syms['FrontendStartGame']+3)
    original=a.image.read_bytes();assert sha(original)==m['disk_sha256'],'Input disk differs from pinned manifest'
    (folder/'manifest-auto.json').write_bytes(manifest_bytes)
    original_hi=(ROOT/'analysis/raw-captures/side1-verified/files/01-HI.prg').read_bytes()
    assert len(original_hi)==243 and original_hi[:2]==b'\x0f\x67'
    (folder/'original-HI.prg').write_bytes(original_hi)
    before_files=read_disk(original);assert before_files['1F']==original_hi
    # A deferred-view case deliberately differs from the embedded factory
    # table, so V must really read persistent scores rather than display seeds.
    seeded=a.scenario in ('reset','reset-protected') or (lazy_highscores and a.scenario=='view-cancel-ending')
    protected=a.scenario=='reset-protected'
    initial=original
    if seeded:
        seed=bytearray(original_hi)
        seed[6:16]=bytes(b&63 if 65<=b<=90 else b for b in b'TEST RESET')
        assert len(seed)==243 and seed!=original_hi
        initial=replace_file(initial,'1F',seed)
        files=read_disk(initial);assert files['1F']==seed
        assert all(files[k]==v for k,v in before_files.items() if k!='1F')
        (folder/'seeded-valid-HI.prg').write_bytes(seed)
    media=folder/'working.d64';media.write_bytes(initial)
    expected_initial_hi=read_disk(initial)['1F']
    report=dict(scope=__doc__,scenario=a.scenario,machine=a.machine,device=a.device,passive_device=a.passive,
      source_image=str(a.image.resolve()),source_sha256=sha(original),manifest_sha256=sha(manifest_bytes),
      private_disk_initial_sha256=sha(initial),valid_score_file_seeded=seeded,write_protected=protected,
      game_memory_writes=False,game_register_writes=False,events=[],inputs=[],visible_boolean_checks=[],checks={},status='running',
      backend_contract=contract.describe(),backend_runtime_checks=[],lazy_highscore_load=lazy_highscores)
    cli=['-drive8type','0','-drive9type','0','-drive10type','0','-drive11type','0',
      f'-drive{a.device}type','1541',f'-drive{a.device}truedrive']
    if a.passive:cli += [f'-drive{a.passive}type','1541',f'-drive{a.passive}truedrive']
    if protected:cli += [f'-attach{a.device}ro']
    cli += [f'-{a.device}',str(media),'+autostart-handle-tde']
    v=HiddenViceBinary(locate_vice(a.vice),folder/'vice.log',machine=a.machine,extra_cli=cli)
    def save():(folder/'result.json').write_text(json.dumps(report,indent=2)+'\n')
    def capture(label):
        ram=v.memory(0,65535,'ram');(folder/(label+'.bin')).write_bytes(ram)
        v.snapshot(folder/(label+'.vsf'));v.screenshot(folder/(label+'.png'))
        report['events'].append(dict(label=label,registers=v.registers(),ram_sha256=sha(ram),
           options=list(ram[0x65f2:0x65ff]),scores_sha256=sha(ram[0x670f:0x6800])))
        save();print(label,hex(v.registers()['PC']),flush=True);return ram
    def until(address,timeout=60):v.resume_until(address,timeout)
    def keys(tag,names=()):report['inputs'].append(set_keys(v,folder,tag,names));save()
    def release_to_menu(tag):
        keys(tag+'-release');until(syms['FrontendWait'])
    def visible_booleans(tag,expected_bits=None):
        # Let every menu row reach actual VIC scanout before retaining PNGs.
        v.run_instructions(40000);ram=capture('visible-'+tag)
        values=[bool(ram[i]) for i in (0x65f2,0x65f3,0x65f4,0x65f5,0x65f6,0x65f8)]
        values += [bool(ram[0x65fb]&1),bool(ram[0x65fb]&2)]
        if expected_bits is not None:assert values==expected_bits,(tag,'unexpected underlying option flags')
        rows=[]
        for row,value in zip((3,4,5,6,7,8,10,11),values):
            at=0x400+row*40+30;expected=bytes(screen_code(b) for b in (b'ON ' if value else b'OFF'))
            actual=ram[at:at+3];rows.append(dict(row=row,on=value,expected=expected.hex(),actual=actual.hex(),exact=actual==expected))
        report['visible_boolean_checks'].append(dict(tag=tag,rows=rows))
        assert all(row['exact'] for row in rows),(tag,'visible ON/OFF values differ from selected option flags')
        report['checks']['visible_boolean_rows_match_selected_flags']=True;save()
    def return_to_menu(tag):
        keys(tag,['RETURN']);until(syms['FrontendRender']);release_to_menu(tag)
    def option(key,index):
        keys(f'option-{index}-{key}',[key]);until(syms['FrontendRender']);release_to_menu(f'option-{index}-{key}')
        visible_booleans(f'option-{index}-{key}')
    def reset_prompt(tag):
        keys(tag+'-R',['R']);until(syms['ResetScores']);keys(tag+'-R-release');until(syms['ResetConfirm'])
        if lazy_highscores:
            ram=capture(tag+'-scores-loaded-before-reset-confirm')
            assert ram[syms['ScoresLoaded']]==1 and ram[0x670f:0x6800]==expected_initial_hi[2:]
            report['checks']['persistent_scores_loaded_before_reset_confirmation']=True
    def resource(name,value):
        b=name.encode();v.request(0x52,bytes([1,len(b)])+b+b'\4'+struct.pack('<I',value))
    def watch_ending_return():
        if not cached_ending:return {}
        return {name:v.checkpoint(address,stop=False,operation=4) for name,address in
            [('kernal-load',0xffd5),('backend-raw',m['backend']['symbols']['BackendLoadRaw']),
             ('backend-packed',m['backend']['symbols']['BackendLoadPacked'])]}
    def check_ending_return(watches):
        if not watches:return
        hits={name:v.checkpoint_info(ident)['hits'] for name,ident in watches.items()}
        for ident in watches.values():v.delete_checkpoint(ident)
        report.setdefault('ending_return_disk_call_checks',[]).append(hits)
        assert not any(hits.values()),('Cached ending return issued a disk call',hits)
        report['checks']['ending_return_restores_cached_menu_without_disk_calls']=True
        save()
    def finish_disk_watch(watches):
        hits={name:v.checkpoint_info(ident)['hits'] for name,ident in watches.items()}
        for ident in watches.values():v.delete_checkpoint(ident)
        return hits
    try:
        v.__enter__();until(0xa474,30);v.key_buffer(f'LOAD"*",{a.device},1\rRUN\r'.encode())
        until(syms['FrontendWait'],90);ram=capture('menu-boot')
        assert ram[syms['GameBootDevice']]==a.device
        report['checks']['boot_device_exact']=True
        if lazy_highscores:
            assert ram[syms['ScoresLoaded']]==0,'Cold menu unexpectedly marked persistent scores loaded'
            assert ram[0x670f:0x6800]==original_hi[2:],'Embedded factory score seed differs from the original'
            report['checks']['cold_menu_has_exact_factory_seed_and_defers_disk_scores']=True
        else:
            assert ram[0x670f:0x6800]==expected_initial_hi[2:]
            report['checks']['boot_device_and_score_payload_exact']=True
        visible_booleans('default-eight-OFF',[False]*8)
        if a.scenario=='view-cancel-ending':
            if lazy_highscores:
                # Exercise E as the first action: it must remain independent
                # of persistent scores, then V must work through the backend
                # already installed for this ending preview.
                first_ending_watch=watch_ending_return()
                keys('first-action-E',['E']);until(syms['PreviewEnding']);keys('first-action-E-release')
                until(0x73f9,90);ram=capture('ending-first-original-entry')
                assert ram[syms['ScoresLoaded']]==0 and ram[0x670d:0x6800]==original_hi
                ending=next(r for r in m['resources'] if r['role']=='ending');raw=(ROOT/ending['source']).read_bytes()
                assert sha(raw)==ending['patched_prg_sha256'];at=int.from_bytes(raw[:2],'little')
                assert ram[at:at+len(raw)-2]==raw[2:]
                first_hits=finish_disk_watch(first_ending_watch)
                report['ending_first_disk_call_counts']=first_hits
                assert first_hits.get('backend-raw',0)==0 and first_hits.get('backend-packed')==1,first_hits
                report['backend_runtime_checks'].append(contract.check(ram,'fast',a.device))
                until(0x83ab,120);ram=capture('ending-first-original-final-fire')
                assert ram[syms['ScoresLoaded']]==0 and ram[0x670d:0x6800]==original_hi
                first_return_watch=watch_ending_return()
                resource('JoyPort2Device',37);v.joystick(1,239)
                report['inputs'].append(dict(joystick_port=2,action='first ending fresh fire',value=239))
                until(ending_bridge,30);v.joystick(1,255);resource('JoyPort2Device',0)
                until(0xc003,90);check_ending_return(first_return_watch)
                until(syms['FrontendWait'],30);ram=capture('menu-after-first-ending')
                assert ram[syms['ScoresLoaded']]==0 and ram[0x670d:0x6800]==original_hi
                report['checks']['ending_first_uses_one_packed_file_and_defers_scores']=True
                report['checks']['ending_first_cached_return_keeps_scores_deferred']=True
                lazy_view_watch=watch_ending_return()
            keys('show-V',['V']);until(syms['ScoreWait']);keys('show-V-release');until(syms['FE_ReturnWait'])
            v.run_instructions(40000);ram=capture('show-original-score-table')
            assert ram[0x670f:0x6800]==expected_initial_hi[2:],'V did not use the current persistent score table'
            if lazy_highscores:
                assert ram[syms['ScoresLoaded']]==1
                view_hits=finish_disk_watch(lazy_view_watch)
                report['view_after_ending_disk_call_counts']=view_hits
                assert view_hits.get('backend-raw')==1 and view_hits.get('backend-packed',0)==0,view_hits
                report['checks']['V_lazily_loaded_exact_persistent_scores']=True
                report['checks']['V_after_ending_reads_persistent_scores_through_installed_backend']=True
            comparisons=[]
            for index,line in enumerate(expected_score_lines(expected_initial_hi[2:])):
                at=0x400+(index+3)*40;actual=ram[at:at+len(line)]
                comparisons.append(dict(row=index+1,expected=line.hex(),actual=actual.hex(),exact=actual==line))
            report['score_rows']=comparisons;assert all(r['exact'] for r in comparisons),'Score table differs from current persistent records'
            report['checks']['show_all_ten_current_records_exact']=True
            report['checks']['show_all_ten_seeded_records_exact' if seeded else 'show_all_ten_original_records_exact']=True
            return_to_menu('show-return')
            before=v.memory(0x670f,0x67ff,'ram');disk_before=media.read_bytes()
            reset_prompt('cancel');keys('cancel-N',['N']);until(syms['ResetCancelled']);release_to_menu('cancel-N')
            ram=capture('reset-cancelled')
            assert ram[0x670f:0x6800]==before and media.read_bytes()==disk_before
            report['checks']['cancel_preserves_score_ram_and_entire_disk']=True
            for index,key in enumerate('1SB'):option(key,index)
            visible_booleans('1SB-only-ON',[True,False,False,False,False,False,True,True])
            for index,key in enumerate('2379',3):option(key,index)
            ram=capture('ending-preview-options');options=ram[0x65f2:0x65ff]
            assert ram[0x65f2] and ram[0x65fb]&3==3 and ram[0x65fe]
            keys('preview-E',['E']);until(syms['PreviewEnding']);keys('preview-E-release')
            until(0x73f9,90);ram=capture('ending-original-entry')
            ending=next(r for r in m['resources'] if r['role']=='ending');expected_ending=(ROOT/ending['source']).read_bytes()
            assert sha(expected_ending)==ending['patched_prg_sha256'];ea=int.from_bytes(expected_ending[:2],'little')
            assert ram[ea:ea+len(expected_ending)-2]==expected_ending[2:],'Preview ending differs from pinned candidate resource'
            report['checks']['preview_ending_resource_byte_exact']=True
            until(0x83ab,120);capture('ending-original-final-fire-wait')
            return_watch=watch_ending_return()
            resource('JoyPort2Device',37);v.joystick(1,239)
            report['inputs'].append(dict(joystick_port=2,action='fire',value=239))
            until(ending_bridge,30);v.joystick(1,255);resource('JoyPort2Device',0)
            capture('ending-natural-return-depacks-cached-UI' if cached_ending else 'ending-natural-return-reloads-UI')
            until(0xc003,90);capture('frontend-overlay-loaded')
            check_ending_return(return_watch)
            until(syms['FrontendWait'],30);ram=capture('menu-after-ending')
            indices=[0,1,2,3,4,5,6,9,11,12]
            assert all(ram[0x65f2+i]==options[i] for i in indices),'Menu options changed across ending preview'
            visible_booleans('after-ending-options-retained')
            report['checks']['ending_original_fire_reloads_menu_and_preserves_options']=True
            option('1',99);assert v.memory(0x65f2,0x65f2,'ram')==b'\0'
            # Find the return from this frontend's ApplyOptions call, not a stale
            # fixed address: UI code can move between pinned candidate builds.
            code=v.memory(syms['FrontendStartGame'],syms['MenuLock']-1,'ram')
            pattern=b'\x20'+int(syms['ApplyOptions']).to_bytes(2,'little')
            assert code.count(pattern)==1;after_apply=syms['FrontendStartGame']+code.index(pattern)+3
            keys('restart-master-off',['RETURN']);until(syms['FrontendStartGame']);keys('restart-master-off-release')
            until(baseline_restored,90);ram=capture('restart-untrained-low-restored')
            low=next(r for r in m['resources'] if r['role']=='game-core-low');expected=(ROOT/low['source']).read_bytes()
            assert sha(expected)==low['patched_prg_sha256'];at=int.from_bytes(expected[:2],'little')
            assert ram[at:at+len(expected)-2]==expected[2:],'Buffered restart did not restore exact untrained low core'
            until(after_apply,90);ram=capture('restart-master-off-options-applied')
            assert not ram[0x65f2] and ram[0x65f3:0x65f9]==bytes(6) and not ram[0x65fb]
            assert all(ram[int(r['address']) if isinstance(r['address'],int) else int(r['address'].lstrip('$'),16):
                           (int(r['address']) if isinstance(r['address'],int) else int(r['address'].lstrip('$'),16))+len(bytes.fromhex(r['before_hex']))]
                       ==bytes.fromhex(r['before_hex']) for r in m['options']['patches'])
            until(0x64c7,30);capture('restart-started-with-intro-skipped')
            report['checks']['restart_master_off_restores_untrained_code_and_clears_option_flags']=True
            until(0x899,90);ram=capture('restart-native-game-entry')
            high=next(r for r in m['resources'] if r['role']=='game-core-high');expected_high=(ROOT/high['source']).read_bytes()
            assert sha(expected_high)==high['patched_prg_sha256'];ha=int.from_bytes(expected_high[:2],'little')
            assert ram[ha:ha+len(expected_high)-2]==expected_high[2:],'Restart high-core load differs from pinned candidate'
            until(0x6d1d,30);capture('restart-original-title')
            keys('restart-title-F1',['F1']);until(0x8f0,30);keys('restart-title-F1-release')
            until(0x923,90);ram=capture('restart-original-level01-loaded')
            assert ram[0x200]==0,'Master-off restart did not reset selected start level to level1'
            for role in ('level01-main','level01-companion'):
                row=next(r for r in m['resources'] if r['role']==role);raw=(ROOT/row['source']).read_bytes()
                assert sha(raw)==row['patched_prg_sha256'];at=int.from_bytes(raw[:2],'little')
                assert ram[at:at+len(raw)-2]==raw[2:],role+' differs on actual restarted load'
            report['checks']['restart_original_title_F1_and_both_level01_resources_exact']=True
        elif a.scenario in ('kernal-to-auto','auto-to-kernal'):
            first_kernal=a.scenario=='kernal-to-auto'
            first_mode='kernal' if first_kernal else 'fast'
            second_mode='fast' if first_kernal else 'kernal'
            first_caption=b'KERNAL' if first_kernal else b'AUTO  '
            second_caption=b'AUTO  ' if first_kernal else b'KERNAL'
            report['mode_history']=[first_mode,second_mode]
            for index,key in enumerate('189' if first_kernal else '19'):option(key,index)
            for index in range(11):option('7',10+index)
            ram=capture(first_mode+'-level12-options')
            assert ram[0x65f2]==1 and ram[0x65f7]==11 and ram[0x65fd]==int(first_kernal) and ram[0x65fe]==1
            assert ram[0x400+9*40+30:0x400+9*40+32]==b'12'
            assert ram[0x400+12*40+30:0x400+12*40+36]==bytes(screen_code(b) for b in first_caption)
            keys(first_mode+'-session-start',['RETURN']);until(syms['FrontendStartGame']);keys(first_mode+'-session-start-release')
            until(0x64c7,90);ram=capture(first_mode+'-session-initialized')
            report['backend_runtime_checks'].append(contract.check(ram,first_mode,a.device))
            report['checks']['first_session_has_real_'+first_mode+'_runtime_and_mode']=True
            until(0x899,90);capture(first_mode+'-session-game-entry');until(0x6d1d,30)
            keys(first_mode+'-title-F1',['F1']);until(0x8f0,30);keys(first_mode+'-title-F1-release')
            until(0x923,90);ram=capture(first_mode+'-start-level12-loaded')
            assert ram[0x200]==11,'Selected start level12 was not used by original game startup'
            for role in ('level12-main','level12-companion'):
                row=next(r for r in m['resources'] if r['role']==role);raw=(ROOT/row['source']).read_bytes()
                assert sha(raw)==row['patched_prg_sha256'];at=int.from_bytes(raw[:2],'little')
                assert ram[at:at+len(raw)-2]==raw[2:],role+' differs in KERNAL session'
            report['checks'][first_mode+'_start_level12_both_resources_exact']=True
            for frame in range(1500):
                until(0xf41,30);ram=v.memory(0,65535,'ram')
                assert ram[0x200]==11
                if ram[0x1319]==0x80 and not ram[0x236] and not ram[0x232] and not ram[0xbf0]:break
            else:raise AssertionError('KERNAL level12 never reached live original gameplay')
            capture(first_mode+'-level12-live-gameplay')
            trainer=m['trainer']['symbols'];keys('level12-F1-skip',['F1']);until(trainer['SkipLevel'],30);keys('level12-F1-release')
            until(0x5f0b,30);capture('level12-original-completion')
            until(0xab9,90);ram=capture('ending-loaded-after-real-level12')
            row=next(r for r in m['resources'] if r['role']=='ending');raw=(ROOT/row['source']).read_bytes()
            assert sha(raw)==row['patched_prg_sha256'];at=int.from_bytes(raw[:2],'little')
            assert ram[at:at+len(raw)-2]==raw[2:],'Ending resource differs after actual KERNAL level12'
            until(0x73f9,30);until(0x83ab,120);capture(first_mode+'-ending-original-final-fire')
            return_watch=watch_ending_return()
            resource('JoyPort2Device',37);v.joystick(1,239);report['inputs'].append(dict(joystick_port=2,action='fire',value=239))
            until(ending_bridge,30);v.joystick(1,255);resource('JoyPort2Device',0)
            until(0xc003,90);check_ending_return(return_watch)
            until(syms['FrontendWait'],30);ram=capture('menu-after-'+first_mode+'-game-ending')
            assert ram[0x65fd]==int(first_kernal) and ram[0x65f2]==1
            report['backend_runtime_checks'].append(contract.check(ram,first_mode,a.device))
            option('8',90);option('1',91)
            ram=capture(second_mode+'-master-off-second-session-options')
            assert ram[0x65fd]==int(not first_kernal) and not ram[0x65f2]
            assert ram[0x400+12*40+30:0x400+12*40+36]==bytes(screen_code(b) for b in second_caption)
            keys(second_mode+'-second-session-start',['RETURN']);until(syms['FrontendStartGame']);keys(second_mode+'-second-session-start-release')
            until(baseline_restored,90);ram=capture(second_mode+'-second-session-untrained-low')
            low=next(r for r in m['resources'] if r['role']=='game-core-low');raw=(ROOT/low['source']).read_bytes()
            assert sha(raw)==low['patched_prg_sha256'];at=int.from_bytes(raw[:2],'little')
            assert ram[at:at+len(raw)-2]==raw[2:]
            until(0x64c7,90);ram=capture(second_mode+'-second-session-initialized')
            report['backend_runtime_checks'].append(contract.check(ram,second_mode,a.device))
            assert ram[syms['GameBootDevice']]==a.device and not ram[0x65f2] and not ram[0x65f7] and not ram[0x65fb]
            report['checks'][second_mode+'_second_session_restores_runtime_mode_and_device']=True
            until(0x899,90);capture(second_mode+'-second-session-game-entry');until(0x6d1d,30)
            keys(second_mode+'-second-title-F1',['F1']);until(0x8f0,30);keys(second_mode+'-second-title-F1-release')
            until(0x923,90);ram=capture(second_mode+'-second-session-level01-loaded')
            assert ram[0x200]==0
            for role in ('level01-main','level01-companion'):
                row=next(r for r in m['resources'] if r['role']==role);raw=(ROOT/row['source']).read_bytes()
                assert sha(raw)==row['patched_prg_sha256'];at=int.from_bytes(raw[:2],'little')
                assert ram[at:at+len(raw)-2]==raw[2:],role+' differs after KERNAL-to-AUTO restart'
            report['checks']['actual_'+first_mode+'_game_ending_to_'+second_mode+'_restart_level01_exact']=True
        else:
            reset_prompt('accept');capture('reset-confirmation')
            keys('accept-Y',['Y']);until(syms['ResetStatusWait'],90);keys('accept-Y-release');until(syms['FE_ReturnWait'])
            v.run_instructions(40000);ram=capture('reset-result-after-native-readback')
            expected=expected_initial_hi if protected else original_hi
            assert ram[0x670f:0x6800]==expected[2:],'Reset did not retain expected score records'
            assert bool(ram[syms['SaveResult']])==protected,'Reset result does not reflect write protection'
            report['checks']['reset_result_and_score_ram_correct']=True
            report['checks']['native_save_and_readback_returned_to_ui']=True
            message=b'SAVE FAILED - OLD SCORES RETAINED' if protected else b'ORIGINAL HIGH SCORES RESTORED AND SAVED'
            assert bytes(screen_code(b) for b in message) in ram[0x400:0x7e8],'Expected reset result message is missing'
            report['checks']['expected_reset_status_message_visible']=True
            report['status_message_screen_codes']=list(ram[0x400:0x7e8])
            return_to_menu('reset-result-return');capture('menu-after-reset-result')
            visible_booleans('after-reset-result-eight-OFF',[False]*8)
            report['checks']['reset_result_acknowledgement_returns_to_menu']=True
        report['status']='native_complete'
    except BaseException as e:
        report['error']=repr(e);report['status']='fail'
        if v.sock:
            try:capture('failure')
            except BaseException as other:report['capture_error']=repr(other)
    finally:
        report['closure']=v.close();after=media.read_bytes();files=read_disk(after)
        report['private_disk_final_sha256']=sha(after);report['source_image_unchanged']=sha(a.image.read_bytes())==sha(original)
        report['checks']['other_files_unchanged']=all(files.get(k)==value for k,value in before_files.items() if k!='1F')
        expected=original_hi if a.scenario=='reset' else expected_initial_hi
        report['checks']['disk_score_file_exact_expected']=files['1F']==expected
        report['checks']['disk_unchanged_when_not_writing']=a.scenario=='reset' or after==initial
        report['checks']['process_closed']=report['closure']['process_closed']
        if report['status']=='native_complete':report['status']='pass' if all(report['checks'].values()) and report['source_image_unchanged'] else 'fail'
        save();print(report['status'],report.get('error',''),flush=True)
    if report['status']!='pass':raise SystemExit(1)

if __name__=='__main__':main()
