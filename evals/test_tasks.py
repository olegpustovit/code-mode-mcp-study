import unittest
from unittest.mock import patch

from tasks import comments, delete_run_comments, TASKS


class CommentChecks(unittest.TestCase):
    def test_all_pages_and_repeated_cursor(self):
        with patch('tasks.call', side_effect=[{'data': {'items': [{'id': 'a'}], 'nextCursor': 'next'}},
                                              {'data': {'items': [{'id': 'b'}], 'nextCursor': None}}]) as call:
            self.assertEqual(comments('issue'), [{'id': 'a'}, {'id': 'b'}])
            self.assertEqual(call.call_args.args[2]['cursor'], 'next')
        with patch('tasks.call', return_value={'data': {'items': [], 'nextCursor': 'same'}}):
            with self.assertRaisesRegex(ValueError, 'repeated'):
                comments('issue')

    def test_cleanup_only_owned_current_run_comments(self):
        rows = [{'id': 'ours', 'body': 'eval-run-abc seen', 'authorId': 'service_account_eval_codex', 'updatedAtMs': 7},
                {'id': 'other-run', 'body': 'eval-run-def seen', 'authorId': 'service_account_eval_codex'},
                {'id': 'other-author', 'body': 'eval-run-abc seen', 'authorId': 'someone-else'}]
        with patch('tasks.comments', return_value=rows), patch('tasks.nudge_rest') as rest:
            delete_run_comments({'run': 'abc', 'seed': {'nudge': {'issues': [{'id': 'issue'}]}}})
            rest.assert_called_once_with('DELETE', '/issues/issue/comments/ours',
                {'commandId': 'eval-run-abc-cleanup-ours', 'expectedUpdatedAtMs': 7})
        for task in TASKS:
            if task['id'] in ('nudge-batch-comments', 'nudge-comment-by-key', 'nudge-bulk-comment-urgent'):
                self.assertIs(task['teardown'], delete_run_comments)


class PayeeChecks(unittest.TestCase):
    def test_exact_names_allow_no_extra_missing_or_prose(self):
        grade = next(t["grade"] for t in TASKS if t["id"] == "mb-bulk-payees")
        seed = {"moneybag": {"bulk_payees": ["Bulk Books", "Bulk Cafe", "Bulk Metro"]}}
        import json
        for got, expected in [(["Bulk Metro", "Bulk Cafe", "Bulk Books"], True),
                              (["Bulk Metro", "Bulk Cafe"], False),
                              (["Bulk Books", None], False),
                              (["Bulk Metro", "Bulk Cafe", "Bulk Books", "Eval Market"], False),
                              ({"payees": ["Bulk Books", "Bulk Cafe", "Bulk Metro"]}, False)]:
            self.assertEqual(grade({"answer": json.dumps(got), "seed": seed})[0], expected)
        self.assertFalse(grade({"answer": "Bulk Books, Bulk Cafe, Bulk Metro; excluded Eval Market", "seed": seed})[0])


class HardenedAnswerChecks(unittest.TestCase):
    def test_budget_difference_with_supporting_operands(self):
        grade = next(t["grade"] for t in TASKS if t["id"] == "cross-budget-vs-rent")
        for answer, expected in [
            ("1,200 − 900 = 300 EUR", True),
            ("1,200 - 900 = 300", True),
            ("300 EUR\n\nBudget: 1,200 EUR. Rent: 900 EUR.", True),
            ("1,200 − 800 = 300 EUR", False),
            ("1,200 − 900 = 300 USD", False),
            ("300 EUR or 400", False),
        ]:
            with self.subTest(answer=answer):
                self.assertEqual(grade({"answer": answer})[0], expected)
