import copy
import unittest
from scripts.score_library_associations import score_associations, score_citations, sha


class LibraryAssociationTests(unittest.TestCase):
    def setUp(self):
        self.sources = {
            'old': {'path': 'old.md', 'text': 'Version old\nCount | 12', 'file_sha256': 'old-hash'},
            'new': {'path': 'new.md', 'text': 'Version new\nCount | 27', 'file_sha256': 'new-hash'},
        }
        self.case = {'requirements': [{'expected_sources': ['old', 'new'],
                     'expected_patterns_by_source': {'old': [r'Count \| 12'], 'new': [r'Count \| 27']}}]}
        evidence, checks = [], []
        for index, (alias, source) in enumerate(self.sources.items(), 1):
            text = source['text']; support = text.split('\n')[1]; start = text.index(support)
            evidence.append({'source_index': index, 'path': source['path'], 'source_sha256': source['file_sha256'],
                             'text': text, 'excerpt_sha256': sha(text), 'excerpt_start': 0, 'excerpt_end': len(text)})
            checks.append({'source_index': index, 'path': source['path'], 'status': 'selected', 'excerpt_sha256': sha(text),
                           'support_span': {'text': support, 'start': start, 'end': len(text), 'sha256': sha(support)}})
        self.records = [{'evidence': evidence, 'source_checks': checks}]

    def test_correct_per_source_associations(self):
        self.assertTrue(score_associations(self.case, self.records, self.sources)['passed'])

    def test_swapped_edition_patterns_fail_even_when_both_numbers_present(self):
        self.case['requirements'][0]['expected_patterns_by_source'] = {'old': [r'27'], 'new': [r'12']}
        self.assertFalse(score_associations(self.case, self.records, self.sources)['passed'])

    def test_wrong_offset_fails_despite_valid_global_text_and_hash(self):
        span = self.records[0]['source_checks'][0]['support_span']
        span['start'] = 0; span['end'] = len(span['text'])
        self.assertFalse(score_associations(self.case, self.records, self.sources)['passed'])

    def test_duplicate_selected_identity_fails(self):
        self.records[0]['source_checks'].append(copy.deepcopy(self.records[0]['source_checks'][0]))
        self.assertFalse(score_associations(self.case, self.records, self.sources)['passed'])

    def test_table_context_requires_column_heading(self):
        self.case['requirements'][0]['context_patterns_by_source'] = {'old': [r'2024.*2026']}
        self.assertFalse(score_associations(self.case, self.records, self.sources)['passed'])

    def test_cross_block_pattern_cannot_manufacture_association(self):
        self.case['requirements'][0]['expected_patterns_by_source'] = {'old': [r'12.*27']}
        check = copy.deepcopy(self.records[0]['source_checks'][1]); item = copy.deepcopy(self.records[0]['evidence'][1])
        self.sources['old']['text'] += '\nCount | 27'
        check['path'] = item['path'] = 'old.md'; item['source_sha256'] = 'old-hash'
        self.records[0]['source_checks'][1] = check; self.records[0]['evidence'][1] = item
        self.assertFalse(score_associations(self.case, self.records, self.sources)['passed'])

    def test_wrong_table_row_and_swapped_columns_fail(self):
        text = 'Role | 2024 (%) | 2026 (%)\nAnalysts | 12 | 27\nClerks | 27 | 12'
        source = {'path': 'table.md', 'text': text, 'file_sha256': 'table-hash'}
        case = {'requirements': [{'expected_sources': ['table'],
                'expected_patterns_by_source': {'table': [r'Analysts \| 12 \| 27']},
                'context_patterns_by_source': {'table': [r'Role \| 2024 \(\%\) \| 2026 \(\%\)']}}]}
        item = {'source_index': 1, 'path': 'table.md', 'source_sha256': 'table-hash',
                'text': text, 'excerpt_sha256': sha(text), 'excerpt_start': 0, 'excerpt_end': len(text)}
        def records(support):
            start = text.index(support)
            return [{'evidence': [item], 'source_checks': [{'status': 'selected', 'source_index': 1,
                    'path': 'table.md', 'excerpt_sha256': sha(text), 'support_span': {
                    'text': support, 'start': start, 'end': start+len(support), 'sha256': sha(support)}}]}]
        self.assertTrue(score_associations(case, records('Analysts | 12 | 27'), {'table': source})['passed'])
        self.assertFalse(score_associations(case, records('Clerks | 27 | 12'), {'table': source})['passed'])
        case['requirements'][0]['expected_patterns_by_source']['table'] = [r'Analysts \| 27 \| 12']
        self.assertFalse(score_associations(case, records('Analysts | 12 | 27'), {'table': source})['passed'])

    def test_duplicate_matching_evidence_fails(self):
        self.records[0]['evidence'].append(copy.deepcopy(self.records[0]['evidence'][0]))
        self.assertFalse(score_associations(self.case, self.records, self.sources)['passed'])

    def test_unknown_association_alias_is_invalid_rubric(self):
        self.case['requirements'][0]['expected_patterns_by_source'] = {'missing': ['12']}
        with self.assertRaises(ValueError):
            score_associations(self.case, self.records, self.sources)

    def test_citations_require_correct_excerpt_and_order(self):
        passages = [{'path': s['path'], 'excerpt': s['text']} for s in self.sources.values()]
        citations = [{'path': s['path'], 'support': {'sha256': s['file_sha256'], 'excerpt': s['text'], 'excerpt_sha256': sha(s['text'])}} for s in self.sources.values()]
        self.assertTrue(score_citations({'citations': citations}, passages, self.sources)['passed'])
        citations.reverse()
        self.assertFalse(score_citations({'citations': citations}, passages, self.sources)['passed'])

    def test_missing_citation_fails(self):
        passages = [{'path': 'old.md', 'excerpt': self.sources['old']['text']}]
        self.assertFalse(score_citations({'citations': []}, passages, self.sources)['passed'])


if __name__ == '__main__':
    unittest.main()
