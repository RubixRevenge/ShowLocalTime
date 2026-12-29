"""SCW-008B. Offline, x64 MSVC developer shell, no live database or game access."""
import difflib
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

BASE = Path(__file__).resolve().parents[1]
SOURCE = BASE / 'src' / 'Clock.cpp'
INI = BASE / 'src' / 'ShowLocalTime.ini'
TEST = BASE / 'tests' / 'menu_callback_host.cpp'
ARMS = ('bad-api', 'init', 'lost', 'registered', 'entry', 'names', 'missing-root',
        'lookup', 'static', 'reject-listen', 'reject-add', 'bound', 'inert', 'inspect', 'read-text', 'reject-write', 'update')
MENUS = ('FaderMenu', 'LoadingMenu', 'MainMenu', 'PauseMenu', 'HUDMenu')
METRICS = 'x y width height textWidth textHeight scaleY'.split()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def instrument():
    # Early returns in a temporary RC_TEST translation unit only. Do not change Clock.cpp.
    require(digest(SOURCE) == '7cc37ca80b722d055d0bd5542ab798a3a535f928b59350cf9aa8110a9dc72e32',
            'Review the changed source and probe anchors')
    require(digest(INI) == '8ab2141a5a72c23a12b7e72d262f8cd4c3c80fa23e4c275a9af536bd06b5d4db',
            'Review changed INI')
    src = SOURCE.read_text(encoding='utf-8')
    for anchor, gate in [
        ('    if(!registered.exchange(true))', '    if(arm=="init")return true;'),
        ('    if(!menu) return;', '    if(arm=="entry"){puts("entered");return;}'),
        ('    void* view=read<void*>(menu,0x88);', '    if(arm=="names")return;'),
        ('    Value label;\n    log("Preparing', '    if(arm=="lookup")return;'),
        ('    Value args[2]{Value("enterFrame")', '    if(arm=="static")return true;'),
        ('    if(!label.set("text",Value(text))', '    if(!initial && arm=="read-text")return true;'),
        ('        SYSTEMTIME now{}; GetLocalTime(&now);',
         '        if(arm=="inert"){puts("inert");return;}\n'
         '        if(arm=="inspect"){\n'
         '            CHECK(e.count && e.args && e.args->get("currentTarget",label) && label.display());\n'
         '            return;\n        }'),
    ]:
        require(src.count(anchor) == 1, 'Unrecognized boundary ' + anchor)
        src = src.replace(anchor, gate + '\n' + anchor)
    return '#ifndef RC_TEST\n#error Synthetic test only\n#endif\n' + src


def expect(arm):
    """Contract at the host boundary. No plugin log serves as evidence of delivery."""
    trace = ['query']
    if arm == 'bad-api':
        return trace + ['refused', 'host-empty', 'balanced']
    trace += ['bind']
    if arm == 'init':
        return trace + ['accepted', 'host-empty', 'balanced']
    trace += ['register', 'accepted', 'host-empty' if arm == 'lost' else 'host-retained', 'repeat']
    if arm in ('registered', 'lost'):
        return trace + ['balanced']

    def menu(ident, name):
        trace.extend([ident + '.menu.' + name, 'entered' if arm == 'entry' else 'name'])

    def attach(ident):
        def record(actions):
            trace.extend(ident + '.' + step for step in actions.split())
        record('root.getChildByName')
        if arm == 'lookup':
            return
        record('flash.text.TextField flash.text.TextFormat set.font set.size set.color set.bold '
               'set.name set.mouseEnabled set.selectable set.tabEnabled set.backgroundColor '
               'set.background set.width set.y set.autoSize set.defaultTextFormat')
        record(PAINT)
        if arm != 'static':
            record('make listen')
        if arm == 'reject-listen':
            return
        record('root.addChild')
        if arm != 'reject-add':
            record('attached')
            record(' '.join('get.' + k for k in sorted(METRICS)))

    def frame(ident, kind):
        trace.append(ident + '.' + kind)
        if arm == 'inert':
            trace.append('inert')
        else:
            trace.append(ident + '.get.currentTarget')
        if arm in ('read-text', 'reject-write', 'update'):
            trace.append(ident + '.get.text')
        if arm == 'reject-write':
            trace.extend([ident + '.set.text', ident + '.write-refused'])
        if arm == 'update':
            trace.extend(ident + '.' + k for k in PAINT.split())
        trace.append(ident + ('.changed' if arm == 'update' else '.unchanged'))

    PAINT = 'set.text get.textHeight set.scaleX set.scaleY get.width set.x'
    for key in MENUS:
        menu('A', key)
    if arm in ('entry', 'names', 'missing-root'):
        return trace + ['balanced']
    attach('A')
    if arm == 'lookup':
        return trace + ['balanced']
    if arm in ('reject-listen', 'reject-add'):
        return trace + ['A.release', 'balanced']
    menu('A', 'HUDMenu')
    trace.append('A.root.getChildByName')
    if arm in ('static', 'bound'):
        return trace + ['A.retire'] + (['A.release'] if arm == 'bound' else []) + ['balanced']
    frame('A', 'dispatch')
    if arm == 'reject-write':
        return trace + ['A.retire', 'A.release', 'balanced']
    trace.append('A.retire')
    menu('B', 'HUDMenu')
    attach('B')
    frame('A', 'late')
    frame('B', 'dispatch')
    return trace + ['B.retire', 'B.release', 'A.release', 'balanced']


