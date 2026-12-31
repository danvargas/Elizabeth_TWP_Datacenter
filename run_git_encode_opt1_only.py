import os, sys
BASE = '/Users/DanielVargas/Desktop/elizabeth-twp-git'
# Encode-only recovery for the updated Option 1 flythrough (Dec 30, 2026).
# All 600 frames rendered; the encode step failed only because
# render_flythrough_encode.py was missing from the Mac project folder.
# Sync that file (and this runner) to the Mac first, then paste this
# runner into Blender's Python console. No frames are re-rendered.
_log = open(BASE + '/git_encode_opt1.log', 'w', buffering=1)
_old_out, _old_err = sys.stdout, sys.stderr
sys.stdout = _log
sys.stderr = _log
try:
    sys.argv = ['blender', '--', '--encode-only']
    exec(open(BASE + '/render_flythrough_encode.py').read(), {'__file__': BASE + '/render_flythrough_encode.py', '__name__': '__main__'})
    print('GIT ENCODE OPT1 COMPLETE')
except Exception:
    import traceback
    traceback.print_exc()
    print('GIT ENCODE OPT1 FAILED')
finally:
    sys.stdout = _old_out
    sys.stderr = _old_err
    _log.close()
