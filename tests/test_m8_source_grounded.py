"""Grounded answer controls use source structure rather than case memorization."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import ai


class SourceGroundedAnswerTests(unittest.TestCase):
    def test_api_return_requires_adjacent_explicit_return_evidence(self):
        excerpt = 'list.copy()\n\nReturn a shallow copy of the list. Similar to a[:].'
        result = ai.api_signature_and_return(excerpt, 'list.copy')
        self.assertEqual(result, ('list.copy', 'a shallow copy of the list. Similar to a[:].'))
        self.assertIsNone(ai.api_signature_and_return(
            'list.copy()\n\nCreate a copy of the list.', 'list.copy'))
        self.assertIsNone(ai.api_signature_and_return(excerpt, 'list.sort'))

    def test_return_answer_handles_direct_and_paraphrased_copy_questions(self):
        passages = [{'excerpt': 'list.copy()\n\nReturn a shallow copy of the list. Similar to a[:].'}]
        direct = ai.structured_api_return_answer('What does list.copy() return?', passages)
        paraphrase = ai.structured_api_return_answer('How can I make a shallow copy of a list?', passages)
        self.assertIn('list.copy()', direct)
        self.assertIn('shallow copy of the list', direct)
        self.assertIn('a[:]', paraphrase)
        self.assertIsNone(ai.structured_api_return_answer(
            'What does list.pop() return?', passages))

    def test_edition_comparison_cites_both_complete_entries_and_lists_change_notes(self):
        passages = [
            {'citation': 'python312-path; version 3.12.16', 'complete_api_entry': True,
             'excerpt': 'PurePath.is_reserved()¶\n\nWith PureWindowsPath, return True when reserved under Windows; PurePosixPath always returns False.'},
            {'citation': 'python313-path; version 3.13.18', 'complete_api_entry': True,
             'excerpt': 'PurePath.is_reserved()¶\n\nWith PureWindowsPath, return True when reserved under Windows; PurePosixPath always returns False.\n\nChanged in version 3.13: Windows names with a colon, trailing dot, or trailing space are reserved; UNC paths may be reserved.\n\nDeprecated since version 3.13: Use os.path.isreserved().'}
        ]
        answer = ai.structured_api_comparison_answer(
            'How does PurePath.is_reserved differ between Python 3.12 and Python 3.13?', passages)
        self.assertIn('Python 3.12:', answer)
        self.assertIn('Python 3.13:', answer)
        self.assertIn('Changed in version 3.13', answer)
        self.assertIn('Deprecated since version 3.13', answer)

    def test_comparison_fails_closed_without_both_complete_source_entries(self):
        passages = [
            {'citation': 'python312-path; version 3.12.16', 'complete_api_entry': True,
             'excerpt': 'PurePath.is_reserved()¶\n\nCommon behavior.'},
            {'citation': 'python313-path; version 3.13.18',
             'excerpt': 'PurePath.is_reserved()¶\n\nChanged in version 3.13: New behavior.'}
        ]
        self.assertIsNone(ai.structured_api_comparison_answer(
            'How does PurePath.is_reserved differ between Python 3.12 and Python 3.13?', passages))

    def test_edition_comparison_filters_unrelated_change_notes(self):
        passages = [
            {'citation': 'python312-path; version 3.12.16', 'complete_api_entry': True,
             'excerpt': 'Path.glob(pattern, *, case_sensitive=None)¶\n\nChanged in version 3.12: The case_sensitive parameter was added.'},
            {'citation': 'python313-path; version 3.13.18', 'complete_api_entry': True,
             'excerpt': 'Path.glob(pattern, *, case_sensitive=None, recurse_symlinks=False)¶\n\nChanged in version 3.12: The case_sensitive parameter was added.\n\nChanged in version 3.13: The recurse_symlinks parameter was added.'}
        ]
        answer = ai.structured_api_comparison_answer(
            'How did Path.glob differ between Python 3.12 and 3.13 for recurse_symlinks?', passages)
        self.assertIn('recurse_symlinks', answer)
        self.assertIn('No change note for the requested detail', answer)
        self.assertNotIn('Changed in version 3.12: The case_sensitive parameter was added.', answer)
        self.assertIsNone(ai.structured_api_comparison_answer(
            'How did Path.glob change between Python 3.12 and 3.13 for recursive symbolic links?', passages))

    def test_natural_language_api_detail_requires_source_terms_and_keeps_deprecation(self):
        passages = [
            {'citation': 'python312-path; version 3.12.16', 'complete_api_entry': True,
             'excerpt': 'PurePath.is_reserved()¶\n\nWith PureWindowsPath, return True if reserved under Windows; with PurePosixPath, False is always returned.'},
            {'citation': 'python313-path; version 3.13.18', 'complete_api_entry': True,
             'excerpt': ('PurePath.is_reserved()¶\n\nWith PureWindowsPath, return True if reserved under Windows; with PurePosixPath, False is always returned.\n\n'
                         'Changed in version 3.13: Windows path names that contain a colon, or end with a dot or a space, are considered reserved. UNC paths may be reserved.\n\n'
                         'Deprecated since version 3.13: Use os.path.isreserved().')}
        ]
        answer = ai.structured_api_comparison_answer(
            'How does PurePath.is_reserved differ between Python 3.12 and Python 3.13 in terms of Windows names?', passages)
        self.assertIn('Windows path names', answer)
        self.assertIn('Deprecated since version 3.13', answer)
        self.assertIsNone(ai.structured_api_comparison_answer(
            'How does PurePath.is_reserved differ between Python 3.12 and 3.13 in terms of spacecraft?', passages))

    def test_speaker_prompt_requires_local_attribution_and_comparison(self):
        prompt = ai.synthesis_prompt(
            'What does Mr. Bennet say about Lizzy?',
            [{'citation': 'book-section-1', 'excerpt': 'Lizzy has more quickness than her sisters.'}])
        self.assertIn('preserve the source\'s dialogue attribution', prompt)
        self.assertIn("do not attribute another character's adjacent statement", prompt)

    def test_pronoun_tag_uses_next_turn_vocative_to_resolve_named_speaker(self):
        passage = {'excerpt': (
            '“Lizzy is not a bit better than the others.”\n\n'
            '“They have none of them much to recommend them,” replied he: '
            '“they are all silly and ignorant like other girls; but Lizzy has '
            'something more of quickness than her sisters.”\n\n'
            '“Mr. Bennet, how can you abuse your own children?”')}
        answer = ai.dialogue_speaker_answer(
            'What does Mr. Bennet say about little Lizzy?', [passage])
        self.assertIn('attributes this statement to Mr. Bennet', answer)
        self.assertIn('Lizzy has something more of quickness', answer)
        self.assertNotIn('not a bit better', answer)

    def test_dialogue_attribution_fails_closed_without_adjacent_address(self):
        passage = {'excerpt': (
            '“Lizzy has something more of quickness than her sisters,” replied he.')}
        self.assertIsNone(ai.dialogue_speaker_answer(
            'What does Mr. Bennet say about little Lizzy?', [passage]))

    def test_dialogue_answer_path_avoids_unreliable_model_attribution(self):
        row = ('knowledge/books/pride-section-1.txt', '', None, None, 'Public Domain', 0,
               'indexed', None, None)
        excerpt = ('“They have none of them much to recommend them,” replied he: '
                   '“they are all silly and ignorant like other girls; but Lizzy has '
                   'something more of quickness than her sisters.”\n\n'
                   '“Mr. Bennet, how can you abuse your own children?”')
        passages = [{'path': row[0], 'citation': 'book-section-1', 'excerpt': excerpt}]
        with patch.object(ai, 'fts_retrieve', return_value=[row]), \
                patch.object(ai, 'context_passages', return_value=passages), \
                patch.object(ai, 'loopback_url', side_effect=AssertionError('model must not be called')):
            answer, citations = ai.ask('What does Mr. Bennet say about little Lizzy?', config={'rag': {'max_context_chars': 6000}})
        self.assertIn('Mr. Bennet', answer)
        self.assertIn('quickness than her sisters', answer)
        self.assertNotIn('Lizzy is not a bit better', answer)
        self.assertEqual(citations, ['book-section-1'])

    def test_optional_list_item_keeps_its_source_heading_and_modality(self):
        passage = {'excerpt': (
            'Additional Items to Consider Adding to an Emergency Supply Kit:\n\n'
            'Pet food, water and supplies for your pet')}
        answer = ai.structured_heading_item_answer(
            'What does this checklist say about pet supplies?', [passage])
        self.assertIn('Additional Items to Consider', answer)
        self.assertIn('Pet food, water and supplies for your pet', answer)
        self.assertIn('additional item to consider', answer)

    def test_recommended_list_item_is_not_mislabeled_as_additional(self):
        passage = {'excerpt': (
            'Recommended Items to Include in a Basic Emergency Supply Kit:\n\n'
            'Can opener (if kit contains canned food)')}
        answer = ai.structured_heading_item_answer(
            'According to this checklist, when is a can opener needed?', [passage])
        self.assertIn('Recommended Items', answer)
        self.assertIn('as a recommended item', answer)
        self.assertIn('(if kit contains canned food)', answer)
        self.assertNotIn('additional item to consider', answer)

    def test_book_author_lookup_uses_labeled_field_not_citation_metadata(self):
        passage = {'excerpt': 'Author: Jane Austen',
                   'citation': 'book section; Gutenberg #1342'}
        answer = ai.structured_metadata_answer(
            'Where can I read the name of the author of this book?', [passage])
        self.assertEqual(answer, "The author field lists Jane Austen.")
        self.assertNotIn('1342', answer)

    def test_heading_item_path_fails_closed_for_required_or_unmatched_items(self):
        required = {'excerpt': 'Required Items:\n\nPet food and water'}
        unrelated = {'excerpt': 'Additional Items to Consider:\n\nA flashlight'}
        question = 'What does this checklist say about pet supplies?'
        self.assertIsNone(ai.structured_heading_item_answer(question, [required]))
        self.assertIsNone(ai.structured_heading_item_answer(question, [unrelated]))

    def test_empty_set_answer_preserves_explicit_dictionary_contrast(self):
        excerpt = ('Curly braces or the set() function can be used to create sets. '
                   'Note: to create an empty set you have to use set(), not {}; '
                   'the latter creates an empty dictionary.')
        answer = ai.structured_empty_set_answer(
            'How can I create an empty set?', [{'excerpt': excerpt}])
        self.assertIn('use set(), not {}', answer)
        self.assertIn('empty dictionary', answer)
        self.assertIsNone(ai.structured_empty_set_answer(
            'What is an empty list?', [{'excerpt': excerpt}]))

    def test_structured_answer_path_does_not_call_model(self):
        row = ('knowledge/programming/python312-data.html', '', None, '3.12.16', 'PSF', 0,
               'indexed', None, None)
        passages = [{'path': row[0], 'citation': 'python312-data; version 3.12.16',
                     'excerpt': 'list.copy()\n\nReturn a shallow copy of the list. Similar to a[:].'}]
        config = {'rag': {'max_context_chars': 6000}}
        with patch.object(ai, 'fts_retrieve', return_value=[row]), \
                patch.object(ai, 'context_passages', return_value=passages), \
                patch.object(ai, 'loopback_url', side_effect=AssertionError('model must not be called')):
            answer, citations = ai.ask('What does list.copy() return?', config=config)
        self.assertIn('shallow copy', answer)
        self.assertEqual(citations, [passages[0]['citation']])


if __name__ == '__main__':
    unittest.main()
