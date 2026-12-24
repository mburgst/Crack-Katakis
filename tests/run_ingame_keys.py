"""Run every part of ingame_keys.py, at most four VICE at once. Usage: run_ingame_keys.py [start] parts..."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess, sys
HERE = Path(__file__).resolve().parent
PARTS = [('play', 'one'), ('play', 'two'), ('play', 'team'), ('crash', 'none'), ('crash', 'lives'), ('crash', 'immunity'), ('off',), ('pause',), ('skip',), ('levels',), ('gameover', 'off'), ('gameover', 'master'), ('gameover', 'key'), ('gameover', 'menuflag')]


def job(cmd):
    r = subprocess.run([sys.executable, str(HERE/'ingame_keys.py'), *cmd], capture_output=True, text=True)
    return cmd, r.returncode, r.stdout, r.stderr[-700:]


if __name__ == '__main__':
    want = sys.argv[1:]
    jobs = [(p[0], m, *p[1:]) for p in PARTS for m in ('pal', 'ntsc') if not want or p[0] in want]
    bad = 0
    with ThreadPoolExecutor(4) as pool:
        for cmd, code, out, err in pool.map(job, jobs):
            print(out, err if code else '', sep=''); bad += code != 0 or 'FAIL' in out
    print('ALL PASS' if not bad else f'{bad} JOBS FAILED'); sys.exit(bool(bad))
