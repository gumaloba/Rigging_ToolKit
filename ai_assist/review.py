# -*- coding: utf-8 -*-
"""Human review of AI drafts. Nothing is used until a person approves it.

    mayapy -m ai_assist.review list
    mayapy -m ai_assist.review approve bug_T02_rotated --by "Name"
    mayapy -m ai_assist.review approve cases_create_group --case E01_x --by "Name"
    mayapy -m ai_assist.review reject  cases_create_group --case E02_x --by "Name"
"""
from __future__ import absolute_import, division, print_function

import argparse
import io
import os
import sys

from ai_assist import guard, request

DRAFTS = os.path.join(request.ROOT, 'ai_assist', 'drafts')
BUGS = os.path.join(request.ROOT, 'bugs')


def load(name):
    """Return (draft, request, errors)."""
    draft = request.read_json(os.path.join(DRAFTS, name + '.json'))
    asked = request.read_json(os.path.join(request.REQUESTS, name + '.json'))
    return draft, asked, guard.draft_errors(draft, asked)


def names():
    return sorted(f[:-5] for f in os.listdir(DRAFTS) if f.endswith('.json'))


def items(draft):
    """Reviewable parts: each case of a case draft, or the whole bug."""
    cases = draft['output'].get('cases')
    return [c['id'] for c in cases] if cases else ['bug']


def status(draft, item):
    return draft.get('review', {}).get(item, {}).get('status', 'pending')


def decide(draft, item, decision, person):
    if not person or not person.strip():
        raise ValueError('a reviewer name is required')
    if item not in items(draft):
        raise ValueError('unknown item: %s' % item)
    draft.setdefault('review', {})[item] = {'status': decision,
                                            'by': person.strip()}


def approved_cases(draft):
    return [c for c in draft['output']['cases']
            if status(draft, c['id']) == 'approved']


def to_markdown(draft, asked):
    out, evidence = draft['output'], asked['evidence']
    lines = ['# ' + out['title'], '',
             '> Drafted by AI (%s) and approved by %s.' % (
                 draft['written_by'], draft['review']['bug']['by']), '',
             '| | |', '|---|---|',
             '| **Severity / priority** | %s / %s |' % (
                 out['severity'].capitalize(), out['priority'].capitalize()),
             '| **Found by** | `%s` |' % evidence['case'],
             '| **Versions** | %s |' % ', '.join(sorted(evidence['results'])),
             '', '**Steps**']
    lines += ['%d. %s' % pair for pair in enumerate(out['steps'], 1)]
    for label, key in (('Expected', 'expected'), ('Actual', 'actual'),
                       ('Impact', 'impact'),
                       ('Possible cause', 'possible_cause')):
        lines += ['', '**%s:** %s' % (label, out[key])]
    return '\n'.join(lines) + '\n'


def main(argv=None):
    parser = argparse.ArgumentParser(description='Review AI drafts')
    parser.add_argument('action', choices=['list', 'approve', 'reject'])
    parser.add_argument('draft', nargs='?')
    parser.add_argument('--case', default='bug')
    parser.add_argument('--by', default='')
    args = parser.parse_args(argv)
    if args.action == 'list':
        for name in names():
            draft, _, errors = load(name)
            for item in items(draft):
                print('%-28s %-24s %s' % (
                    name, item, 'REFUSED' if errors else status(draft, item)))
            for error in errors:
                print('    ' + error)
        return 0
    if args.draft not in names():
        parser.error('unknown draft')
    draft, asked, errors = load(args.draft)
    if errors:
        print('Refused by the rules:\n  ' + '\n  '.join(errors))
        return 1
    person = args.by
    if isinstance(person, bytes):
        person = person.decode(sys.getfilesystemencoding())
    decision = 'approved' if args.action == 'approve' else 'rejected'
    try:
        decide(draft, args.case, decision, person)
    except ValueError as exc:
        print(exc)
        return 1
    from rigqa.run import write_json
    write_json(draft, os.path.join(DRAFTS, args.draft + '.json'))
    if decision == 'approved' and asked['kind'] == 'bug':
        path = os.path.join(BUGS, 'AI-%s.md' % asked['evidence']['case'])
        with io.open(path, 'w', encoding='utf-8') as handle:
            handle.write(u'' + to_markdown(draft, asked))
        print('wrote', os.path.relpath(path, request.ROOT))
    print(args.draft, args.case, decision)
    return 0


if __name__ == '__main__':
    sys.exit(main())
