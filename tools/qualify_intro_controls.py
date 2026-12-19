"""Native, input-only qualification of the original intro's exit controls.

Every case really boots, selects SHOW, waits in the original presentation,
rejects neutral/non-Space/direction-only input, and exits with one selected
control. No C64 RAM/register or return-stack fixtures are injected. The matrix
uses private media and owns/closes only its VICE processes.
"""
from pathlib import Path
import argparse,concurrent.futures,hashlib,json,struct,sys

# Also supports the supplied isolated Windows Python runtime.
sys.path.insert(0,str(Path(__file__).resolve().parent))
from hidden_vice import HiddenViceBinary
from vice_binary import ViceBinary
from keyboard_snapshot import set_keys
from backend_contract import BackendContract
import qualify_levels
from qualify_levels import prepared_inputs,prepare_media,comparison
from run_buddy_tests import screenshot_png_stdlib
from vice_location import locate_vice

ROOT=Path(__file__).resolve().parents[1]
ViceBinary.screenshot=screenshot_png_stdlib

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def dump(path,value):Path(path).write_text(json.dumps(value,indent=2)+'\n')
def cia1_latches(path):
    raw=Path(path).read_bytes();marker=b'CIA1'+bytes(12);at=raw.find(marker)
    assert at>=0 and raw.find(marker,at+1)<0,'CIA1 snapshot module missing/ambiguous'
    assert raw[at+16:at+18]==bytes((2,5)),'CIA1 snapshot version is not validated 2.5'
    size=struct.unpack_from('<I',raw,at+18)[0];assert size>=26 and at+size<=len(raw)
    return dict(zip(('pra','prb','ddra','ddrb'),raw[at+22:at+26]))

