# -*- coding: utf-8 -*-
"""Compare two versions of Create Group.

    mayapy -m toolreg.run [--baseline v1] [--candidate v2] [--json out.json]

Exit codes: 0 no regressions, 1 regressions found.
"""
from __future__ import absolute_import, division, print_function

import argparse
import importlib
import sys
import time

from rigqa.run import write_json


def run_case(func, create):
    """Return 'ok' or a failure message that is stable across Maya versions."""
    import maya.cmds as cmds
    cmds.file(new=True, force=True)
    try:
        func(create)
    except AssertionError as exc:
        return str(exc)
    except Exception as exc:  # a crash in the tool is a test result
        return 'raised %s' % type(exc).__name__
    return 'ok'


def classify(old, new):
    if old == 'ok':
        return 'pass' if new == 'ok' else 'regression'
    return 'fixed' if new == 'ok' else 'known_failure'


def compare(baseline, candidate):
    from toolreg.cases import CASES
    old = importlib.import_module('create_group.' + baseline)
    new = importlib.import_module('create_group.' + candidate)
    report = {}
    for name, func in CASES:
        before = run_case(func, old.create)
        start = time.time()
        after = run_case(func, new.create)
        report[name] = {'status': classify(before, after),
                        'findings': {baseline: before, candidate: after},
                        'seconds': round(time.time() - start, 2)}
    return report


def to_text(report):
    lines = []
    for name in sorted(report):
        item = report[name]
        notes = ['%s: %s' % pair for pair in sorted(item['findings'].items())
                 if pair[1] != 'ok']
        lines.append(('%-22s %-13s %s' % (
            name, item['status'].upper(), '; '.join(notes))).rstrip())
    return '\n'.join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Create Group regression')
    parser.add_argument('--baseline', default='v1')
    parser.add_argument('--candidate', default='v2')
    parser.add_argument('--json')
    args = parser.parse_args(argv)
    import maya.standalone
    maya.standalone.initialize(name='python')
    report = compare(args.baseline, args.candidate)
    print(to_text(report))
    sys.stdout.flush()
    if args.json:
        write_json(report, args.json)
    failed = any(r['status'] == 'regression' for r in report.values())
    maya.standalone.uninitialize()
    return int(failed)


if __name__ == '__main__':
    sys.exit(main())
