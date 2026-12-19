"""Native Covert SaveFile ABI + adapted Dali streaming qualification.

Actual BASIC/KERNAL LOAD establishes the selected boot device. Test code is
then injected deliberately; these are codec/loader fixtures, never gameplay.
All media are private copies and only their preallocated 1F file is saved.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import time

from hidden_vice import HiddenViceBinary

ROOT=Path(__file__).resolve().parents[1]
HERE=ROOT/'tests/combined-loader'
ACME=Path(r'C:\C64\Tools\acme\acme.exe')
C1541=Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\c1541.exe')
VICE=C1541.with_name('x64sc.exe')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(command,cwd):
    result=subprocess.run([str(item) for item in command],cwd=cwd,capture_output=True,text=True,timeout=120)
    if result.returncode:
        raise RuntimeError(result.stdout+result.stderr)
    return result.stdout+result.stderr


def read_disk(data):
    assert len(data)==174848
    def count(track):
        return 21 if track<=17 else 19 if track<=24 else 18 if track<=30 else 17
    def sector(track,number):
        assert 1<=track<=35 and 0<=number<count(track)
        at=(sum(count(t) for t in range(1,track))+number)*256
        return data[at:at+256]
    files={};visited=set();track,number=18,1
    while track:
        assert (track,number) not in visited
        visited.add((track,number));block=sector(track,number);track,number=block[:2]
        for offset in range(0,256,32):
            entry=block[offset:offset+32]
            if not entry[2]:
                continue
            name=entry[5:21].rstrip(b'\xa0').decode('ascii')
            t,s=entry[3:5];seen=set();payload=bytearray()
            while t:
                assert (t,s) not in seen
                seen.add((t,s));chunk=sector(t,s);t,s=chunk[:2]
                payload+=chunk[2:] if t else chunk[2:s+1]
            assert name not in files
            files[name]=bytes(payload)
    return files


def build_fixture(run_folder):
    folder=run_folder/'build';folder.mkdir(parents=True)
    backend_folder=ROOT/'build/game-backend'
    backend_manifest_bytes=(backend_folder/'manifest.json').read_bytes()
    backend=json.loads(backend_manifest_bytes)
    names=backend['symbols']
    full=(backend_folder/'backend.bin').read_bytes()
    assert sha(full)==backend['backend_sha256']
    resident=(backend_folder/'resident.bin').read_bytes()
    init=(backend_folder/'init.bin').read_bytes()
    assert resident==full[:256]
    assert init==full[names['InitLoader']-0x6500:]
    assert names['GetByte']==0x6506 and names['SaveFile']==0x6503
    assert names['InitLoader'] in (0x9000,0xa000) and names['loadBuffer']==0x6600
    assert names['GameResidentEnd']<=0x65ff
    (folder/'backend-manifest.json').write_bytes(backend_manifest_bytes)
    (folder/'resident.bin').write_bytes(resident)
    (folder/'init.bin').write_bytes(init)
    dali_folder=ROOT/'build/dali-stream/getbyte-6506'
    dali=json.loads((dali_folder/'manifest.json').read_text())
    assert dali['get_byte']==names['GetByte'] and dali['entry']==0x6188
    segments=[]
    for segment in dali['segments']:
        raw=(ROOT/segment['path']).read_bytes()
        assert sha(raw)==segment['prg_sha256']
        target=folder/Path(segment['path']).name
        target.write_bytes(raw)
        segments.append((segment['start'],raw[2:]))
    constants={'__INIT__':'InitLoader','__OPEN__':'OpenFile','__GETBYTE__':'GetByte',
               '__SAVE__':'SaveFile','__MODE__':'loaderMode','__BOOTDEVICE__':'GameBootDevice',
               '__FILEOPEN__':'fileOpen','__SRCL__':'zpSrcLo','__SRCH__':'zpSrcHi',
               '__COUNTL__':'zpBitsLo','__COUNTH__':'zpBitsHi'}
    source=(HERE/'fixture.asm').read_text()
    for token,name in constants.items():
        source=source.replace(token,f'${names[name]:04x}')
    (folder/'fixture-configured.asm').write_text(source)
    log=run([ACME,'-f','plain','-o','fixture.bin','-l','fixture.lbl','fixture-configured.asm'],folder)
    (folder/'assembly.log').write_text(log)
    fixture=(folder/'fixture.bin').read_bytes()
    symbols={key:int(value,16) for key,value in re.findall(r'^\s*(\w+)\s*=\s*\$([0-9a-fA-F]+)',
                                    (folder/'fixture.lbl').read_text(),re.M)}
    assert symbols['FixtureInit']==0x2000
    # A real KERNAL/BASIC load of this tiny BASIC program establishes $BA.
    boot=bytearray(0x2003-0x801)
    boot[:12]=bytes.fromhex('0b080a009e38313932000000')
    boot[0x2000-0x801:]=bytes.fromhex('4c0020')
    (folder/'device.prg').write_bytes(b'\x01\x08'+boot)
    study_bytes=(ROOT/'analysis/packing-study.json').read_bytes()
    study=json.loads(study_bytes)
    resources=[]
    for record in study['resources']:
        if record['destination']=='$0899':
            continue
        original=(ROOT/record['source']).read_bytes()
        packed=(ROOT/record['packed_path']).read_bytes()
        assert sha(original)==record['source_sha256'] and sha(packed)==record['packed_sha256']
        file_id=f'{len(resources):02X}'
        target=folder/f'{file_id}.packed'
        target.write_bytes(packed[2:])
        resources.append({**record,'file_id':file_id,'fixture_path':str(target),
                          'disk_file_sha256':sha(packed[2:]),'expected':original[2:]})
    assert len(resources)==27
    initial_hi=bytes((index*37+0x5a)&255 for index in range(241))
    saved_hi=bytes(((index*29+17)^(index>>3))&255 for index in range(241))
    original_save=b'\x0f\x67'+bytes([0xa5]*241)
    (folder/'1F.save').write_bytes(original_save)
    disk=folder/'combined-fixture.d64'
    command=[C1541,'-format','combined,ct','d64',disk,'-write',folder/'device.prg','device']
    for record in resources:
        # c1541 converts host lowercase names to the uppercase PETSCII bytes
        # generated by Covert; host uppercase letters become shifted PETSCII.
        command+=['-write',record['fixture_path'],record['file_id'].lower()]
    command+=['-write',folder/'1F.save','1f']
    (folder/'disk.log').write_text(run(command,folder))
    disk_files=read_disk(disk.read_bytes())
    assert all(disk_files[record['file_id']]==(ROOT/record['packed_path']).read_bytes()[2:] for record in resources)
    assert disk_files['1F']==original_save
    build_report={'scope':'Native combined-loader fixture, excludes full low core to avoid self-overwrite',
        'backend':backend,'backend_manifest_sha256':sha(backend_manifest_bytes),
        'resident_sha256':sha(resident),'init_sha256':sha(init),'dali':dali,
        'fixture_sha256':sha(fixture),'fixture_source_sha256':sha((HERE/'fixture.asm').read_bytes()),
        'symbols':symbols,'disk_sha256':sha(disk.read_bytes()),
        'packing_study_sha256':sha(study_bytes),
        'resources':[{key:value for key,value in record.items() if key!='expected'} for record in resources]}
    (folder/'manifest.json').write_text(json.dumps(build_report,indent=2)+'\n')
    return dict(folder=folder,disk=disk,manifest=build_report,resources=resources,
                fixture=fixture,resident=resident,init=init,segments=segments,
                symbols=symbols,backend_names=names,initial_hi=initial_hi,saved_hi=saved_hi)


def differences(before,after,start):
    return [{'address':f'{start+index:04x}','before':old,'after':new}
            for index,(old,new) in enumerate(zip(before,after)) if old!=new]


def native_case(built,run_folder,name,device,passive,force_kernal):
    folder=run_folder/name;folder.mkdir()
    media=folder/'working.d64';shutil.copyfile(built['disk'],media)
    before_disk=media.read_bytes();before_files=read_disk(before_disk)
    cli=['-drive8type','0','-drive9type','0','-drive10type','0','-drive11type','0',
         f'-drive{device}type','1541',f'-drive{device}truedrive',f'-{device}',str(media),
         '+autostart-handle-tde']
    if passive:
        cli += [f'-drive{passive}type','1541',f'-drive{passive}truedrive']
    report={'name':name,'device':device,'passive_device':passive,
            'force_kernal':force_kernal,'boot_device_method':'Actual BASIC/KERNAL LOAD DEVICE from selected device, then declared monitor injection of test code',
            'scope':'Native combined Covert/Dali file and save fixture, not game execution',
            'disk_sha256_before':sha(before_disk),'resources':[],'status':'running'}
    syms=built['symbols'];backend=built['backend_names']
    critical_pattern=bytes(((index*73+19)^(index>>2))&255 for index in range(128))
    hi_pattern=built['initial_hi']
    vice=HiddenViceBinary(VICE,folder/'vice.log',machine='pal',extra_cli=cli)
    def save():(folder/'result.json').write_text(json.dumps(report,indent=2)+'\n')
    def capture(label):
        ram=vice.memory(0,65535,'ram')
        (folder/(label+'-ram.bin')).write_bytes(ram)
        vice.snapshot(folder/(label+'.vsf'))
        return ram
    started=time.monotonic();save()
    try:
        with vice:
            for key,value in [('TrapDevice'+str(device),0),('Drive'+str(device)+'TrueEmulation',1),
                              ('AutostartHandleTrueDriveEmulation',0),('Speed',0)]:
                encoded=key.encode();vice.request(0x52,bytes([1,len(encoded)])+encoded+b'\4'+struct.pack('<I',value))
            vice.resume_until(0xa474,timeout=30)
            vice.key_buffer(f'LOAD"DEVICE",{device},1\rRUN\r'.encode('ascii'))
            vice.resume_until(0x2000,timeout=90)
            loaded=vice.memory(0x2000,0x2002,'ram')
            assert loaded==bytes.fromhex('4c0020')
            observed=vice.memory(0xba,0xba,'ram')[0]
            assert observed==device,('Actual KERNAL boot device differs',observed,device)
            report['actual_kernal_boot_device']=observed
            vice.write(0x2000,built['fixture'])
            vice.write(0x6500,built['resident'])
            vice.write(backend['InitLoader'],built['init'])
            for address,payload in built['segments']:
                vice.write(address,payload)
            vice.write(syms['FixtureForceKernal'],bytes([int(force_kernal)]))
            vice.set_registers(PC=syms['FixtureInit'])
            vice.resume_until_any([syms['FixtureInitDone'],syms['FixtureFailureLoop']],timeout=60)
            initial=capture('after-init')
            assert initial[syms['FixtureStatus']]==0x42
            actual_mode=initial[syms['FixtureMode']]
            assert actual_mode==(0 if force_kernal else 255),('Unexpected selected mode',actual_mode)
            assert initial[syms['FixtureActualDevice']]==device and initial[backend['GameBootDevice']]==device
            report['actual_mode']=actual_mode
            vice.write(0x200,critical_pattern)
            vice.write(0x670f,hi_pattern)
            previous_critical=critical_pattern
            previous_hi=hi_pattern
            for index,record in enumerate(built['resources']):
                destination=int(record['destination'][1:],16)
                expected=record['expected']
                vice.write(destination,bytes(value^255 for value in expected))
                vice.write(syms['FixtureFileID'],bytes([int(record['file_id'],16)]))
                vice.write(syms['FixtureStatus'],b'\0')
                vice.set_registers(PC=syms['FixtureLoad'])
                begin=time.monotonic()
                stopped=vice.resume_until_any([syms['FixtureLoadDone'],syms['FixtureFailureLoop']],timeout=90)
                ram=vice.memory(0,65535,'ram')
                actual=ram[destination:destination+len(expected)]
                critical=ram[0x200:0x280];hi=ram[0x670f:0x6800]
                item={'file_id':record['file_id'],'source':record['source'],
                      'packed_sha256':record['packed_sha256'],'destination':destination,
                      'payload_bytes':len(expected),'output_sha256':sha(actual),
                      'expected_sha256':sha(expected),'output_exact':actual==expected,
                      'wrapper_returned_success':stopped==syms['FixtureLoadDone'] and ram[syms['FixtureStatus']]==0x42,
                      'wrapper_return_carry_clear':not ram[syms['FixtureReturnedFlags']]&1,
                      'returned_port':ram[syms['FixtureReturnedPort']],
                      'current_kernal_device':ram[0xba],
                      'boot_device_preserved':ram[backend['GameBootDevice']]==device,
                      'critical_0200_027f_changes_from_pattern':differences(critical_pattern,critical,0x200),
                      'critical_0200_027f_changes_this_call':differences(previous_critical,critical,0x200),
                      'game_0200_0232_preserved':critical[:0x33]==critical_pattern[:0x33],
                      'highscore_670f_67ff_changes_from_pattern':differences(hi_pattern,hi,0x670f),
                      'highscore_changes_this_call':differences(previous_hi,hi,0x670f),
                      'wall_seconds':time.monotonic()-begin}
                report['resources'].append(item);save()
                previous_critical,previous_hi=critical,hi
                print(name,index+1,record['file_id'],'EXACT' if actual==expected else 'DIFF',
                      'critical_changes',len(item['critical_0200_027f_changes_from_pattern']),flush=True)
                assert item['output_exact'] and item['wrapper_returned_success'],item
                if index in (0,len(built['resources'])-1):
                    capture('first-load' if index==0 else 'all-loads')
            save_data=b'\x0f\x67'+built['saved_hi']
            vice.write(0x670d,save_data)
            before_save_critical=vice.memory(0x200,0x27f)
            vice.write(syms['FixtureStatus'],b'\0')
            vice.set_registers(PC=syms['FixtureSave'])
            stop=vice.resume_until_any([syms['FixtureSaveDone'],syms['FixtureFailureLoop']],timeout=90)
            assert stop==syms['FixtureSaveDone']
            saved_ram=capture('after-save')
            report['save']={'file_id':'1F','requested_bytes':243,
                           'expected_sha256':sha(save_data),'wrapper_returned_success':saved_ram[syms['FixtureStatus']]==0x42,
                           'source_ram_unchanged':saved_ram[0x670d:0x6800]==save_data,
                           'critical_changes_this_save':differences(before_save_critical,saved_ram[0x200:0x280],0x200),
                           'critical_changes_from_pattern':differences(critical_pattern,saved_ram[0x200:0x280],0x200)}
            # Let the final drive write complete before graceful emulator close.
            vice.request(0xaa);time.sleep(1);vice.registers()
            report['native_calls_complete']=True
    except BaseException as error:
        report['error']=repr(error);report['status']='fail'
        try:
            report['failure_registers']=vice.registers();capture('failure')
        except BaseException as extra:report['failure_capture_error']=repr(extra)
    finally:
        report['closure']=vice.close()
        report['elapsed_seconds']=time.monotonic()-started
        after_disk=media.read_bytes();report['disk_sha256_after']=sha(after_disk)
        if report.get('native_calls_complete'):
            after_files=read_disk(after_disk)
            expected_save=b'\x0f\x67'+built['saved_hi']
            report['save']['disk_file_bytes']=len(after_files.get('1F',b''))
            report['save']['disk_file_exact']=after_files.get('1F')==expected_save
            report['save']['all_other_files_unchanged']=all(after_files.get(key)==value for key,value in before_files.items() if key!='1F')
            report['save']['no_unexpected_file_names']=set(after_files)==set(before_files)
            report['checks']={
                'all_27_original_payloads_exact':len(report['resources'])==27 and all(x['output_exact'] for x in report['resources']),
                'all_critical_0200_027f_preserved':all(not x['critical_0200_027f_changes_from_pattern'] for x in report['resources']) and not report['save']['critical_changes_from_pattern'],
                'all_highscores_preserved_during_loads':all(not x['highscore_670f_67ff_changes_from_pattern'] for x in report['resources']),
                'all_boot_devices_preserved':all(x['boot_device_preserved'] and x['current_kernal_device']==device for x in report['resources']),
                'save_exact_and_other_files_unchanged':report['save']['disk_file_exact'] and report['save']['all_other_files_unchanged'] and report['save']['no_unexpected_file_names'],
                'emulator_closed':report['closure']['process_closed']}
            report['status']='pass' if all(report['checks'].values()) else 'fail'
        save()
    print(name,report['status'],flush=True)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id',default=time.strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--case',action='append',choices=['fast8','fast9passive8','kernal8','kernal9passive8'])
    args=parser.parse_args()
    folder=HERE/args.run_id;folder.mkdir(parents=True,exist_ok=False)
    built=build_fixture(folder)
    cases=[('fast8',8,None,False),('kernal8',8,None,True),
           ('fast9passive8',9,8,False),('kernal9passive8',9,8,True)]
    results=[]
    for name,device,passive,force in cases:
        if args.case and name not in args.case:
            continue
        results.append(native_case(built,folder,name,device,passive,force))
        (folder/'results.json').write_text(json.dumps(results,indent=2)+'\n')
    summary={'scope':'Native combined Covert/Dali 27-resource and preallocated-save matrix; no gameplay claim',
             'qualifier_sha256':sha(Path(__file__).read_bytes()),
             'build_manifest_sha256':sha((folder/'build/manifest.json').read_bytes()),
             'cases':{x['name']:x['status'] for x in results},
             'all_passed':all(x['status']=='pass' for x in results),
             'original_or_packed_resources_modified':False}
    for row in built['resources']:
        assert sha((ROOT/row['source']).read_bytes())==row['source_sha256']
        assert sha((ROOT/row['packed_path']).read_bytes())==row['packed_sha256']
    (folder/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2),flush=True)
    if not summary['all_passed']:
        raise SystemExit(1)


if __name__=='__main__':
    main()
