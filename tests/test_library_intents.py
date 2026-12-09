"""Regression coverage for local discovery routing without a configured model."""
from pathlib import Path
import tempfile
import unittest

from fastapi import HTTPException, Request

import index
from offline_kit.library_intents import classify
from offline_kit.web import ChatRequest, create_app


class LibraryIntentsTest(unittest.TestCase):
    def test_classification(self):
        cases = {
            'what local sources do I have access to?': ('inventory', '', ''),
            'what content is on my drive': ('inventory', '', ''),
            'what’s in my library': ('inventory', '', ''),
            'show me my code about caching': ('browse', 'Repos', 'caching'),
            'show me the repo Woodland': ('browse', 'Repos', 'Woodland'),
            'what books do I have to read?': ('browse', 'Read', ''),
            'I want to read about botany': ('browse', 'Read', 'botany'),
            'what documents about trail closures?': ('browse', 'Docs', 'trail closures'),
            'what files do we have?': ('browse', 'Docs', ''),
            'I want to watch Ocean': ('browse', 'Movies', 'Ocean'),
            'show me Kiwix Wikipedia': ('browse', 'Kiwix', 'Wikipedia'),
            'Where is Montréal?': ('place', 'Maps', 'Montréal'),
            'Find Paris on the map': ('place', 'Maps', 'Paris'),
            'I want to listen to jazz': ('browse', 'Music', 'jazz'),
            'What songs do I have?': ('browse', 'Music', ''),
            'What tracks are in my library?': ('browse', 'Music', ''),
            'What documents does this cite?': None,
            'Where is this function defined?': None,
        }
        for prompt, expected in cases.items():
            with self.subTest(prompt=prompt):
                self.assertEqual(classify(prompt), expected)

    def test_chat_discovers_local_sources_without_a_model(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            for folder in ('knowledge/docs', 'knowledge/repos/Woodland/.git', 'config', 'index'):
                (root / folder).mkdir(parents=True)
            (root / 'knowledge/docs/Field Notes.txt').write_text('Trail closures are posted at the gate.')
            (root / 'knowledge/repos/Woodland/README.md').write_text('Woodland repository notes.')
            self.assertEqual(index.scan(root=root), 0)
            app = create_app(root, login_password='fixture-only', model_probe=lambda _: False, model_list_probe=lambda: [])
            endpoints = {route.path: route.endpoint for route in app.routes if hasattr(route, 'endpoint')}
            token = endpoints['/api/session']()['csrf_token']
            request = Request({'type': 'http', 'scheme': 'http', 'path': '/api/chat',
                               'headers': [(b'host', b'127.0.0.1'), (b'origin', b'http://127.0.0.1'),
                                           (b'x-csrf-token', token.encode())]})
            for prompt, fragment in {
                'what local sources do I have access to?': 'Sources tracked by Offline Kit',
                'what content is on my drive?': 'Docs: 1 tracked',
                'what’s in my library?': 'text-searchable',
                'show me the repo Woodland': 'knowledge/repos/Woodland',
                'what books do I have to read?': 'Field Notes.txt',
                'what documents about trail closures?': 'Field Notes.txt',
                'I want to watch': 'No tracked sources in Movies',
                'show me kiwix': 'No tracked sources in Kiwix',
                'I want to listen to jazz': 'No tracked Music results',
                'what songs do I have?': 'No tracked sources in Music',
                'find Paris on the map': 'Gazetteer not installed',
            }.items():
                with self.subTest(prompt=prompt):
                    result = endpoints['/api/chat'](ChatRequest(prompt=prompt, model='absent'), request)
                    self.assertIn(fragment, result['answer'])
            with self.assertRaisesRegex(HTTPException, 'Selected local model unavailable'):
                endpoints['/api/chat'](ChatRequest(prompt='What documents does this cite?', model='absent'), request)

    def test_populated_categories_have_resolvable_sources(self):
        import wave
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            paths = {
                'knowledge/read/Botany.txt': 'Botany field guide.',
                'knowledge/docs/Inventory.txt': 'Inventory document.',
                'knowledge/movies/Ocean.mp4': 'synthetic media metadata fixture',
                'knowledge/kiwix/Wikipedia.zim': 'synthetic archive metadata fixture',
                'knowledge/maps/Routes.geojson': '{"type":"FeatureCollection","features":[]}',
                'knowledge/repos/Woodland/README.md': 'Woodland code.',
            }
            for name, body in paths.items():
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(body)
            (root / 'knowledge/repos/Woodland/.git').mkdir()
            music = root / 'knowledge/music/Jazz.wav'
            music.parent.mkdir()
            with wave.open(str(music), 'wb') as audio:
                audio.setnchannels(1)
                audio.setsampwidth(2)
                audio.setframerate(8000)
                audio.writeframes(b'\0' * 16000)
            index.scan(root=root)
            app = create_app(root, login_password='fixture-only', model_probe=lambda _: False, model_list_probe=lambda: [])
            app.state.music.lock.acquire()
            app.state.music.scan()
            endpoints = {route.path: route.endpoint for route in app.routes if hasattr(route, 'endpoint')}
            token = endpoints['/api/session']()['csrf_token']
            request = Request({'type':'http', 'scheme':'http', 'path':'/api/chat',
                               'headers':[(b'host',b'127.0.0.1'),(b'origin',b'http://127.0.0.1'),
                                          (b'x-csrf-token',token.encode())]})
            cases = {
                'show me the repo Woodland': 'Woodland',
                'I want to read Botany': 'Botany',
                'what documents about Inventory': 'Inventory',
                'I want to watch Ocean': 'Ocean',
                'show me kiwix Wikipedia': 'Wikipedia',
                'show me maps Routes': 'Routes',
                'I want to listen to Jazz': 'Jazz',
                'what songs do I have': 'Jazz',
                'what tracks do I have': 'Jazz',
                'what artists do I have': 'track',
                'what albums do I have': 'track',
            }
            for prompt, expected in cases.items():
                with self.subTest(prompt=prompt):
                    result = endpoints['/api/chat'](ChatRequest(prompt=prompt, model='absent'),request)
                    self.assertIn(expected,result['answer'])
                    self.assertTrue(result['citations'], result)
                    for ref in result['citations']:
                        if ref['kind'] == 'local_file':
                            detail = next(route.endpoint for route in app.routes if getattr(route, 'path', None) == '/api/items/{item_id}' and 'GET' in route.methods)
                            item = detail(ref['item_id'])
                            self.assertEqual(item['path'], ref['path'])
                            self.assertIsNotNone(item['size'])
                        elif ref.get('track_id'):
                            self.assertEqual(app.state.music.lookup(ref['track_id'])['title'], 'Jazz')
                        else:
                            self.assertIn(ref['category'], ('Repos', 'Music', 'Maps'))


if __name__ == '__main__':
    unittest.main()
