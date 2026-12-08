#!/usr/bin/env python3
"""Evaluation-only transport adapter for an unchanged frozen local-model runner."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import runpy
import sys
from unittest import mock
from urllib import request


class IsolatedOpener:
    def __init__(self, opener, port, ledger, flush):
        self.opener, self.port, self.ledger, self.flush = opener, port, ledger, flush

    def open(self, req, data=None, timeout=None):
        original = req.full_url if isinstance(req, request.Request) else req
        allowed = {'http://127.0.0.1:11435/api/tags', 'http://127.0.0.1:11435/api/generate'}
        if original not in allowed:
            raise ValueError('Isolated validation transport rejected endpoint')
        target = original.replace(':11435/', ':'+str(self.port)+'/', 1)
        if isinstance(req, request.Request):
            forwarded = copy.copy(req)
            forwarded.full_url = target
            body = req.data if data is None else data
            method = req.get_method()
        else:
            forwarded = target
            body, method = data, 'POST' if data is not None else 'GET'
        entry = {'original_url':original, 'sent_url':target, 'method':method,
                 'body_sha256':hashlib.sha256(body or b'').hexdigest(),
                 'body_bytes':len(body or b''), 'status':'started'}
        self.ledger['requests'].append(entry)
        self.flush()
        try:
            kwargs = {'data':data}
            if timeout is not None:
                kwargs['timeout'] = timeout
            response = self.opener.open(forwarded, **kwargs)
            entry['status'] = 'response_opened'
            return response
        except BaseException as exc:
            entry.update(status='error', error_type=type(exc).__name__)
            raise
        finally:
            self.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, required=True)
    parser.add_argument('--ledger', type=Path, required=True)
    parser.add_argument('runner_args', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    runner_args = args.runner_args[1:] if args.runner_args[:1] == ['--'] else args.runner_args
    if not runner_args or not 1024 <= args.port <= 65535 or args.port == 11435:
        parser.error('Supply an isolated port and -- RUNNER ARGS')
    if args.ledger.exists():
        parser.error('Preserve existing transport ledger')
    runner = Path(runner_args[0]).resolve(strict=True)
    root = runner.parent.parent
    ledger = {'classification':'Evaluation-only transport redirection; frozen runner unchanged',
              'runner':str(runner), 'runner_sha256':hashlib.sha256(runner.read_bytes()).hexdigest(),
              'adapter_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'runner_args':runner_args[1:], 'endpoint':'http://127.0.0.1:'+str(args.port),
              'requests':[], 'status':'running'}
    args.ledger.parent.mkdir(parents=True, exist_ok=True)
    def flush():
        ledger['request_count'] = len(ledger['requests'])
        temporary = args.ledger.with_suffix(args.ledger.suffix+'.tmp')
        temporary.write_text(json.dumps(ledger,indent=2,sort_keys=True)+'\n')
        temporary.replace(args.ledger)
    flush()
    original_builder = request.build_opener
    def build(*handlers):
        # Pass all caller handlers unchanged, including its redirect refusal.
        return IsolatedOpener(original_builder(*handlers),args.port,ledger,flush)
    original_path, original_argv = sys.path[:], sys.argv[:]
    sys.path[:0] = [str(runner.parent),str(root/'src'),str(root)]
    sys.argv = [str(runner),*runner_args[1:]]
    try:
        with mock.patch.object(request,'build_opener',side_effect=build):
            runpy.run_path(str(runner),run_name='__main__')
        ledger['status'] = 'completed'
    except BaseException as exc:
        ledger.update(status='error',error_type=type(exc).__name__)
        raise
    finally:
        sys.path[:], sys.argv[:] = original_path, original_argv
        flush()


if __name__ == '__main__':
    main()
