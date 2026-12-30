# -*- coding: utf-8 -*-
"""Build the request files that are sent to the model.

    mayapy -m ai_assist.request

A request holds the evidence, the prompt and the output schema. Its hash ties
every draft to the evidence it was written from.
"""
from __future__ import absolute_import, division, print_function

import hashlib
import inspect
import io
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REQUESTS = os.path.join(ROOT, 'ai_assist', 'requests')

TEXT = {'type': 'string'}
TEXTS = {'type': 'array', 'items': TEXT}
VECTOR = {'type': 'array', 'items': {'type': 'number'}}


def _object(required, optional=None):
    properties = dict(required)
    properties.update(optional or {})
    return {'type': 'object', 'properties': properties,
            'required': sorted(required), 'additionalProperties': False}


BUG_SCHEMA = _object({
    'title': TEXT, 'steps': TEXTS, 'expected': TEXT, 'actual': TEXT,
    'impact': TEXT, 'possible_cause': TEXT,
    'severity': {'type': 'string',
                 'enum': ['critical', 'high', 'medium', 'low']},
    'priority': {'type': 'string', 'enum': ['high', 'medium', 'low']}})

NODE_SCHEMA = _object({'name': TEXT}, {
    'parent': TEXT, 'translate': VECTOR, 'rotate': VECTOR, 'scale': VECTOR,
    'rotateAxis': VECTOR, 'rotateOrder': {'type': 'integer'},
    'movePivotTo': VECTOR})
CASES_SCHEMA = _object({'cases': {'type': 'array', 'items': _object({
    'id': TEXT, 'title': TEXT, 'why': TEXT,
    'setup': {'type': 'array', 'items': NODE_SCHEMA}, 'call': TEXTS,
    'expect': {'type': 'string', 'enum': ['grouped', 'rejected']}})}})

BUG_PROMPT = (
    'Draft a bug report for a Maya pipeline team from the evidence below. '
    'Use only facts in the evidence: do not invent nodes, versions or '
    'numbers. State the cause as a possibility. Rules have already decided '
    'that this is a failure; do not argue with the result. A person will '
    'review the draft.')
CASES_PROMPT = (
    'Propose edge cases for the Maya tool below that the existing cases do '
    'not cover. Describe each scene as data with the schema fields only; do '
    'not write code. List parents before children. "grouped" means the tool '
    'must keep world positions and zero each called control. "rejected" '
    'means it must raise ValueError and leave the scene unchanged. '
    'movePivotTo moves the pivots in object space after the transforms are '
    'set, and keeps the object in place. A person will approve each case.')


def digest(evidence):
    text = json.dumps(evidence, sort_keys=True, ensure_ascii=True)
    return hashlib.sha256(text.encode('ascii')).hexdigest()


def read_json(path):
    with io.open(path, encoding='utf-8') as handle:
        return json.load(handle)


def _source(obj):
    text = inspect.getsource(obj)
    if isinstance(text, bytes):
        text = text.decode('utf-8')
    return text.replace('\r\n', '\n')


def _make(kind, evidence, prompt, schema):
    return {'kind': kind, 'evidence': evidence, 'sha256': digest(evidence),
            'prompt': prompt, 'schema': schema}


def bug_request(suite, case):
    from tests import scenes
    from toolreg import cases
    source = dict(cases.CASES)[case] if suite == 'toolreg' else \
        dict((name, func) for name, func, _ in scenes.SCENARIOS)[case]
    results = {}
    for version in ('2016', '2020'):
        path = os.path.join(ROOT, 'reports', '%s_%s.json' % (suite, version))
        entry = read_json(path)[case]
        results['Maya ' + version] = {'status': entry['status'],
                                      'findings': entry['findings']}
    return _make('bug', {'suite': suite, 'case': case,
                         'case_source': _source(source), 'results': results},
                 BUG_PROMPT, BUG_SCHEMA)


def cases_request():
    from create_group import v1
    from toolreg import cases
    return _make('cases', {'tool': 'create_group v1',
                           'behaviour': [v1.__doc__, v1.create.__doc__],
                           'existing_cases': [n for n, _ in cases.CASES]},
                 CASES_PROMPT, CASES_SCHEMA)


BUILDERS = {
    'bug_T02_rotated': lambda: bug_request('toolreg', 'T02_rotated'),
    'bug_R07_orphan_constraint':
        lambda: bug_request('rigqa', 'R07_orphan_constraint'),
    'cases_create_group': cases_request,
}


def main():
    from rigqa.run import write_json
    for name in sorted(BUILDERS):
        write_json(BUILDERS[name](), os.path.join(REQUESTS, name + '.json'))
        print('wrote', name)


if __name__ == '__main__':
    main()
