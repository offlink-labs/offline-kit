"""Real-evaluation failure shapes reproduced with original synthetic text."""
import sys
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import ai


def row(body):
    return ('knowledge/fixture.txt', body, 'https://example.invalid/reference',
            'fixture-v1', 'CC0', 0, 'indexed', None, None)


class M8RetrievalTests(unittest.TestCase):
    def test_html_query_terms_in_unrelated_paragraphs_are_not_support(self):
        body = 'Create a directory.\n\nAn empty response ends traversal.\n\nSet the traversal flag.'
        source = ('knowledge/reference.html', *row(body)[1:])
        self.assertIsNone(ai.matching_excerpt(source, 'How can I create an empty set?', 1000))

    def test_html_paragraph_can_use_its_api_heading_but_not_next_definition(self):
        body = 'Container.clone()\n\nReturn an independent container.\n\nContainer.clear()\n\nErase all entries.'
        source = ('knowledge/reference.html', *row(body)[1:])
        excerpt, _ = ai.matching_excerpt(source, 'clone independent container', 1000)
        self.assertIn('Container.clone()', excerpt)
        self.assertIn('independent container', excerpt)
        self.assertNotIn('clear', excerpt)
        self.assertIsNone(ai.matching_excerpt(source, 'clone erase entries', 1000))

    def test_html_paragraph_constraints_do_not_drop_unknown_or_negated_terms(self):
        source = ('knowledge/reference.html', *row('Create an empty collection with factory().')[1:])
        self.assertIsNotNone(ai.matching_excerpt(source, 'create empty collection', 1000))
        self.assertIsNone(ai.matching_excerpt(source, 'create empty collection without factory', 1000))
        self.assertIsNone(ai.matching_excerpt(source, 'create empty collection quasar', 1000))

    def test_version_comparison_retrieves_api_not_missing_parameter(self):
        q = 'How does Path.glob differ between Python 3.12 and 3.13 for recurse_symlinks?'
        self.assertEqual(ai.query_terms(q), ['path', 'glob'])
        self.assertEqual(ai.comparison_versions(q), ['3.12', '3.13'])
        self.assertEqual(ai.comparison_versions('Compare measurements 3.12 and 3.13'), [])
        self.assertIn('recurse', ai.query_terms('What does Path.glob recurse_symlinks mean?'))

    def test_html_api_definition_excludes_previous_and_next_methods(self):
        body = 'Widget.old()\n\nUnrelated old behavior.\n\nWidget.copy()\n\nReturn a shallow copy.\n\nWidget.clear()\n\nDelete all items.'
        source = ('knowledge/reference.html', *row(body)[1:])
        excerpt, _ = ai.matching_excerpt(source, 'What does Widget.copy return?', 1000)
        self.assertIn('Widget.copy()', excerpt)
        self.assertIn('Return a shallow copy.', excerpt)
        self.assertNotIn('Widget.clear', excerpt)
        self.assertNotIn('Unrelated old behavior', excerpt)

    def test_pdf_list_item_keeps_wrapped_continuation_but_not_adjacent_items(self):
        body = '[page 2]\nInfant supplies\nWhistle to signal for\nhelp\nFire extinguisher\n'
        source = ('knowledge/checklist.pdf', *row(body)[1:])
        excerpt, citation = ai.matching_excerpt(source, 'What is the whistle for?', 500)
        self.assertEqual(excerpt, 'Whistle to signal for\nhelp')
        self.assertIn('page 2', citation)

    def test_prose_keeps_crlf_paragraph_boundaries_and_following_answer(self):
        body = 'Before.\r\n\r\nWho owns the lantern?\r\n\r\nMira owns it.\r\n\r\nAfter.'
        excerpt, _ = ai.matching_excerpt(row(body), 'Who owns the lantern?', 200)
        self.assertTrue(excerpt.startswith('Who owns the lantern?'))
        self.assertIn('Mira owns it.', excerpt)

    def test_context_budget_reserves_separators_without_cutting_last_passage(self):
        def matched(source, _question, limit):
            citation = source[0]
            return ('x' * (limit - len(f'SOURCE: {citation}\n') - 3) + 'END', citation)
        with mock.patch.object(ai, 'bounded_context', side_effect=matched):
            passages = ai.context_passages([row('one'),row('two'),row('three')], 'fixture', 300)
        text = '\n\n'.join(f"SOURCE: {p['citation']}\n{p['excerpt']}" for p in passages)
        self.assertLessEqual(len(text),300)
        self.assertEqual(text.count('END'),3)
        self.assertTrue(text.endswith('END'))

    def test_question_scaffolding_does_not_require_question_words_in_source(self):
        result = ai.matching_excerpt(row('[page 2]\nThe whistle signals for help.'),
                                     'According to this checklist, what is the whistle for?', 180)
        self.assertIsNotNone(result)
        self.assertIn('signals for help', result[0])
        self.assertIn('page 2', result[1])

    def test_long_document_selects_close_cooccurrence_not_first_term(self):
        body = 'cobalt introduction ' + 'unrelated ' * 100 + 'cobalt beacon code is violet.'
        result = ai.matching_excerpt(row(body), 'What is the cobalt beacon code?', 100)
        self.assertIn('cobalt beacon code is violet', result[0])
        self.assertLessEqual(len(result[0]), 100)

    def test_distant_terms_and_terms_on_separate_pages_do_not_support_an_answer(self):
        for body in ('cobalt ' + 'unrelated ' * 100 + 'beacon', '[page 1] cobalt [page 2] beacon'):
            with self.subTest(body=body[:40]):
                self.assertIsNone(ai.matching_excerpt(row(body), 'cobalt beacon', 80))

    def test_negation_and_unknown_terms_are_not_dropped(self):
        terms = ai.query_terms('What is not a cobalt beacon quasar?')
        self.assertIn('not', terms)
        self.assertIn('quasar', terms)
        self.assertIsNone(ai.matching_excerpt(row('cobalt beacon'), 'cobalt beacon quasar', 100))

    def test_empty_and_oversized_queries_fail_closed(self):
        self.assertEqual(ai.query_terms('what is the'), [])
        self.assertEqual(ai.query_terms(' '.join(f'term{i}' for i in range(33))), [])
        self.assertIsNone(ai.matching_excerpt(row('body'), 'what is the', 100))

    def test_citation_budget_cannot_truncate_supporting_terms(self):
        body = 'cobalt ' + 'padding ' * 15 + 'beacon'
        self.assertIsNotNone(ai.matching_excerpt(row(body), 'cobalt beacon', 160))
        self.assertIsNone(ai.bounded_context(row(body), 'cobalt beacon', 160))
        result = ai.bounded_context(row('cobalt beacon is violet'), 'cobalt beacon', 200)
        self.assertLessEqual(len('SOURCE: ' + result[1] + '\n' + result[0]), 200)

    def test_identifier_underscore_tokens_match_fts_word_boundaries(self):
        result = ai.matching_excerpt(row('The fixture_method returns a value.'), 'fixture_method', 100)
        self.assertIn('fixture_method', result[0])


if __name__ == '__main__':
    unittest.main()
