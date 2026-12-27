import sys, io
import esprima

def check(path):
    with io.open(path, 'r', encoding='utf-8') as f:
        src = f.read()
    try:
        esprima.parseScript(src, {'tolerant': False})
        print('PARSE_OK', path)
        return True
    except Exception as e:
        print('PARSE_FAIL', path)
        print('  ', repr(e)[:400])
        return False

ok = True
for p in sys.argv[1:]:
    ok = check(p) and ok
sys.exit(0 if ok else 1)