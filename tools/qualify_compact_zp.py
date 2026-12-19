"""Prove the proposed uncached $10-$8F zero-page range survives native I/O.

Reuses the combined native Covert/Dali fixture without changing it or any game
patch. A distinct guard is injected after Init, then checked after every actual
load, SaveFile and final idle period. This is not a game-playthrough proof.
"""
import argparse
import hashlib
import json
from pathlib import Path
import time

import qualify_combined_loader as combined
from hidden_vice import HiddenViceBinary

ROOT=Path(__file__).resolve().parents[1]
HERE=ROOT/'tests/compact-zp'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def changed(before,after):
    return [{'address':f'{0x10+index:02x}','before':old,'after':new}
            for index,(old,new) in enumerate(zip(before,after)) if old!=new]


def guarded_case(built,folder,name,device,passive,force_kernal,index):
    pattern=bytes(((offset*73+0x31+index*29)^(offset>>2))&255 for offset in range(128))
    syms=built['symbols']
    evidence={'guard_range':'0010-008f','guard_bytes':128,'pattern_hex':pattern.hex(),
              'pattern_sha256':sha(pattern),'injection':'After actual Init returns; before any resource load',
              'initialised':False,'calls':[],'final_guard':None}

    class GuardedVice(HiddenViceBinary):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,**kwargs)
            self.compact_guard_started=False
            self.compact_phase=None

        def set_registers(self,**values):
            pc=values.get('PC')
            if pc==syms['FixtureLoad']:
                self.compact_phase='load'
            elif pc==syms['FixtureSave']:
                self.compact_phase='save'
            return super().set_registers(**values)

        def resume_until_any(self,addresses,timeout=30):
            stopped=super().resume_until_any(addresses,timeout)
            if stopped==syms['FixtureInitDone'] and not self.compact_guard_started:
                super().write(0x10,pattern,bank='ram')
                assert super().memory(0x10,0x8f,'ram')==pattern
                self.compact_guard_started=True
                evidence['initialised']=True
                evidence['actual_post_init_registers']=super().registers()
            elif self.compact_guard_started and stopped in [syms['FixtureLoadDone'],syms['FixtureSaveDone']]:
                actual=super().memory(0x10,0x8f,'ram')
                phase=self.compact_phase
                file_id='1F' if phase=='save' else f'{super().memory(syms["FixtureFileID"],syms["FixtureFileID"],"ram")[0]:02X}'
                row={'operation':phase,'file_id':file_id,'guard_sha256':sha(actual),
                     'unchanged':actual==pattern,'changed_addresses':changed(pattern,actual)}
                evidence['calls'].append(row)
                if actual!=pattern:
                    raise AssertionError('Live zero page changed: '+repr(row))
            return stopped

        def close(self):
            if getattr(self,'compact_guard_started',False) and getattr(self,'sock',None):
                try:
                    actual=super().memory(0x10,0x8f,'ram')
                    evidence['final_guard']={'unchanged':actual==pattern,
                                            'sha256':sha(actual),'changed_addresses':changed(pattern,actual)}
                except BaseException as error:
                    evidence['final_guard_error']=repr(error)
            return super().close()

    combined.HiddenViceBinary=GuardedVice
    result=combined.native_case(built,folder,name,device,passive,force_kernal)
    checks={
        'guard_injected_after_init':evidence['initialised'],
        'all_27_loads_checked':sum(x['operation']=='load' for x in evidence['calls'])==27,
        'save_checked':sum(x['operation']=='save' for x in evidence['calls'])==1,
        'all_calls_preserve_10_8f':all(x['unchanged'] for x in evidence['calls']),
        'final_idle_preserves_guard':bool(evidence['final_guard'] and evidence['final_guard']['unchanged']),
        'all_27_original_payloads_exact':result.get('checks',{}).get('all_27_original_payloads_exact',False),
        'highscores_preserved_during_loads':result.get('checks',{}).get('all_highscores_preserved_during_loads',False),
        'boot_device_preserved':result.get('checks',{}).get('all_boot_devices_preserved',False),
        'save_exact_other_files_unchanged':result.get('checks',{}).get('save_exact_and_other_files_unchanged',False),
        'owned_emulator_closed':result.get('closure',{}).get('process_closed',False)}
    compact={'name':name,'device':device,'passive_device':passive,'force_kernal':force_kernal,
             'scope':'Uncached live zero-page guard around actual native Covert/Dali load/save calls',
             'base_fixture_status':result['status'],
             'base_fixture_page2_note':'KERNAL modes may change LAT/FAT/SAT; this independent test qualifies only $10-$8f, while retaining payload/save/device checks',
             'guard':evidence,'checks':checks,'pass':all(checks.values()),
             'base_receipt_sha256':sha((folder/name/'result.json').read_bytes())}
    (folder/name/'compact-zp.json').write_text(json.dumps(compact,indent=2)+'\n')
    print('COMPACT ZP',name,'PASS' if compact['pass'] else 'FAIL',flush=True)
    return compact


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id',default=time.strftime('%Y%m%d-%H%M%S'))
    parser.add_argument('--case',action='append',choices=['fast8','kernal8','fast9passive8','kernal9passive8'])
    args=parser.parse_args()
    folder=HERE/args.run_id;folder.mkdir(parents=True,exist_ok=False)
    built=combined.build_fixture(folder)
    (folder/'qualify_compact_zp-source.py').write_bytes(Path(__file__).read_bytes())
    (folder/'combined-fixture-source.py').write_bytes(Path(combined.__file__).read_bytes())
    report={'scope':'Native emulator qualification of live zero page $10-$8f around combined backend and SaveFile',
            'qualifier_sha256':sha(Path(__file__).read_bytes()),
            'combined_qualifier_sha256':sha(Path(combined.__file__).read_bytes()),
            'backend_sha256':built['manifest']['backend']['backend_sha256'],
            'resident_sha256':built['manifest']['resident_sha256'],
            'init_sha256':built['manifest']['init_sha256'],
            'production_dali_build':built['manifest']['dali'],
            'game_patches_changed':False,'cases':[],'status':'running'}
    def save():(folder/'summary.json').write_text(json.dumps(report,indent=2)+'\n')
    save()
    cases=[('fast8',8,None,False),('kernal8',8,None,True),
           ('fast9passive8',9,8,False),('kernal9passive8',9,8,True)]
    for index,(name,device,passive,force) in enumerate(cases):
        if args.case and name not in args.case:
            continue
        report['cases'].append(guarded_case(built,folder,name,device,passive,force,index))
        save()
    for record in built['resources']:
        assert sha((ROOT/record['source']).read_bytes())==record['source_sha256']
        assert sha((ROOT/record['packed_path']).read_bytes())==record['packed_sha256']
    report['original_and_packed_inputs_unchanged']=True
    report['all_requested_cases_pass']=all(x['pass'] for x in report['cases'])
    report['status']='pass' if report['all_requested_cases_pass'] else 'fail'
    save()
    print(json.dumps({'status':report['status'],'cases':{x['name']:x['pass'] for x in report['cases']}},indent=2),flush=True)
    if not report['all_requested_cases_pass']:
        raise SystemExit(1)


if __name__=='__main__':
    main()
