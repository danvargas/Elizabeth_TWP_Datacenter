import os, sys
BASE = '/Users/DanielVargas/Desktop/elizabeth-twp-git'
# Option 2 build (Dec 30, 2026): same pipeline as run_git_build2.py, pointed at
# the Option 2 layout with the Rischitelli (Lexington Dr) POV for View 2.
os.environ['HENDERSON_LAYOUT'] = 'langan_layout_opt2.json'
os.environ['HENDERSON_BLEND'] = 'elizabeth_twp_datacenter_opt2.blend'
os.environ['HENDERSON_VIEW2_CAM'] = '0.3175,0.3604'
os.environ['HENDERSON_VIEW2_TGT'] = '0.50783,0.34261'
sys.argv = ['blender', '--', '--skip-export', '--skip-render']
_log = open(BASE + '/git_build_opt2.log', 'w', buffering=1)
_old_out, _old_err = sys.stdout, sys.stderr
sys.stdout = _log
sys.stderr = _log
try:
    exec(open(BASE + '/build_scene.py').read(), {'__file__': BASE + '/build_scene.py', '__name__': '__main__'})
    print('GIT BUILD OPT2 COMPLETE')
except Exception:
    import traceback
    traceback.print_exc()
    print('GIT BUILD OPT2 FAILED')
finally:
    sys.stdout = _old_out
    sys.stderr = _old_err
    _log.close()
