# -*- coding: utf-8 -*-
from __future__ import absolute_import, division, print_function

import copy
import os
import sys
import unittest

import maya.standalone
maya.standalone.initialize(name='python')

from ai_assist import cases, guard, request, review  # noqa: E402
from create_group import v1  # noqa: E402
from rigqa.run import write_json  # noqa: E402
from toolreg.run import run_case  # noqa: E402

BUG = 'bug_T02_rotated'
CASES = 'cases_create_group'


class AiAssistTest(unittest.TestCase):

    def refused(self, name, change, reason):
        draft, asked, _ = review.load(name)
        draft = copy.deepcopy(draft)
        change(draft)
        errors = guard.draft_errors(draft, asked)
        self.assertTrue(any(reason in e for e in errors), errors)

    def test_saved_drafts_pass_the_rules(self):
        self.assertEqual(review.names(), sorted(request.BUILDERS))
        for name in review.names():
            self.assertEqual(review.load(name)[2], [], name)

    def test_requests_match_current_evidence(self):
        for name in review.names():
            self.assertEqual(request.BUILDERS[name]()['sha256'],
                             review.load(name)[1]['sha256'], name)

    def test_refuses_stale_draft(self):
        self.refused(BUG, lambda d: d.update(request_sha256='0'), 'stale')

    def test_refuses_unknown_author(self):
        self.refused(BUG, lambda d: d.update(written_by=''), 'author')

    def test_refuses_invented_node(self):
        self.refused(BUG, lambda d: d['output'].update(
            actual='l_ghost001_CTRL breaks'), 'node not in the evidence')

    def test_refuses_invented_version(self):
        self.refused(BUG, lambda d: d['output'].update(
            actual='Also fails in Maya 2024'), 'version not in the evidence')

    def test_refuses_lowered_severity(self):
        self.refused(BUG, lambda d: d['output'].update(severity='low'),
                     'severity is lower')

    def test_refuses_code_in_a_case(self):
        self.refused(CASES, lambda d: d['output']['cases'][0].update(
            python='import os'), 'unknown field python')
        self.refused(CASES, lambda d: d['output']['cases'][0]['setup'][0]
                     .update(name='a"; quit; "'), 'bad or repeated node name')

    def test_refuses_undefined_nodes(self):
        self.refused(CASES, lambda d: d['output']['cases'][0].update(
            call=['l_other001_CTRL']), 'calls an undefined node')

    def test_approval_needs_a_person(self):
        draft = {'output': review.load(BUG)[0]['output']}
        self.assertEqual(review.status(draft, 'bug'), 'pending')
        self.assertRaises(ValueError, review.decide, draft, 'bug',
                          'approved', ' ')
        review.decide(draft, 'bug', 'approved', 'Reviewer')
        self.assertEqual(review.status(draft, 'bug'), 'approved')

    def test_only_approved_cases_are_used(self):
        draft = {'output': review.load(CASES)[0]['output']}
        self.assertEqual(review.approved_cases(draft), [])
        first, second = review.items(draft)[:2]
        review.decide(draft, first, 'approved', 'Reviewer')
        review.decide(draft, second, 'rejected', 'Reviewer')
        self.assertEqual([c['id'] for c in review.approved_cases(draft)],
                         [first])

    def test_approved_cases_pass_on_v1(self):
        draft = review.load(CASES)[0]
        failures = {}
        for case in review.approved_cases(draft):
            result = run_case(cases.as_function(case), v1.create)
            if result != 'ok':
                failures[case['id']] = result
        self.assertEqual(failures, {})


def try_all_cases():
    """Result of every proposed case on v1, to inform the reviewer."""
    draft = review.load(CASES)[0]
    results = {}
    for case in draft['output']['cases']:
        outcome = run_case(cases.as_function(case), v1.create)
        results[case['id']] = {
            'status': 'pass' if outcome == 'ok' else 'fail',
            'findings': {'v1': outcome}}
        print('CASE %-20s %s' % (case['id'], outcome))
    return results


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(AiAssistTest)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    outcomes = try_all_cases()
    if len(sys.argv) > 1:
        write_json(outcomes, sys.argv[1])
    maya.standalone.uninitialize()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0 if result.wasSuccessful() else 1)
