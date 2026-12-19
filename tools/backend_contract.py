"""Strict, manifest-driven runtime selection checks for native game probes.

The original Covert manifest predates this descriptor and keeps its historical
entry-JMP checks. New backends must declare stable, actual runtime signatures,
so setting a UI/report mode flag alone cannot satisfy a loader-selection gate.
"""
from copy import deepcopy


def number(value):
    if isinstance(value,int):return value
    if isinstance(value,str):
        value=value.strip()
        if value.startswith('$'):return int(value[1:],16)
        try:return int(value,0)
        except ValueError:return int(value,16)
    raise ValueError('Expected an integer address/value, got '+repr(value))


class BackendContract:
    def __init__(self,manifest,symbols=None):
        backend=manifest.get('backend',{})
        self.symbols=symbols or backend.get('symbols',{})
        self.kind=backend.get('kind','covert-bitops-v3')
        self.mode_address=number(self.symbols['loaderMode'])
        self.boot_device_address=number(self.symbols['GameBootDevice'])
        self.save_result_address=number(backend.get('save_result_address',0x65fc))
        self.mode_values={key:number(value) for key,value in backend.get('mode_values',{'fast':255,'kernal':0}).items()}
        if not {'fast','kernal'}<=self.mode_values.keys():raise ValueError('Both logical fast and kernal modes are required')
        if any(not 0<=v<=255 for v in self.mode_values.values()):raise ValueError('Mode value is not a byte')
        self.signatures=deepcopy(backend.get('runtime_signatures'))
        if self.signatures is None:
            if not self.kind.lower().startswith('covert'):
                raise ValueError('Backend '+self.kind+' must declare actual runtime_signatures')
            self.signatures={mode:[dict(address=0x6500,bytes_hex=(b'\x4c'+number(self.symbols[target]).to_bytes(2,'little')).hex(),
                name='Historical Covert OpenFile dispatch to '+target)]
                for mode,target in (('fast','FastOpen'),('kernal','SlowOpen'))}
        for mode in ('fast','kernal'):
            if not self.signatures.get(mode):raise ValueError('Missing actual runtime signatures for '+mode)
            for row in self.signatures[mode]:
                row['address']=number(row['address'])
                raw=bytes.fromhex(row['bytes_hex'])
                if not raw or not 0<=row['address']<=65536-len(raw):raise ValueError('Invalid runtime signature span')
                row['bytes_hex']=raw.hex()
        for address in (self.mode_address,self.boot_device_address,self.save_result_address):
            if not 0<=address<=65535:raise ValueError('Contract address outside C64 RAM')

    def describe(self):
        return dict(kind=self.kind,mode_address=self.mode_address,mode_values=self.mode_values,
            boot_device_address=self.boot_device_address,save_result_address=self.save_result_address,
            runtime_signatures=deepcopy(self.signatures))

    def check(self,ram,mode,device=None):
        if mode not in ('fast','kernal'):raise ValueError('Unknown logical mode '+str(mode))
        actual=ram[self.mode_address];expected=self.mode_values[mode]
        assert actual==expected,(self.kind,mode,'mode flag differs',actual,expected)
        checks=[]
        for row in self.signatures[mode]:
            raw=bytes.fromhex(row['bytes_hex']);at=row['address'];found=bytes(ram[at:at+len(raw)])
            checks.append(dict(name=row.get('name','Runtime selection bytes'),address=at,
                expected_hex=raw.hex(),actual_hex=found.hex(),exact=found==raw))
            assert found==raw,(self.kind,mode,'actual runtime selection differs',hex(at),found.hex(),raw.hex())
        boot_device=ram[self.boot_device_address]
        if device is not None:assert boot_device==device,('Active boot device differs',boot_device,device)
        return dict(kind=self.kind,logical_mode=mode,mode_address=self.mode_address,
            actual_mode=actual,expected_mode=expected,boot_device=boot_device,
            runtime_signatures=checks,actual_runtime_selection_verified=True)