def verify(arm, raw, log):
    # Argument evaluation order for the seven report measurements is unspecified in C++.
    trace = raw.copy()
    for i, item in enumerate(trace):
        if item.endswith('.attached'):
            trace[i+1:i+8] = sorted(trace[i+1:i+8])
    diff = list(difflib.unified_diff(expect(arm), trace, lineterm=''))
    require(not diff, f'{arm} trace mismatch\n' + '\n'.join(diff[:25]))
    for message, count in (
        ('Menu callback registered', int(arm not in ('init', 'bad-api'))),
        ('Requires SFSE menu interface 2', int(arm == 'bad-api')),
        ('Skipped before movie access', 4 if 'name' in trace else 0),
        ('No movie root', int(arm == 'missing-root')),
        ('TextField setup failed', int(arm == 'reject-listen')),
        ('addChild failed', int(arm == 'reject-add')),
        ('Already attached', int('A.attached' in trace)),
        ('Attached x=', sum(s.endswith('.attached') for s in trace)),
        ('First TextField frame received', int(arm in ('read-text', 'update'))),
        ('First changed clock text applied', int(arm == 'update')),
        ('TextField frame update failed', int(arm == 'reject-write')),
    ):
        require(log.count(message) == count, f'{arm}: unexpected count for {message}')


def main():
    require(len(sys.argv) == 2 and re.fullmatch(r'[A-Za-z0-9_-]+', sys.argv[1]),
            'Pass one fresh run label')
    require(os.environ.get('VSCMD_ARG_TGT_ARCH') == 'x64', 'Initialize the x64 development shell')
    work = BASE / 'build' / ('SCW008B-' + sys.argv[1])
    source = instrument()
    work.mkdir(exist_ok=False)
    os.environ['TEMP'] = os.environ['TMP'] = str(work)
    inc = work / 'clock_probe.inc'
    inc.write_text(source, encoding='utf-8', newline='\n')
    results = {}
    messages = {}
    hashes = {p.name: digest(p) for p in (SOURCE, INI, TEST, Path(__file__), inc)}
    for mode in ('asan', 'optimized', 'reference'):
        exe = work / (mode + '.exe')
        args = ['cl.exe','/nologo','/std:c++20','/W4','/WX','/MT','/EHsc','/Z7',
                '/I.', '/Fo'+mode+'.obj', '/Fe'+exe.name]
        args += ['/fsanitize=address','/DSCW_EXPECT_ASAN'] if mode == 'asan' else ['/O2']
        if mode == 'reference':
            args.append('/DSCW_REFERENCE')
        args += [str(TEST), '/link','/INCREMENTAL:NO','/DEBUG','bcrypt.lib','shell32.lib','ole32.lib','uuid.lib']
        subprocess.run(args, cwd=work, check=True)
        hashes[exe.name] = digest(exe)
        results[mode] = {}
        for arm in (ARMS if mode != 'reference' else ('update','reject-write','reject-add','reject-listen','lost','registered','bad-api')):
            case = work / (mode+'-'+arm)
            case.mkdir()
            proc = subprocess.run([exe, arm, INI], cwd=case, capture_output=True)
            (case/'stdout.txt').write_bytes(proc.stdout)
            if proc.stderr:
                (case/'stderr.txt').write_bytes(proc.stderr)
            require(proc.returncode == 0 and not proc.stderr,
                    f'{case}: exit {proc.returncode}, {proc.stderr[:450]!r}')
            trace = proc.stdout.decode('ascii').splitlines()
            log = (case/'events.log').read_text(encoding='ascii')
            verify(arm, trace, log)
            if mode == 'asan':
                messages[arm] = [line.split('] ', 1)[1].strip() for line in log.splitlines()]
            results[mode][arm] = trace
            if mode != 'asan':
                require(results['asan'][arm] == trace, f'{mode} boundary drift in {arm}')
            print('PASS', mode, arm)
    require(messages['lost'] == messages['registered'], 'registration messages differ')
    require(results['asan']['lost'] != results['asan']['registered'], 'host distinction lost')
    # Analyzer sensitivity. A silent write in an inert callback must be rejected.
    test = results['asan']['inert'].copy()
    test.insert(test.index('inert')+1, 'A.set.text')
    try:
        verify('inert', test, (work/'asan-inert/events.log').read_text())
    except RuntimeError as err:
        require('trace mismatch' in str(err), 'wrong rejection')
    else:
        raise RuntimeError('missed injected callback write')
    print('PASS rejected injected write')
    for p in (SOURCE, INI, TEST, Path(__file__), inc):
        require(hashes[p.name] == digest(p), 'input drift: ' + str(p))
    data = dict(inputs_and_builds=hashes, msvc=os.environ.get('VCToolsVersion'),
                sdk=os.environ.get('WindowsSDKVersion'), matched={k:list(v) for k,v in results.items()},
                unexpected_write_rejected=True, traces=results['asan'],
                registration_logs={k:messages[k] for k in ('lost','registered')})
    (work/'results.json').write_text(json.dumps(data, indent=2)+'\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
