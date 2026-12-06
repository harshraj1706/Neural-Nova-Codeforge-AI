import assert from 'node:assert/strict';
import test from 'node:test';
import {filtered, matched, ms, pct, stats, type Row, type Run} from '../src/data.ts';

const baseRow: Row = {
  model: 'gemini/test',
  task_id: 'scene-1:counting',
  scene_id: 'scene-1',
  instruction: 'How many?',
  expected: 2,
  prediction: '2',
  correct: true,
  latency_ms: 120,
  tokens: 10,
  error: null,
  timestamp: '2026-12-06T00:00:00Z',
  category: 'counting',
  difficulty: 'easy',
  mode: 'live',
  run_id: 'run-1',
};

test('filtered and stats compute accuracy, latency, and error counts', () => {
  const rows: Row[] = [
    baseRow,
    {...baseRow, task_id: 'scene-1:signal_state', category: 'signal_state', correct: false, error: 'HTTP 429', latency_ms: 280},
    {...baseRow, run_id: 'run-2', model: 'offline/baseline', mode: 'offline', correct: false, latency_ms: 1},
  ];
  const onlyRun1 = filtered(rows, {run: 'run-1', model: '', category: ''});
  assert.equal(onlyRun1.length, 2);
  const s = stats(onlyRun1);
  assert.equal(s.n, 2);
  assert.equal(s.correct, 1);
  assert.equal(s.errors, 1);
  assert.equal(s.accuracy, 0.5);
  assert.equal(s.latency, 200);
  assert.equal(pct(s.accuracy), '50%');
  assert.equal(ms(s.latency), '200 ms');
  assert.equal(ms(1500), '1.5 s');
});

test('matched requires complete identical task IDs across all models in a run', () => {
  const run: Run = {
    id: 'run-1',
    dataset_id: 'ds-1',
    models: ['m1', 'm2'],
    status: 'completed',
    created_at: '2026-12-06T00:00:00Z',
    task_ids: ['t1', 't2'],
    mode: 'live',
    completed: 4,
    total: 4,
  };
  const completeRows: Row[] = [
    {...baseRow, model: 'm1', task_id: 't1', category: 'counting'},
    {...baseRow, model: 'm1', task_id: 't2', category: 'signal_state'},
    {...baseRow, model: 'm2', task_id: 't1', category: 'counting'},
    {...baseRow, model: 'm2', task_id: 't2', category: 'signal_state'},
  ];
  assert.equal(matched(completeRows, run, '').length, 4);
  assert.equal(matched(completeRows, run, 'counting').length, 2);
  assert.equal(matched(completeRows.slice(0, 3), run, '').length, 0);
});
