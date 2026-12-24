"""test_kit_menu.py against the v0.4.6 build: menu, scores, help, ending return, game start."""
import sys
import test_kit_menu as t
import os
VER = os.environ.get('KATAKIS_VERSION', 'v046')   # build folder suffix, e.g. v047
t.FB = t.ROOT / f'build/frontend-{VER}'
t.DISK = t.ROOT / f'build/game-{VER}/katakis-auto.d64'
machine, completed = sys.argv[1], len(sys.argv) > 2
r = t.run(machine, t.DISK, '-v046' + ('-completed' if completed else ''), completed)
sys.exit(0 if (r['passed'] if isinstance(r, dict) else r) else 1)
