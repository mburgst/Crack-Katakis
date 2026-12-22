"""test_kit_menu.py against the v0.4.5 build: menu, scores, help, ending return, game start."""
import sys
import test_kit_menu as t
t.FB = t.ROOT / 'build/frontend-v045'
t.DISK = t.ROOT / 'build/game-v045/katakis-auto.d64'
machine, completed = sys.argv[1], len(sys.argv) > 2
r = t.run(machine, t.DISK, '-v045' + ('-completed' if completed else ''), completed)
sys.exit(0 if (r['passed'] if isinstance(r, dict) else r) else 1)
