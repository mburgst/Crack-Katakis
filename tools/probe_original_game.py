"""Observe an unpatched original through intro, bootstrap load and game entry.

Monitor breakpoints and I/O-simulation joystick state only; never writes game
RAM or registers. A private disk copy absorbs any original protection writes.
"""
from pathlib import Path
import argparse, hashlib, json, shutil, struct, time
from hidden_vice import HiddenViceBinary
from keyboard_snapshot import set_keys

ROOT=Path(__file__).resolve().parents[1]
VICE=Path(r'C:\C64\Tools\GTK3VICE-3.10-win64\bin\x64sc.exe')
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--image',type=Path,default=ROOT/'analysis/native-conversion/katakis-side1-no-sync-reduction.g64')
    p.add_argument('--folder',type=Path,required=True)
    p.add_argument('--resume',type=Path)
    p.add_argument('--resume-phase',choices=['intro','post-intro','title'],default='post-intro')
    p.add_argument('--start-one-player',action='store_true')
    p.add_argument('--wait',type=float,default=60)
    p.add_argument('--drive-type',type=int,choices=[1541,1542],default=1541)
    p.add_argument('--idle',type=int,choices=[0,1,2])
    a=p.parse_args();folder=a.folder.resolve();folder.mkdir(parents=True,exist_ok=False)
    source=a.image.resolve();media=folder/'working-copy.g64';shutil.copyfile(source,media)
    report=dict(image=str(source),sha256=sha(source),game_memory_writes=False,
                game_register_writes=False,scope='Original PAL true1541 boot, natural joystick control only',
                inputs=[],samples=[],status='running')
    report.update(drive_type=a.drive_type,drive_idle_method=a.idle)
    cli=['-drive8type',str(a.drive_type),'-drive8truedrive','+autostart-handle-tde','-8',str(media)]
    if a.idle is not None:cli+=['-drive8idle',str(a.idle)]
    v=HiddenViceBinary(VICE,folder/'vice.log',machine='pal',extra_cli=cli)
    def save():(folder/'boot.json').write_text(json.dumps(report,indent=2)+'\n')
    def resource(name,value):
        key=name.encode();v.request(0x52,bytes([1,len(key)])+key+b'\4'+struct.pack('<I',value))
    def capture(label):
        regs=v.registers();ram=v.memory(0,65535,'ram')
        (folder/(label+'.bin')).write_bytes(ram)
        drive=v.request(0x01,struct.pack('<BHHBH',0,0,0x7ff,1,0))[2:]
        (folder/(label+'-drive8-ram.bin')).write_bytes(drive)
        drive_regs=v.request(0x31,b'\1')
        (folder/(label+'-drive8-registers.bin')).write_bytes(drive_regs)
        v.screenshot(folder/(label+'.png'));v.snapshot(folder/(label+'.vsf'))
        report['samples'].append(dict(label=label,registers=regs,ram_sha256=hashlib.sha256(ram).hexdigest(),drive8_ram_sha256=hashlib.sha256(drive).hexdigest(),drive8_ram_nonzero_bytes=sum(bool(x) for x in drive)))
        save();print(label,hex(regs['PC']),flush=True)
    def until(pc,label):
        v.resume_until(pc,timeout=a.wait);capture(label)
    def joy(port,bits):
        resource(f'JoyPort{port}Device',37);v.joystick(port-1,255^bits)
        report['inputs'].append(dict(port=port,bits=bits,monitor_port=port-1,monitor_value=255^bits))
        save()
    try:
        v.__enter__()
        for name,value in [('TrapDevice8',0),('Drive8TrueEmulation',1),('AutostartHandleTrueDriveEmulation',0),('Speed',0)]:resource(name,value)
        if a.resume:
            v.restore(a.resume.resolve());report['resume_snapshot']=str(a.resume.resolve())
            if a.idle is not None:resource('Drive8IdleMethod',a.idle)
            capture('resumed')
        else:
            v.autostart(media)
            until(0xc77a,'intro-wait')
        if not a.resume or a.resume_phase == 'intro':
            joy(1,16);until(0xa2cc,'intro-return');joy(1,0)
            until(0x03a9,'bootstrap-load-start')
        if not a.resume or a.resume_phase != 'title':
            until(0x0899,'game-entry')
            for index in range(6):
                v.request(0xaa);time.sleep(2);capture(f'game-{index:02}')
        if a.start_one_player:
            resource('JoyPort1Device',0);resource('JoyPort2Device',0)
            report['inputs'].append(set_keys(v,folder,'one-player-F1-down',['F1']))
            v.request(0xaa);time.sleep(.25);v.registers()
            report['inputs'].append(set_keys(v,folder,'one-player-F1-release'))
            capture('after-F1')
            for index in range(10):
                v.request(0xaa);time.sleep(2);capture(f'one-player-{index:02}')
        report['status']='game entry reached; sampled naturally running program'
    except BaseException as error:
        report['status']='observation stopped before complete game baseline'
        report['error']=repr(error)
        try:capture('observation-stop')
        except BaseException as second:report['capture_error']=repr(second)
        raise
    finally:
        report['closure']=v.close();report['original_unchanged']=sha(source)==report['sha256']
        report['working_copy_sha256_after']=sha(media);save()

if __name__=='__main__':main()
