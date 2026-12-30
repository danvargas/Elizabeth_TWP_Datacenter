import sys
BASE = '/Users/DanielVargas/Desktop/elizabeth-twp-git'
sys.argv = ['blender', '--', '--skip-export', '--skip-render']
_log = open(BASE + '/git_build2.log', 'w', buffering=1)
_old_out, _old_err = sys.stdout, sys.stderr
sys.stdout = _log
sys.stderr = _log
try:
    exec(open(BASE + '/build_scene.py').read(), {'__file__': BASE + '/build_scene.py', '__name__': '__main__'})
    print('GIT BUILD2 COMPLETE')
except Exception:
    import traceback
    traceback.print_exc()
    print('GIT BUILD2 FAILED')
finally:
    sys.stdout = _old_out
    sys.stderr = _old_err
    _log.close()
