#!/usr/bin/env python3
"""Strict offline prompt/response replay of a frozen grounded-model evaluation.

This makes zero inference requests. Exact ordered prompt hashes, fixed model and
options, call count, and complete per-case semantic records must match the prior
real run. A mismatch fails; it cannot silently fall back to the model service.
Replay proves only equivalence for recorded cases, not fresh model acceptance.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
from unittest import mock

OPTIONS = {'num_predict': 256, 'num_ctx': 2048}


def digest(data):
    return hashlib.sha256(data).hexdigest()


class ReplayMismatch(RuntimeError):
    pass


class ExactReplay:
    def __init__(self, baseline, plan):
        self.baseline = baseline
        self.plan = plan
        self.calls = baseline['model_calls']
        self.index = 0
        self.controls = []
        if baseline['total_calls'] != len(self.calls):
            raise ReplayMismatch('Baseline call count is inconsistent')
        if baseline['model'] != plan['models'][baseline['arm']]:
            raise ReplayMismatch('Baseline model/arm mismatch')

    def open(self, request, timeout=None):
        url = request if isinstance(request, str) else request.full_url
        if url == 'http://127.0.0.1:11435/api/tags' and isinstance(request, str):
            self.controls.append('tags')
            return io.BytesIO(json.dumps({'models': [{'name': k, 'digest': v} for k, v in self.plan['model_digests'].items()]}).encode())
        if url != 'http://127.0.0.1:11435/api/generate' or isinstance(request, str):
            raise ReplayMismatch('Unexpected endpoint during offline replay')
        payload = json.loads(request.data)
        if set(payload) == {'model', 'keep_alive'} and payload['keep_alive'] == 0 and payload['model'] in self.plan['models'].values():
            self.controls.append('fake_unload:'+payload['model'])
            return io.BytesIO(b'{}')
        if payload.get('model') != self.baseline['model'] or payload.get('options') != OPTIONS:
            raise ReplayMismatch('Model/options differ from frozen baseline runner')
        if self.index >= len(self.calls):
            raise ReplayMismatch('Extra inference request during replay')
        expected = self.calls[self.index]
        if digest(payload.get('prompt', '').encode()) != expected['prompt_sha256']:
            raise ReplayMismatch(f'Prompt mismatch at call {self.index + 1}')
        if not isinstance(expected.get('response'), str) or expected.get('done') is not True:
            raise ReplayMismatch('Baseline response is missing or incomplete')
        self.index += 1
        # Inference counters/durations are deliberately not imitated.
        return io.BytesIO(json.dumps({'response': expected['response'], 'done': True,
                                      'done_reason': expected.get('done_reason')}).encode())

    def finish(self):
        if self.index != len(self.calls):
            raise ReplayMismatch(f'Missing inference requests: consumed {self.index} of {len(self.calls)}')


def semantic_records(report):
    return [{k: v for k, v in row.items() if k != 'seconds'} for row in report['records']]


def verify_inputs(snapshot, plan):
    for name, sha in plan['frozen_hashes'].items():
        if digest((snapshot/name).read_bytes()) != sha:
            raise ReplayMismatch('Frozen input changed: '+name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('snapshot', 'plan', 'baseline', 'baseline-plan', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() or args.output.with_suffix('.partial.json').exists():
        parser.error('Preserve existing evidence')
    plan = json.loads(args.plan.read_text()); baseline_plan = json.loads(args.baseline_plan.read_text())
    baseline = json.loads(args.baseline.read_text()); snapshot = args.snapshot.resolve()
    baseline_snapshot = Path(baseline_plan['snapshot']).resolve()
    verify_inputs(snapshot, plan); verify_inputs(baseline_snapshot, baseline_plan)
    runner_path = 'scripts/compare_grounded_models.py'
    if (snapshot/runner_path).read_bytes() != (baseline_snapshot/runner_path).read_bytes():
        raise ReplayMismatch('Evaluation runner changed; baseline fixed-option provenance no longer equivalent')
    for key in ('models', 'model_digests', 'evidence_selection', 'answer_assembly', 'fixture'):
        if plan[key] != baseline_plan[key]:
            raise ReplayMismatch('Evaluation plan changed: '+key)
    if plan['frozen_hashes'][plan['fixture']] != baseline_plan['frozen_hashes'][baseline_plan['fixture']]:
        raise ReplayMismatch('Fixture changed')
    sys.path[:0] = [str(snapshot/'scripts'), str(snapshot/'src'), str(snapshot)]
    import compare_grounded_models as runner
    replay = ExactReplay(baseline, plan)
    def deny_network(*unused, **unused_kw):
        raise ReplayMismatch('Network access attempted during offline replay')
    def hardware(command, **kwargs):
        if command == ['/usr/sbin/sysctl', '-n', 'machdep.cpu.brand_string']:
            return baseline['host']['chip']+'\n'
        if command == ['/usr/sbin/sysctl', '-n', 'hw.memsize']:
            return str(baseline['host']['ram_bytes'])+'\n'
        raise ReplayMismatch('Unexpected subprocess metadata request')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='grounded-replay-') as directory:
        temporary = Path(directory)/'replay.json'
        argv = ['compare_grounded_models.py', '--plan', str(args.plan.resolve()), '--arm', baseline['arm'], '--output', str(temporary)]
        with mock.patch.object(sys, 'argv', argv), mock.patch.object(runner.ai.request, 'build_opener', return_value=replay), \
             mock.patch('urllib.request.OpenerDirector.open', side_effect=deny_network), \
             mock.patch('socket.socket.connect', side_effect=deny_network), \
             mock.patch.object(runner.subprocess, 'check_output', side_effect=hardware), \
             mock.patch.object(runner.m8_trial, 'sample', return_value={}), \
             mock.patch.object(runner.m8_trial, 'summarize', return_value={}):
            runner.main()
        replay.finish()
        report = json.loads(temporary.read_text())
    if semantic_records(report) != semantic_records(baseline):
        changed = [row.get('id') for row, old in zip(semantic_records(report), semantic_records(baseline)) if row != old]
        raise ReplayMismatch('Per-case retrieval/evidence/answers/citations differ: '+','.join(changed))
    report['execution'] = 'deterministic_prompt_response_replay'
    report['acceptance'] = 'Recorded-case equivalence only; no new model inference, fresh acceptance or performance measurement'
    report['real_model_calls'] = 0
    report['replayed_model_calls'] = replay.index
    report['host'] = {'baseline_host': baseline['host'], 'current_host_measured': False}
    report['resources'] = {'measured': False}
    report['replay_provenance'] = {'baseline_sha256': digest(args.baseline.read_bytes()),
        'baseline_plan_sha256': digest(args.baseline_plan.read_bytes()), 'final_plan_sha256': digest(args.plan.read_bytes()),
        'baseline_runner_sha256': digest((baseline_snapshot/runner_path).read_bytes()),
        'model_options_provenance': 'Baseline runner asserts fixed model/options; raw baseline stores prompt hash/response, not per-call model/options',
        'unrecorded_request_fields': 'Baseline format/stream/full request bytes were not recorded; their equality is not proven. This is prompt-response replay, not exact request-byte replay.',
        'case_records_identical_except_elapsed_seconds': True, 'control_requests': replay.controls}
    for row in report['records']:
        row['seconds'] = None
    for call in report['model_calls']:
        for key in ('seconds', 'prompt_eval_count', 'eval_count', 'total_duration', 'load_duration'):
            call.pop(key, None)
    with args.output.open('x') as output:
        output.write(json.dumps(report, indent=2)+'\n')
    print(json.dumps({'execution': report['execution'], 'real_model_calls': 0, 'replayed_model_calls': replay.index,
                      'case_records_identical': len(report['records'])}))


if __name__ == '__main__':
    main()