def run_case(a,m,mraw,pinned):
    folder=a.folder.resolve();folder.mkdir(parents=True,exist_ok=False)
    image=a.image.resolve();digest=m['disk_sha256'];contract=BackendContract(m)
    f=m['frontend']['symbols'];wait=0xc77a;after_poll=wait+3
    media,media_receipt=prepare_media(image,folder,m,a.drive_type)
    initial_media=sha(media)
    report=dict(status='running',case=a.name,control=a.control,machine=a.machine,device=a.device,
        passive_device=a.passive,drive_type=a.drive_type,kernal=a.kernal,
        image=str(image),image_sha256=digest,source_sha256=digest,manifest_sha256=hashlib.sha256(mraw).hexdigest(),
        media=media_receipt,private_media_initial_sha256=initial_media,script_sha256=sha(__file__),
        scope='Actual BASIC/menu/intro/exit/title/F1/first-stage controls; emulated keyboard matrix and joysticks, not physical hardware',
        game_ram_writes=False,game_register_writes=False,events=[],inputs=[],checks={},negative_inputs=[],
        machine_state_observations=[],backend_contract=contract.describe())
    def save():dump(folder/'result.json',report)
    cli=['-drive8type','0','-drive9type','0','-drive10type','0','-drive11type','0',
         f'-drive{a.device}type',str(a.drive_type),f'-drive{a.device}truedrive',f'-{a.device}',str(media),'+autostart-handle-tde']
    if a.passive:cli += [f'-drive{a.passive}type','1541',f'-drive{a.passive}truedrive']
    v=HiddenViceBinary(a.vice,folder/'vice.log',machine=a.machine,extra_cli=cli)
    def resource(name,value):
        key=name.encode();v.request(0x52,bytes([1,len(key)])+key+b'\4'+struct.pack('<I',value))
    def io():
        # Never sweep/acknowledge CIA ICRs. These individual register reads
        # have no read-clear effect; timer/SID readback is not used as evidence.
        return {name:v.memory(address,address,'io')[0] for name,address in
            [('dc00',0xdc00),('dc01',0xdc01),('dc02',0xdc02),('dc03',0xdc03),
             ('d011',0xd011),('d016',0xd016),('d018',0xd018),('d015',0xd015),
             ('d020',0xd020),('d021',0xd021),('d01a',0xd01a),('dd00',0xdd00)]}
    def capture(label):
        ram=v.memory(0,65535,'ram');registers=v.registers();ports=io()
        (folder/(label+'.bin')).write_bytes(ram);v.snapshot(folder/(label+'.vsf'))
        ports['cia1_latches']=cia1_latches(folder/(label+'.vsf'))
        v.screenshot(folder/(label+'.png'))
        report['events'].append(dict(label=label,registers=registers,ram_sha256=hashlib.sha256(ram).hexdigest(),io=ports))
        save();return ram,registers,ports
    def until(pc,label=None,timeout=180):
        v.resume_until(pc,timeout)
        return capture(label) if label else None
    def keys(tag,names=()):report['inputs'].append(set_keys(v,folder,tag,names));save()
    def wait_poll():
        v.run_instructions(1);until(wait)
    def outputs_exact(actual,expected):
        return all(actual[k]==expected[k] for k in ('dc02','dc03')) and all(
            (actual[port]&expected[ddr])==(expected[port]&expected[ddr])
            for port,ddr in [('dc00','dc02'),('dc01','dc03')])
    def reject_input(label,batches,baseline,exit_watch):
        for _ in range(batches):
            v.run_instructions(65535)
            assert v.checkpoint_info(exit_watch)['hits']==0,(label,'Intro exited without a requested control')
        until(wait);state=io()
        assert state['dc02']==baseline['dc02'] and state['dc03']==baseline['dc03'],(label,'CIA DDR changed')
        report['negative_inputs'].append(dict(name=label,native_instructions=batches*65535,
             minimum_native_cpu_cycles=batches*65535*2,no_exit=True,ddr_exact=True,io=state));save()
    save()
    try:
        v.__enter__()
        for name in ('JoyPort1Device','JoyPort2Device'):resource(name,0)
        until(0xa474)
        v.key_buffer(f'LOAD"*",{a.device},1\rRUN\r'.encode())
        report['inputs'].append(dict(method='BASIC keyboard queue',text=f'LOAD"*",{a.device},1 / RUN'))
        ram,_,_=until(f['FrontendWait'],'trainer-defaults')
        assert ram[0x65f2:0x65ff]==bytes(13) and ram[f['GameBootDevice']]==a.device
        if a.kernal:
            keys('select-kernal',['8']);until(f['FrontendRender']);keys('select-kernal-release');until(f['FrontendWait'])
        keys('show-intro-start',['RETURN']);until(f['FrontendStartGame']);keys('show-intro-start-release')
        ram,before,baseline=until(wait,'original-intro-wait')
        assert ram[0x65fe]==0 and ram[f['GameBootDevice']]==a.device
        report['checks']['actual_show_intro_boot']=True
        intro=pinned['intro'];source_poll=0xb2c9
        off=source_poll-intro['address'];expected=intro['expected'][off:off+5]
        assert expected[0] in (0x20,0x4c),'Expected an original-derived exit helper hook at C77A'
        assert ram[wait:wait+5]==expected
        helper=int.from_bytes(expected[1:3],'little');helper_offset=helper-intro['address']
        assert ram[helper:helper+9]==intro['expected'][helper_offset:helper_offset+9]
        assert ram[helper:helper+9]==bytes.fromhex('ad00dc2d01dc291060'),'Expected the no-CIA-write exit helper'
        report['intro_hook']=dict(address=wait,source_address=source_poll,bytes=expected.hex(),target=helper,return_pc=after_poll)
        report['checks']['minimal_intro_helper_reads_cia_without_writes']=True
        irq_vector=0x314 if before['01']&2 else 0xfffe
        irq=ram[irq_vector]|ram[irq_vector+1]<<8
        irq_source=irq if intro['address']<=irq<intro['address']+len(intro['expected']) else irq-0xb993+0xa4e2
        assert intro['address']<=irq_source<intro['address']+len(intro['expected']),('IRQ is outside original intro/copy',hex(irq))
        irq_offset=irq_source-intro['address']
        assert ram[irq:irq+16]==intro['expected'][irq_offset:irq_offset+16],'Relocated original IRQ code differs'
        exit_watch=v.checkpoint(0x64c7,stop=False,operation=4)
        irq_watch=v.checkpoint(irq,stop=False,operation=4)
        sid_watch=v.checkpoint(0xd400,0xd7ff,stop=False,operation=2)
        vic_watch=v.checkpoint(0xd000,0xd02e,stop=False,operation=2)
        reject_input('neutral',8,baseline,exit_watch)
        for key in ('1','N'):
            keys('negative-key-'+key,[key]);reject_input('non-Space '+key,2,baseline,exit_watch)
            keys('negative-key-'+key+'-release');wait_poll();restored=io()
            assert outputs_exact(restored,baseline),('CIA outputs changed after key release',key,baseline,restored)
        for port in (0,1):
            resource('JoyPort'+str(port+1)+'Device',37);v.joystick(port,254)
            report['inputs'].append(dict(port=port+1,action='direction-only up',value=254))
            reject_input('port'+str(port+1)+' direction without fire',2,baseline,exit_watch)
            v.joystick(port,255);resource('JoyPort'+str(port+1)+'Device',0);wait_poll();restored=io()
            assert outputs_exact(restored,baseline),('CIA outputs changed after direction release',port,baseline,restored)
        irq_hits=v.checkpoint_info(irq_watch)['hits'];sid_hits=v.checkpoint_info(sid_watch)['hits']
        vic_hits=v.checkpoint_info(vic_watch)['hits']
        assert irq_hits>0 and vic_hits>0,('Original intro IRQ/VIC activity stopped',irq_hits,vic_hits)
        for ident in (irq_watch,sid_watch,vic_watch):v.delete_checkpoint(ident)
        ram,pre_poll,neutral_io=until(wait,'neutral-and-negative-inputs-complete')
        assert outputs_exact(neutral_io,baseline)
        report['intro_activity']=dict(irq_entry=irq,irq_executions=irq_hits,sid_register_writes=sid_hits,vic_register_writes=vic_hits,
             irq_source_address=irq_source,irq_first_16_bytes_exact=True,
             scope='Native original IRQ/VIC activity; SID writes are observed, not required. The original presentation IRQ is a sprite/scroller routine, not a continuous music player; no waveform assertion')
        report['checks']['neutral_nonspace_and_directions_do_not_exit']=True
        report['checks']['released_negative_inputs_restore_cia_state']=True
        report['checks']['original_intro_irq_remains_active']=True
        report['checks']['original_intro_vic_updates_remain_active']=True
        assert any(row['io']['d011']&0x10 for row in report['negative_inputs'])
        report['checks']['original_intro_display_remains_enabled']=True
        if a.control=='space':keys('positive-Space-held',['SPACE'])
        else:
            port=0 if a.control=='port1' else 1
            resource('JoyPort'+str(port+1)+'Device',37);v.joystick(port,239)
            report['inputs'].append(dict(port=port+1,action='fire held',value=239))
        until(after_poll,'accepted-control-poll-return')
        accepted=v.registers();held_io=io()
        held_io['cia1_latches']=report['events'][-1]['io']['cia1_latches']
        assert accepted['A']&0x10==0,'Selected held control was not accepted'
        assert all(accepted[k]==pre_poll[k] for k in ('X','Y','SP','01')),(pre_poll,accepted)
        assert accepted['FL']&0x7d==pre_poll['FL']&0x7d,'Exit poll changed flags other than original N/Z'
        assert held_io['dc02']==baseline['dc02'] and held_io['dc03']==baseline['dc03']
        assert held_io['cia1_latches']==baseline['cia1_latches'],'Exit poll changed CIA1 output/DDR latches'
        report['machine_state_observations'].append(dict(stage='accepted held input',before=pre_poll,after=accepted,
            neutral_io=baseline,held_io=held_io,cia1_latches_exact=True,
            pin_observation_scope='DC00/DC01 pins may change with external input; internal PRA/PRB/DDRA/DDRB are compared from CIA1 snapshot payload'))
        report['checks']['held_selected_control_accepted_and_poll_state_preserved']=True
        keys('positive-input-key-release')
        for port in (0,1):
            v.joystick(port,255);resource('JoyPort'+str(port+1)+'Device',0)
        until(0x64c7,'original-intro-return')
        assert v.checkpoint_info(exit_watch)['hits']==1
        report['checks']['input_released_and_intro_exits_once']=True
        ram,_,_=until(0x899,'game-entry')
        high=comparison('game-core-high',ram,pinned);assert high['matches_candidate_expected']
        report['high_core']=high
        report['backend_runtime']=contract.check(ram,'kernal' if a.kernal else 'fast',a.device)
        report['checks']['selected_backend_and_high_core_exact']=True
        until(0x6d1d,'original-title')
        keys('title-F1',['F1']);until(0x8f0,'title-mode-selected');keys('title-F1-release')
        ram,_,_=until(0x923,'original-level01-loaded')
        assert ram[0x200]==0
        pairs=[comparison('level01-'+part,ram,pinned) for part in ('main','companion')]
        assert all(row['matches_candidate_expected'] for row in pairs)
        report['first_level_resources']=pairs
        report['checks']['original_title_F1_and_both_level01_resources_exact']=True
        for _ in range(3):
            until(0xf41);v.run_instructions(65535)
        ram,_,_=capture('ordinary-gameplay-sample')
        assert ram[0x200]==0 and v.checkpoint_info(exit_watch)['hits']==1
        v.delete_checkpoint(exit_watch)
        report['checks']['ordinary_gameplay_continues_without_extra_intro_exit']=True
        report['status']='pass'
    except BaseException as error:
        report.update(status='fail',error=repr(error))
        try:
            if v.sock:capture('failure')
        except BaseException:pass
    finally:
        report['closure']=v.close()
        report['input_image_unchanged']=report['source_image_unchanged']=sha(image)==digest
        report['private_media_final_sha256']=sha(media)
        report['checks']['private_media_unchanged']=sha(media)==initial_media
        report['checks']['source_image_unchanged']=report['source_image_unchanged']
        report['checks']['owned_process_closed_normally']=bool(report['closure'].get('process_closed') and not report['closure'].get('kill_used'))
        if report['status']=='pass' and not all(report['checks'].values()):report['status']='fail'
        save()
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--image',type=Path,required=True);p.add_argument('--manifest',type=Path)
    p.add_argument('--vice',type=Path);p.add_argument('--folder',type=Path);p.add_argument('--out',type=Path)
    p.add_argument('--matrix',action='store_true');p.add_argument('--jobs',type=int,choices=range(1,4),default=2)
    p.add_argument('--control',choices=['space','port1','port2'],default='space')
    p.add_argument('--machine',choices=['pal','ntsc'],default='pal');p.add_argument('--device',type=int,choices=range(8,12),default=8)
    p.add_argument('--passive',type=int,choices=range(8,12));p.add_argument('--kernal',action='store_true')
    p.add_argument('--drive-type',type=int,choices=[1541,1581],default=1541)
    a=p.parse_args();a.image=a.image.resolve();mp=(a.manifest or a.image.parent/'manifest-auto.json').resolve()
    m,mraw,pinned=prepared_inputs(a.image,mp)
    a.vice=locate_vice(a.vice,ROOT,prompt=False,require_c1541=a.matrix or a.drive_type==1581)
    qualify_levels.C1541=a.vice.with_name('c1541.exe')
    if not a.matrix:
        assert a.folder,'--folder is required for one case'
        a.name=a.control;report=run_case(a,m,mraw,pinned)
        print(json.dumps(dict(status=report['status'],case=report['case'],folder=str(a.folder)),indent=2))
        if report['status']!='pass':raise SystemExit(1)
        return
    assert a.out,'--out is required for the matrix'
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    cases=[]
    for name,control,machine,device,passive,kernal,drive in [
        ('pal8-space','space','pal',8,None,False,1541),('pal8-port1','port1','pal',8,None,False,1541),
        ('pal8-port2','port2','pal',8,None,False,1541),('ntsc8-space','space','ntsc',8,None,False,1541),
        ('ntsc8-port2','port2','ntsc',8,None,False,1541),('kernal9-space','space','pal',9,8,True,1541),
        ('1581-port2','port2','pal',8,None,False,1581)]:
        case=argparse.Namespace(**vars(a));case.name=name;case.control=control;case.machine=machine;case.device=device
        case.passive=passive;case.kernal=kernal;case.drive_type=drive;case.folder=out/name;cases.append(case)
    summary=dict(status='running',image=str(a.image),image_sha256=m['disk_sha256'],manifest_sha256=hashlib.sha256(mraw).hexdigest(),
        cases=[],scope=__doc__,game_ram_writes=False,game_register_writes=False,physical_hardware_tested=False)
    dump(out/'SUMMARY.json',summary)
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as pool:
        work={pool.submit(run_case,case,m,mraw,pinned):case for case in cases}
        for future in concurrent.futures.as_completed(work):
            case=work[future]
            try:
                report=future.result();proof=case.folder/'result.json'
                row=dict(name=case.name,status=report['status'],evidence=str(proof),proof_sha256=sha(proof),
                    checks=report['checks'],closure=report['closure'])
            except BaseException as error:row=dict(name=case.name,status='fail',error=repr(error))
            summary['cases'].append(row);dump(out/'SUMMARY.json',summary);print(case.name,row['status'],flush=True)
    summary['source_image_unchanged']=sha(a.image)==m['disk_sha256']
    summary['all_owned_processes_closed_normally']=all(row.get('closure',{}).get('process_closed') and not row.get('closure',{}).get('kill_used') for row in summary['cases'])
    summary['status']='pass' if summary['source_image_unchanged'] and summary['all_owned_processes_closed_normally'] and all(row['status']=='pass' for row in summary['cases']) else 'fail'
    dump(out/'SUMMARY.json',summary)
    print(json.dumps(dict(status=summary['status'],cases=len(summary['cases']),summary=str(out/'SUMMARY.json')),indent=2))
    if summary['status']!='pass':raise SystemExit(1)

if __name__=='__main__':main()
