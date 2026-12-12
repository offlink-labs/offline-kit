"""An opt-in, extractive model check using only the bundled packing list."""
from hashlib import sha256
from http.client import HTTPConnection, HTTPException
import json

from .onboarding import OnboardingError

MODEL = 'gemma3:1b'
QUESTION = 'What does the blue travel pouch hold?'


def ask_packing_list(samples, document):
    # Read only the app resource. The workspace copy has already passed the
    # sample receipt, hash and index checks. Never send user files or paths.
    raw = (samples.bundle / 'packing-list.md').read_bytes()
    if sha256(raw).hexdigest() != document['sha256']:
        raise OnboardingError('The packing list changed. Reopen the examples and try again.')
    text = raw.decode('utf-8')
    passage = next((line for line in text.splitlines() if line.startswith('The blue travel pouch holds ')), None)
    if not passage:
        raise OnboardingError('The packing list is unavailable. Check the bundled examples.')
    excerpt = passage.split('. ', 1)[0] + '.'
    payload = {
        'model': MODEL, 'stream': False,
        'prompt': (f'Extract one complete sentence verbatim from the document below that answers "{QUESTION}" '
                   f'Return the exact sentence with no commentary.\n\n{text}'),
        'options': {'temperature': 0, 'num_predict': 64, 'num_ctx': 2048},
    }
    # Direct loopback connection with no environment proxy or redirect handling.
    connection = HTTPConnection('127.0.0.1', 11434, timeout=45)
    try:
        connection.request('POST', '/api/generate', json.dumps(payload),
                           {'Content-Type': 'application/json'})
        response = connection.getresponse()
        if response.status == 404:
            raise OnboardingError('The gemma3:1b model is missing. Choose a Mac with it installed or skip this step.')
        if response.status != 200:
            raise OnboardingError('Local Ollama could not answer. Check the model and retry.')
        body = response.read(16385)
        if len(body) > 16384:
            raise OnboardingError('The local answer was too long. Try again.')
        result = json.loads(body)
    except (OSError, HTTPException, json.JSONDecodeError, UnicodeError):
        raise OnboardingError('Open Ollama on this Mac with gemma3:1b installed, then try again.') from None
    finally:
        connection.close()
    if (not isinstance(result, dict) or result.get('done') is not True or
            result.get('model') != MODEL or not isinstance(result.get('response'), str)):
        raise OnboardingError('The local model returned an incomplete answer. Try again.')
    answer = result['response'].strip().strip('“”"')
    if answer != excerpt:
        raise OnboardingError('The answer did not match the packing list. Review the passage and try again.')
    return {'answer': answer, 'source': document['path'], 'model': MODEL, 'excerpt': excerpt}
