"""Measure real integrated Katakis level-pair requests with native controls.

Each campaign is a fresh BASIC boot and uses the options menu, original intro
fire, title F1 and actual trainer F1/original completion. Timing starts at the
shared GameLoadPair entry $0B60 and ends at its actual caller continuation
$0923/$0B2A, after both resources are fully decoded. No game RAM, CPU registers
or return-stack frames are injected. Host warp elapsed time is not a timing.
"""
from pathlib import Path
import argparse,hashlib,json,statistics,struct,sys,time
from hidden_vice import HiddenViceBinary
from keyboard_snapshot import set_keys
from backend_contract import BackendContract
from qualify_levels import prepared_inputs,prepare_media,comparison
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'benchmarks'))
from timing import take_clock,cycle_difference

VICE=Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')
PAL_CPU_HZ=985248

def sha(data):return hashlib.sha256(data).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--image',type=Path,required=True);p.add_argument('--manifest',type=Path)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--repeat',type=int,default=3)
    p.add_argument('--device',type=int,choices=range(8,12),default=8)
    p.add_argument('--passive',type=int,choices=range(8,12))
    p.add_argument('--drive-type',type=int,choices=(1541,1571,1581),default=1541)
    p.add_argument('--kernal',action='store_true');p.add_argument('--immunity',action='store_true')
    p.add_argument('--ready-frames',type=int,default=1500)
    p.add_argument('--vice',type=Path,default=VICE)
    a=p.parse_args();assert 1<=a.repeat<=20 and a.ready_frames>0
    assert a.passive!=a.device
    image=a.image.resolve();manifest=(a.manifest or image.parent/'manifest-auto.json').resolve();out=a.out.resolve()
    m,mraw,pinned=prepared_inputs(image,manifest);contract=BackendContract(m)
    frontend=m['frontend']['symbols'];trainer=m['trainer']['symbols'];boot=contract.boot_device_address
    calibration=ROOT/'benchmarks/timing-validation-02/proof.json'
    calibration_raw=calibration.read_bytes();assert json.loads(calibration_raw)['status']=='pass'
    out.mkdir(parents=True,exist_ok=False)
    report=dict(status='running',scope=__doc__,image=str(image),image_sha256=sha(image.read_bytes()),
        manifest_sha256=sha(mraw),backend=contract.describe(),repeat=a.repeat,device=a.device,passive_device=a.passive,
        drive_type=a.drive_type,forced_kernal=a.kernal,immunity_selected=a.immunity,video_standard='PAL',
        interval=dict(start_pc=0xb60,first_return_pc=0x923,next_return_pc=0xb2a,
            includes='Both actual level files, serial/seek/rotation, integrated decoding and normal loader wrapper',
            excludes='Cold installation, SFX/BASIC boot, menu, intro, high-core, between-level play/completion and ending'),
        timing=dict(source='VICE3.10 MAINCPUv1.4 64-bit CLOCK; emulated CPU buscycles',pal_cpu_hz=PAL_CPU_HZ,
            calibration=str(calibration.relative_to(ROOT)),calibration_sha256=sha(calibration_raw),
            host_warp_elapsed_time_used=False),
        game_ram_writes=False,game_register_writes=False,synthetic_game_calls=False,
        physical_hardware_tested=False,campaigns=[])
    (out/'manifest-auto.json').write_bytes(mraw)
    def save():(out/'result.json').write_text(json.dumps(report,indent=2)+'\n')
    save()
    try:
        for repetition in range(a.repeat):
            folder=out/f'campaign-{repetition+1:02}';folder.mkdir()
            media,receipt=prepare_media(image,folder,m,a.drive_type)
            row=dict(repetition=repetition+1,status='running',media=receipt,inputs=[],events=[],pairs=[],
                game_ram_writes=False,game_register_writes=False,synthetic_game_calls=False)
            report['campaigns'].append(row);save()
            cli=['-drive8type','0','-drive9type','0','-drive10type','0','-drive11type','0',
                 f'-drive{a.device}type',str(a.drive_type),f'-drive{a.device}truedrive',
                 f'-{a.device}',str(media),'+autostart-handle-tde']
            if a.passive:cli += [f'-drive{a.passive}type','1541',f'-drive{a.passive}truedrive']
            v=HiddenViceBinary(a.vice,folder/'vice.log',extra_cli=cli)
            def resource(name,value):
                key=name.encode();v.request(0x52,bytes([1,len(key)])+key+b'\4'+struct.pack('<I',value))
            def keys(tag,names=()):row['inputs'].append(set_keys(v,folder,tag,names))
            def until(pc,tag=None,timeout=120):
                v.resume_until(pc,timeout)
                if tag:row['events'].append(dict(label=tag,registers=v.registers()));save()
            def choice(key,tag):
                keys(tag+'-down',[key]);until(frontend['FrontendRender']);keys(tag+'-up')
                v.request(0xaa);time.sleep(.04);v.registers();until(frontend['FrontendWait'])
            try:
                v.__enter__()
                for name in ('JoyPort1Device','JoyPort2Device'):resource(name,0)
                until(0xa474,'basic-ready',30)
                v.key_buffer(f'LOAD"*",{a.device},1\rRUN\r'.encode())
                row['inputs'].append(dict(method='BASIC keyboard queue',text=f'LOAD"*",{a.device},1 / RUN'))
                until(frontend['FrontendWait'],'frontend-defaults')
                assert v.memory(0x65f2,0x65fe,'ram')==bytes(13)
                choice('1','master')
                if a.immunity:choice('3','immunity')
                if a.kernal:choice('8','kernal')
                row['selected_options']=list(v.memory(0x65f2,0x65fe,'ram'))
                keys('start-down',['RETURN']);until(frontend['FrontendStartGame']);keys('start-up')
                until(0xc77a,'original-intro-wait')
                resource('JoyPort1Device',37);v.joystick(0,239)
                row['inputs'].append(dict(port=1,fire=239));until(0x64c7,'original-intro-return')
                v.joystick(0,255);resource('JoyPort1Device',0)
                row['inputs'].append(dict(port=1,release=255,simulation_disabled_for_keyboard=True))
                until(0x899,'game-entry');ram=v.memory(0,65535,'ram')
                row['actual_runtime']=contract.check(ram,'kernal' if a.kernal else 'fast',a.device)
                row['high_core_before_first_instruction']=comparison('game-core-high',ram,pinned)
                assert row['high_core_before_first_instruction']['matches_candidate_expected']
                until(0x6d1d,'original-title');keys('title-F1-down',['F1']);until(0x8f0);keys('title-F1-up')
                for level in range(1,13):
                    until(0xb60,timeout=120)
                    before=v.registers()
                    # Never sweep the CIA register pages: reading an ICR can
                    # acknowledge the held NMI used by the ROM-off load guard.
                    # These four individual registers have no read-clear side
                    # effect and the request clock remains stopped throughout.
                    display={name:v.memory(address,address,'io')[0] for name,address in
                        (('d011',0xd011),('d015',0xd015),('d018',0xd018),('dd00',0xdd00))}
                    start_file=folder/f'level-{level:02}-request.vsf'
                    start=take_clock(v,start_file)
                    endpoint=0x923 if level==1 else 0xb2a
                    until(endpoint,timeout=180)
                    end_file=folder/f'level-{level:02}-ready.vsf';end=take_clock(v,end_file)
                    after=v.registers();ram=v.memory(0,65535,'ram')
                    assert ram[0x200]==level-1 and ram[boot]==a.device
                    pair=[comparison(f'level{level:02}-{part}',ram,pinned) for part in ('main','companion')]
                    assert all(r['matches_candidate_expected'] for r in pair)
                    contract.check(ram,'kernal' if a.kernal else 'fast',a.device)
                    cycles=cycle_difference(start,end)
                    row['pairs'].append(dict(level=level,request_pc=before['PC'],return_pc=after['PC'],
                        start_clock=start,end_clock=end,cycles=cycles,pal_seconds=cycles/PAL_CPU_HZ,
                        start_snapshot_sha256=sha(start_file.read_bytes()),end_snapshot_sha256=sha(end_file.read_bytes()),
                        start_registers=before,end_registers=after,
                        display_at_request=dict(d011=display['d011'],d015=display['d015'],d018=display['d018'],vic_bank_low_bits=display['dd00']&3),
                        resources=pair))
                    save();print(f'campaign{repetition+1} level{level:02} {cycles} cycles {cycles/PAL_CPU_HZ:.6f}s',flush=True)
                    for frame in range(a.ready_frames):
                        until(0xf41,timeout=30);live=v.memory(0,65535,'ram')
                        assert live[0x200]==level-1
                        if live[0x1319]==0x80 and live[0x236]==live[0x232]==live[0xbf0]==0:break
                    else:raise TimeoutError('No original active gameplay before level skip')
                    row['pairs'][-1]['native_fields_until_active_gameplay']=frame+1
                    keys(f'level{level:02}-F1-down',['F1']);until(trainer['SkipLevel'],timeout=30);keys(f'level{level:02}-F1-up')
                    until(0x5f0b,timeout=30)
                    row['pairs'][-1]['actual_F1_and_original_completion_commit']=True;save()
                until(0xab9,'ending-loaded-outside-timing');ram=v.memory(0,65535,'ram')
                row['ending_outside_measurement']=comparison('ending',ram,pinned)
                assert row['ending_outside_measurement']['matches_candidate_expected']
                until(0x73f9,'original-ending-entry-outside-timing')
                row['status']='pass'
            except BaseException as e:
                row['status']='fail';row['error']=repr(e);save();raise
            finally:
                row['closure']=v.close();row['source_image_unchanged']=sha(image.read_bytes())==report['image_sha256']
                row['private_media_final_sha256']=sha(media.read_bytes());save()
            assert row['closure'].get('process_closed') and not row['closure'].get('kill_used'), 'Owned VICE did not close normally'
            assert row['source_image_unchanged'], 'Pinned source image changed'
        aggregates=[]
        for level in range(1,13):
            values=[campaign['pairs'][level-1]['cycles'] for campaign in report['campaigns']]
            aggregates.append(dict(level=level,samples=len(values),cycles=values,median_cycles=statistics.median(values),
                worst_cycles=max(values),median_pal_seconds=statistics.median(values)/PAL_CPU_HZ,worst_pal_seconds=max(values)/PAL_CPU_HZ))
        totals=[sum(r['cycles'] for r in campaign['pairs']) for campaign in report['campaigns']]
        report.update(status='pass',levels=aggregates,total_pair_cycles=totals,
            total_pair_median_cycles=statistics.median(totals),total_pair_worst_cycles=max(totals),
            total_pair_median_pal_seconds=statistics.median(totals)/PAL_CPU_HZ,
            total_pair_worst_pal_seconds=max(totals)/PAL_CPU_HZ,
            all_24_level_resources_exact_in_each_campaign=True,
            all_owned_processes_closed_normally=all(c['closure'].get('process_closed') and not c['closure'].get('kill_used') for c in report['campaigns']),
            source_image_unchanged=sha(image.read_bytes())==report['image_sha256'],
            original_sources_unchanged=all(sha(Path(r['catalog_path']).read_bytes())==r['catalog_prg_sha256'] for r in pinned.values()))
        assert report['source_image_unchanged'] and report['original_sources_unchanged']
    except BaseException as e:report['status']='fail';report['error']=repr(e);raise
    finally:save()
    (out/'level-pairs.csv').write_text('level,samples,median_cycles,worst_cycles,median_pal_seconds,worst_pal_seconds\n'+
        ''.join(f"{r['level']},{r['samples']},{r['median_cycles']},{r['worst_cycles']},{r['median_pal_seconds']:.9f},{r['worst_pal_seconds']:.9f}\n" for r in report['levels']))
    print(json.dumps({k:report[k] for k in ('status','repeat','total_pair_median_pal_seconds','total_pair_worst_pal_seconds','all_24_level_resources_exact_in_each_campaign')},indent=2))

if __name__=='__main__':main()
