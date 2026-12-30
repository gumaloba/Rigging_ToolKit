# -*- coding: utf-8 -*-
"""Validate Maya scenes without modifying them.

    mayapy -m rigqa.run scene.ma [more.mb] [--profile flexible] [--json report.json]

Exit codes: 0 no errors, 1 errors found, 2 a scene could not be checked.
"""
from __future__ import absolute_import, division, print_function

import argparse
import hashlib
import io
import json
import os
import platform
import sys
import time


def sha256(path):
    digest = hashlib.sha256()
    with io.open(path, 'rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            digest.update(block)
    return digest.hexdigest()


def _open(path):
    """Open a scene with script nodes disabled. Returns the reported errors.

    Maya can fail to parse a file without raising, so its error output is
    captured as well.
    """
    import maya.cmds as cmds
    import maya.OpenMaya as om
    errors = []

    def listen(message, kind, _data):
        if kind == om.MCommandMessage.kError and message.strip():
            errors.append(message.strip())

    kind = 'mayaBinary' if path.lower().endswith('.mb') else 'mayaAscii'
    callback = om.MCommandMessage.addCommandOutputCallback(listen, None)
    try:
        cmds.file(path, open=True, force=True, prompt=False, type=kind,
                  executeScriptNodes=False, ignoreVersion=True)
    except RuntimeError as exc:
        errors.append(str(exc).strip())
    finally:
        om.MMessage.removeCallback(callback)
    return errors


def _is_truncated(path):
    """Maya always ends an ASCII scene with an "// End of" comment."""
    if not path.lower().endswith('.ma'):
        return False
    with io.open(path, 'rb') as handle:
        handle.seek(max(0, os.path.getsize(path) - 4096))
        lines = handle.read().strip().splitlines()
    return not lines or not lines[-1].startswith(b'// End of')


def check_file(path):
    import maya.cmds as cmds
    from rigqa import checks

    path = os.path.abspath(path).replace('\\', '/')
    report = {'scene': os.path.basename(path), 'status': 'load_error',
              'findings': [], 'maya': cmds.about(installedVersion=True),
              'python': platform.python_version()}
    if not os.path.isfile(path):
        report['load_error'] = 'File not found.'
        return report

    start = time.time()
    report['sha256'] = sha256(path)
    errors = _open(path)
    if errors and checks.check_empty():
        report['load_error'] = 'Maya could not read the scene: ' + errors[0]
    else:
        if errors:
            report['findings'].append(checks.finding(
                'LOAD_ERRORS', checks.ERROR, '',
                '%d error(s) while loading: %s' % (len(errors), errors[0])))
        if _is_truncated(path):
            report['findings'].append(checks.finding(
                'TRUNCATED_FILE', checks.ERROR, '',
                'End-of-file marker is missing; data may be lost.'))
        report['findings'].extend(checks.run_all())
        severities = set(f['severity'] for f in report['findings'])
        report['status'] = ('fail' if 'error' in severities else
                            'warnings' if severities else 'pass')
    cmds.file(new=True, force=True)
    report['source_unchanged'] = sha256(path) == report['sha256']
    report['seconds'] = round(time.time() - start, 2)
    return report


def to_text(report):
    lines = ['%s: %s' % (report['scene'], report['status'].upper())]
    if 'load_error' in report:
        lines.append('  ' + report['load_error'])
    for item in report['findings']:
        lines.append('  [%s] %s %s - %s' % (
            item['severity'], item['code'], item['node'], item['message']))
    return '\n'.join(lines)


def write_json(data, path):
    text = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=True)
    with io.open(path, 'w', encoding='utf-8') as handle:
        handle.write(text if not isinstance(text, bytes) else text.decode('ascii'))


def _decode(value):
    if isinstance(value, bytes):  # Python 2 on Windows
        return value.decode(sys.getfilesystemencoding())
    return value


def main(argv=None):
    parser = argparse.ArgumentParser(description='Read-only Maya rig QA')
    parser.add_argument('scenes', nargs='+', type=_decode)
    parser.add_argument('--json', type=_decode, help='write a JSON report')
    parser.add_argument('--profile', default='lab',
                        help='rules in rigqa/profiles (default: lab)')
    args = parser.parse_args(argv)

    import maya.standalone
    maya.standalone.initialize(name='python')
    from rigqa import checks
    if args.profile not in checks.profiles():
        parser.error('Unknown profile. Use one of: '
                     + ', '.join(checks.profiles()))
    checks.use_profile(args.profile)
    reports = [check_file(scene) for scene in args.scenes]
    out = getattr(sys.stdout, 'buffer', sys.stdout)
    for report in reports:
        out.write((to_text(report) + '\n').encode('utf-8'))
    out.flush()
    if args.json:
        write_json(reports, args.json)
    statuses = [r['status'] for r in reports]
    code = 2 if 'load_error' in statuses else 1 if 'fail' in statuses else 0
    maya.standalone.uninitialize()
    return code


if __name__ == '__main__':
    sys.exit(main())
