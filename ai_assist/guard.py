# -*- coding: utf-8 -*-
"""Fixed rules that every AI draft must pass. No model is involved here."""
from __future__ import absolute_import, division, print_function

import json
import re

NODE_NAME = re.compile(r'\b[A-Za-z]\w*_[A-Z]{2,4}\b')
MAYA_VERSION = re.compile(r'\b20[12]\d\b')
CASE_ID = re.compile(r'^E\d{2}_[a-z0-9_]+$')
SAFE_NAME = re.compile(r'^[A-Za-z][A-Za-z0-9_]*$')
NUMBER = (int, float)


def _type_ok(value, kind):
    if isinstance(value, bool):
        return False
    return {'string': isinstance(value, (type(u''), str)),
            'number': isinstance(value, NUMBER),
            'integer': isinstance(value, int),
            'array': isinstance(value, list),
            'object': isinstance(value, dict)}[kind]


def schema_errors(value, schema, where='output'):
    """Validate the small JSON Schema subset used by the requests."""
    if not _type_ok(value, schema['type']):
        return ['%s: expected %s' % (where, schema['type'])]
    if 'enum' in schema and value not in schema['enum']:
        return ['%s: value not allowed' % where]
    errors = []
    if schema['type'] == 'array':
        for i, item in enumerate(value):
            errors += schema_errors(item, schema['items'],
                                    '%s[%d]' % (where, i))
    if schema['type'] == 'object':
        for key in schema['required']:
            if key not in value:
                errors.append('%s: missing %s' % (where, key))
        for key in sorted(value):
            if key not in schema['properties']:
                errors.append('%s: unknown field %s' % (where, key))
            else:
                errors += schema_errors(value[key], schema['properties'][key],
                                        '%s.%s' % (where, key))
    return errors


def _bug_errors(output, evidence):
    known = json.dumps(evidence)
    text = json.dumps(output)
    errors = []
    for pattern, label in ((NODE_NAME, 'node'), (MAYA_VERSION, 'version')):
        allowed = set(pattern.findall(known))
        for word in sorted(set(pattern.findall(text)) - allowed):
            errors.append('%s not in the evidence: %s' % (label, word))
    statuses = set(r['status'] for r in evidence['results'].values())
    if statuses & {'fail', 'regression'} and \
            output['severity'] not in ('critical', 'high'):
        errors.append('severity is lower than the rules allow')
    return errors


def _case_errors(output, evidence):
    errors, seen = [], set()
    for case in output['cases']:
        name = case['id']
        if not CASE_ID.match(name) or name in seen:
            errors.append('bad or repeated case id: %s' % name)
        seen.add(name)
        nodes = set()
        for node in case['setup']:
            if not SAFE_NAME.match(node['name']) or node['name'] in nodes:
                errors.append('%s: bad or repeated node name' % name)
            if 'parent' in node and node['parent'] not in nodes:
                errors.append('%s: parent is not defined first' % name)
            nodes.add(node['name'])
            for key, value in node.items():
                if isinstance(value, list) and len(value) != 3:
                    errors.append('%s: %s needs 3 numbers' % (name, key))
            if not 0 <= node.get('rotateOrder', 0) <= 5:
                errors.append('%s: rotateOrder must be 0-5' % name)
        if not case['call']:
            errors.append('%s: no control is called' % name)
        if case['expect'] == 'grouped' and set(case['call']) - nodes:
            errors.append('%s: calls an undefined node' % name)
    return errors


def draft_errors(draft, request):
    """Return the reasons to refuse a draft; an empty list means it is usable."""
    if draft.get('request_sha256') != request['sha256']:
        return ['stale: the evidence changed after the draft was written']
    if not draft.get('written_by'):
        return ['the author of the draft is not recorded']
    output = draft.get('output')
    errors = schema_errors(output, request['schema'])
    if errors:
        return errors
    check = _bug_errors if request['kind'] == 'bug' else _case_errors
    return check(output, request['evidence'])
