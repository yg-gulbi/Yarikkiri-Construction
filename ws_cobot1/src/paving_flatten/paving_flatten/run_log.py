"""실행 로그: docs/parts/flatten/logging.md 형식 (run.json · events.log · samples.csv · summary.json)."""
import csv
import json
import os
import queue
import subprocess
import threading
import time
from datetime import datetime


def _git(repo, *args):
    try:
        return subprocess.run(['git', '-C', repo, *args], capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception as e:  # noqa: BLE001 - 기록용
        return f'unavailable: {e}'


class RunLog:
    def __init__(self, log_root, step, mode, test_id, command, config, repo=None):
        self.run_id = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{step}_{mode}"
        self.dir = os.path.join(log_root, self.run_id)
        os.makedirs(self.dir, exist_ok=False)
        repo = repo or os.path.dirname(os.path.dirname(os.path.abspath(log_root)))
        self.info = {
            'run_id': self.run_id,
            'test_id': test_id,
            'start': datetime.now().astimezone().isoformat(timespec='milliseconds'),
            'end': None,
            'command': command,
            'git': {
                'branch': _git(repo, 'rev-parse', '--abbrev-ref', 'HEAD'),
                'commit': _git(repo, 'rev-parse', 'HEAD'),
                'status_short': _git(repo, 'status', '--short'),
            },
            'config': config,
            'result': 'running',
        }
        self._events = open(os.path.join(self.dir, 'events.log'), 'a', buffering=1, encoding='utf-8')
        self._q = queue.Queue()
        self._csv_file = None
        self._writer_thread = None
        self._write_run_json()
        self.event('INFO', f'run start {self.run_id}')

    def _write_run_json(self):
        with open(os.path.join(self.dir, 'run.json'), 'w', encoding='utf-8') as f:
            json.dump(self.info, f, ensure_ascii=False, indent=2)

    def set_info(self, **kw):
        self.info.update(kw)
        self._write_run_json()

    def event(self, level, msg):
        self._events.write(f"{datetime.now().astimezone().isoformat(timespec='milliseconds')} {level} {msg}\n")

    def open_samples(self, columns):
        self.columns = list(columns)
        self._csv_file = open(os.path.join(self.dir, 'samples.csv'), 'w', newline='', encoding='utf-8')
        w = csv.writer(self._csv_file)
        w.writerow(self.columns)
        self._csv_file.flush()

        def run():
            last = time.monotonic()
            while True:
                row = self._q.get()
                if row is None:
                    break
                w.writerow(row)
                if time.monotonic() - last > 1.0:
                    self._csv_file.flush()
                    last = time.monotonic()
            self._csv_file.flush()

        self._writer_thread = threading.Thread(target=run, daemon=True)
        self._writer_thread.start()

    def add(self, row):
        self._q.put(row)

    def finish(self, result, summary=None, **extra):
        if self._writer_thread:
            self._q.put(None)
            self._writer_thread.join(timeout=5)
            self._csv_file.close()
        if summary is not None:
            with open(os.path.join(self.dir, 'summary.json'), 'w', encoding='utf-8') as f:
                json.dump(summary, f, ensure_ascii=False, indent=2)
        self.info.update(extra)
        self.info['result'] = result
        self.info['end'] = datetime.now().astimezone().isoformat(timespec='milliseconds')
        self._write_run_json()
        self.event('INFO', f'run end result={result}')
        self._events.close()
