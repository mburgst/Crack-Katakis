"""Measure real BASIC boot to the trainer using stopped VICE CPU clocks.

No C64 RAM/register changes or synthetic loader calls. RAM reads explicitly
select the RAM bank; only harmless individual display/IEC port reads use I/O.
"""
from pathlib import Path
import argparse,hashlib,json,shutil,struct,sys
from hidden_vice import HiddenViceBinary
from keyboard_snapshot import set_keys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'benchmarks'))
from timing import take_clock

def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--image',type=Path,default=ROOT/'build/frozen-krill-v01/katakis-auto.d64')
    p.add_argument('--manifest',type=Path)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--vice',type=Path,default=Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe'))
    p.add_argument('--device',type=int,default=8,choices=range(8,12))
    p.add_argument('--onefile',action='store_true',help='Assert that only the bootstrap is loaded before the trainer appears')
    p.add_argument('--preview-ending',action='store_true',help='Trace native E-preview and CPU accesses to the proposed ending cache')
    a=p.parse_args();image=a.image.resolve();mp=(a.manifest or image.parent/'manifest-auto.json').resolve()
    m=json.loads(mp.read_text());assert sha(image)==m['disk_sha256']
    out=a.out.resolve();out.mkdir(parents=True,exist_ok=False)
    media=out/'working.d64';shutil.copyfile(image,media)
    f=m['frontend']['symbols'];b=m['backend']['symbols']
    report=dict(status='running',image=str(image),image_sha256=sha(image),manifest_sha256=sha(mp),
                device=a.device,pal_cpu_hz=985248,emulated_cpu_cycles=True,host_warp_time_used=False,
                game_ram_writes=False,game_register_writes=False,script_sha256=sha(__file__),events=[],loads=[],inputs=[])
    def save():(out/'result.json').write_text(json.dumps(report,indent=2)+'\n')
    cli=['-drive8type','0','-drive9type','0',f'-drive{a.device}type','1541',f'-drive{a.device}truedrive',
         f'-{a.device}',str(media),'+autostart-handle-tde']
    v=HiddenViceBinary(a.vice,out/'vice.log',extra_cli=cli)
    def capture(label,pixels=False):
        regs=v.registers();clock=take_clock(v,out/(label+'.vsf'))
        row=dict(label=label,pc=regs['PC'],clock=clock,cpu_port=regs['01'],registers=regs,
                 display={n:v.memory(at,at,'io')[0] for n,at in [('d011',0xd011),('d016',0xd016),('d018',0xd018),('d020',0xd020),('d021',0xd021),('dd00',0xdd00)]})
        if report['events']:
            row['cycles_since_previous']=clock-report['events'][-1]['clock']
            row['pal_seconds_since_previous']=row['cycles_since_previous']/985248
        ram=v.memory(0,65535,'ram');(out/(label+'.bin')).write_bytes(ram)
        row['ram_sha256']=hashlib.sha256(ram).hexdigest()
        if pixels:v.screenshot(out/(label+'.png'))
        report['events'].append(row);save();print(label,hex(regs['PC']),clock,flush=True)
        return ram,row
    def until(pc,label,pixels=False,timeout=180):
        v.resume_until(pc,timeout);return capture(label,pixels)
    def complete_menu_scanout(label):
        def raster():return v.memory(0xd012,0xd012,'io')[0]|((v.memory(0xd011,0xd011,'io')[0]&0x80)<<1)
        previous=raster();wraps=0
        for polls in range(4000):
            v.run_instructions(1);v.resume_until(f['FrontendWait'],30)
            line=raster()
            if line<previous:wraps+=1
            previous=line
            if wraps==2:break
        else:raise TimeoutError('Native menu did not span two PAL raster wraps')
        ram,row=capture(label,True)
        return ram,row,polls+1
    def load(label,paused=False,api='kernal'):
        ram,row=capture(label+'-entry',True) if paused else until(0xffd5,label+'-entry',True)
        if api=='kernal':
            length=ram[0xb7];pointer=ram[0xbb]|ram[0xbc]<<8
            name=bytes(ram[(pointer+i)&65535] for i in range(length)).decode('latin1')
        else:name=f"{row['registers']['A']:02X}"
        sp=row['registers']['SP'];ret=((ram[0x100+((sp+1)&255)]|ram[0x100+((sp+2)&255)]<<8)+1)&65535
        record=dict(name=name,api=api,device=ram[0xba] if api=='kernal' else ram[b['GameBootDevice']],
                    secondary=ram[0xb9] if api=='kernal' else None,entry_clock=row['clock'],return_pc=ret)
        report['loads'].append(record);save()
        _,end=until(ret,label+'-return',True)
        record.update(return_clock=end['clock'],cycles=end['clock']-row['clock'],pal_seconds=(end['clock']-row['clock'])/985248)
        save()
    save()
    try:
        v.__enter__();until(0xa474,'basic-ready')
        v.key_buffer(f'LOAD"*",{a.device},1\rRUN\r'.encode())
        load('basic-load')
        until(0x080d,'sfx-entry',True)
        until(f['FrontendEntry'],'frontend-entry',True)
        until(f['FrontendCold'],'frontend-cold')
        points={}
        for table,name,label in [(f,'ColdLoadInstaller','cold-installer-entry'),
          (f,'MemoryOnlyDecomp','installer-decompress'),(b,'InitLoader','loader-init'),
          (b,'ReleaseBus','release-bus'),(b,'BusReleased','bus-released'),
          (b,'DetectVideo','video-detect'),(b,'install','native-install'),
          (b,'SetMode','runtime-selected'),(f,'FrontendReenterActual','trainer-screen-init'),
          (f,'FrontendWait','trainer-input-ready')]:
            if name in table:points[table[name]]=label
        while True:
            watches=[0xffd5,b['BackendLoadRaw'],b['BackendLoadPacked'],*points]
            stopped=v.resume_until_any(watches,180)
            if stopped==0xffd5:load('cold-kernal-load-'+str(len(report['loads'])),True)
            elif stopped in (b['BackendLoadRaw'],b['BackendLoadPacked']):
                load('cold-backend-load-'+str(len(report['loads'])),True,
                     'backend-raw' if stopped==b['BackendLoadRaw'] else 'backend-packed')
            else:
                label=points.pop(stopped);capture(label,True)
                if label=='trainer-input-ready':break
        # Poll the unmodified native input loop until two raster wraps. This
        # observes a complete post-draw PAL scanout instead of treating the
        # final screen-RAM store as immediate visible output.
        _,visible,polls=complete_menu_scanout('trainer-complete-scanout')
        report['menu_visible_observation']=dict(method='Two observed raster wraps in the native input loop; full post-draw scanout',
            clock=visible['clock'],native_polls=polls,raster_wraps=2,
            display_enabled=bool(visible['display']['d011']&0x10),
            visible_upper_bound_not_first_pixel=True)
        if a.onefile:assert len(report['loads'])==1,report['loads']
        report['status']='pass'
        start=next(r['clock'] for r in report['events'] if r['label']=='sfx-entry')
        end=next(r['clock'] for r in report['events'] if r['label']=='trainer-input-ready')
        report.update(run_to_menu_cycles=end-start,run_to_menu_pal_seconds=(end-start)/985248)
        report['run_to_menu_visible_upper_bound_pal_seconds']=(visible['clock']-start)/985248
        report['initial_load_to_menu_pal_seconds']=(end-report['loads'][0]['entry_clock'])/985248
        report['initial_load_to_menu_visible_upper_bound_pal_seconds']=(visible['clock']-report['loads'][0]['entry_clock'])/985248
        report['cold_loads']=list(report['loads'])
        report['cold_load_count']=len(report['cold_loads'])
        if a.preview_ending:
            report['inputs'].append(set_keys(v,out,'preview-E-down',['E']))
            until(f['PreviewEnding'],'ending-preview-accepted')
            report['inputs'].append(set_keys(v,out,'preview-E-up',[]))
            while True:
                pc=v.resume_until_any([0xffd5,b['BackendLoadRaw'],b['BackendLoadPacked'],0x73f9],180)
                if pc==0x73f9:break
                api='kernal' if pc==0xffd5 else 'backend-raw' if pc==b['BackendLoadRaw'] else 'backend-packed'
                load('ending-load-'+str(len(report['loads'])),True,api)
            header,entry=capture('original-ending-entry',True)
            watches={name:v.checkpoint(0x6800,0x73f8,stop=False,operation=op)
                     for name,op in [('read',1),('write',2),('execute',4)]}
            score_watches={name:v.checkpoint(0x670d,0x67ff,stop=False,operation=op)
                           for name,op in [('read',1),('write',2),('execute',4)]}
            until(0x83ab,'original-ending-final-fire',True,180)
            hits={name:v.checkpoint_info(ident)['hits'] for name,ident in watches.items()}
            score_hits={name:v.checkpoint_info(ident)['hits'] for name,ident in score_watches.items()}
            for ident in watches.values():v.delete_checkpoint(ident)
            for ident in score_watches.values():v.delete_checkpoint(ident)
            final=v.memory(0,65535,'ram')
            report['ending_cache_cpu_access_proof']=dict(start=0x6800,end=0x73f8,hits=hits,
                all_zero=not any(hits.values()),bytes_unchanged=header[0x6800:0x73f9]==final[0x6800:0x73f9],
                scope='CPU accesses after actual ending entry through original final-fire wait; VIC DMA needs separate bank/layout proof')
            report['ending_score_cpu_access_proof']=dict(start=0x670d,end=0x67ff,hits=score_hits,
                all_zero=not any(score_hits.values()),bytes_unchanged=header[0x670d:0x6800]==final[0x670d:0x6800],
                scope='Score RAM accesses during actual ending; excludes loader and return helper')
            preview=next(r['clock'] for r in report['events'] if r['label']=='ending-preview-accepted')
            report['ending_preview_to_entry_pal_seconds']=(entry['clock']-preview)/985248
            report['ending_preview_loads']=report['loads'][len(report['cold_loads']):]
            disk_watches={name:v.checkpoint(pc,stop=False,operation=4) for name,pc in
                [('kernal',0xffd5),('backend-raw',b['BackendLoadRaw']),('backend-packed',b['BackendLoadPacked'])]}
            start_return=report['events'][-1]['clock']
            def resource(name,value):
                key=name.encode();v.request(0x52,bytes([1,len(key)])+key+b'\4'+struct.pack('<I',value))
            resource('JoyPort2Device',37);v.joystick(1,239)
            report['inputs'].append(dict(port=2,action='fresh fire',value=239))
            bridge=m.get('ending_menu_return',{}).get('helper_address',0x917)
            until(bridge,'ending-return-bridge',True,60)
            v.joystick(1,255);resource('JoyPort2Device',0)
            until(0xc003,'ending-return-menu-overlay',True,180)
            disk_hits={name:v.checkpoint_info(ident)['hits'] for name,ident in disk_watches.items()}
            for ident in disk_watches.values():v.delete_checkpoint(ident)
            returned,ready=until(f['FrontendWait'],'ending-return-menu-ready',True,90)
            scanned,shown,_=complete_menu_scanout('ending-return-menu-visible')
            options_exact=returned[0x65f2:0x65ff]==header[0x65f2:0x65ff]
            scores_exact=returned[0x670d:0x6800]==header[0x670d:0x6800]
            assert options_exact and scores_exact
            same_pixels=sha(out/'trainer-complete-scanout.png')==sha(out/'ending-return-menu-visible.png')
            if m.get('combined_ending_menu'):assert same_pixels,'Returned menu pixels differ from the cold menu'
            if m.get('combined_ending_menu'):assert not any(disk_hits.values()),disk_hits
            report['ending_return']=dict(disk_call_hits=disk_hits,
                disk_requests=[name for name,hits in disk_hits.items() for _ in range(hits)],
                menu_ready=True,menu_visible=True,options_exact=True,scores_exact=True,
                same_pixels_as_cold_menu=same_pixels,
                cold_menu_png_sha256=sha(out/'trainer-complete-scanout.png'),
                returned_menu_png_sha256=sha(out/'ending-return-menu-visible.png'),
                pal_seconds_to_ready=(ready['clock']-start_return)/985248,
                pal_seconds_to_visible_upper_bound=(shown['clock']-start_return)/985248,
                start_clock=start_return,ready_clock=ready['clock'],visible_clock=shown['clock'],
                boot_device_exact=returned[b['GameBootDevice']]==a.device)
            save()
    except BaseException as e:
        report.update(status='fail',error=repr(e))
        try:
            if v.sock:capture('failure',True)
        except BaseException:pass
        raise
    finally:
        report['closure']=v.close();report['source_image_unchanged']=sha(image)==m['disk_sha256'];save()
    print(json.dumps(dict(status=report['status'],run_to_menu_pal_seconds=report['run_to_menu_pal_seconds'],loads=report['loads']),indent=2))

if __name__=='__main__':main()
