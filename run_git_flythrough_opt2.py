import os, sys
BASE = '/Users/DanielVargas/Desktop/elizabeth-twp-git'
# Updated Option 1 flythrough (Dec 30, 2026): re-render all frames from the
# revised blend (20 ft berm, river-side homes, horizon), then encode.
# The frame renderer skips only frames newer than the blend, so the Dec 29
# frames are all re-rendered. Any stale Dec 29 HUD overlay dir is moved aside
# so the encode uses the fresh frames.
_log = open(BASE + '/git_flythrough_opt2.log', 'w', buffering=1)
_old_out, _old_err = sys.stdout, sys.stderr
sys.stdout = _log
sys.stderr = _log
try:
    hud = os.path.join(BASE, 'renders', 'flythrough_frames_opt2_hud')
    if os.path.isdir(hud):
        os.rename(hud, hud + '_dec29')
        print('[Flythrough] Stale HUD dir moved aside')
    sys.argv = ['blender', '--']
    exec(open(BASE + '/render_flythrough_opt2.py').read(), {'__file__': BASE + '/render_flythrough_opt2.py', '__name__': '__main__'})
    print('[Flythrough] Frames done, encoding')
    sys.argv = ['blender', '--', '--encode-only']
    exec(open(BASE + '/render_flythrough_encode_opt2.py').read(), {'__file__': BASE + '/render_flythrough_encode_opt2.py', '__name__': '__main__'})
    print('GIT FLYTHROUGH OPT2 COMPLETE')
except Exception:
    import traceback
    traceback.print_exc()
    print('GIT FLYTHROUGH OPT2 FAILED')
finally:
    sys.stdout = _old_out
    sys.stderr = _old_err
    _log.close()
