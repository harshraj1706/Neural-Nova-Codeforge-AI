import {useEffect, useState} from 'react';
import {
  Activity, AlertTriangle, BarChart3, CheckCircle2, Database, Download,
  FileText, GitCompare, Layers3, ListFilter, RefreshCw, ScanEye,
  Settings as SettingsIcon, ShieldCheck, Timer, TriangleAlert, XCircle,
} from 'lucide-react';
import {
  allFilters, api, date, filtered, groups, matched, ms, pct, readable, show,
  stats, uniq, type Filter, type Model, type Row, type Run, type State,
} from './data';
import {Bars, Button, Empty, Field, LinkBtn, Metric, Modal, Panel, RunTable, Tag} from './ui';

type Nav = (page: string) => void;
type Act = (key: string, work: () => Promise<unknown>, success: string) => Promise<void>;
type ViewProps = {
  data: State;
  go: Nav;
  act: Act;
  busy: string;
  models: Model[];
  run: string;
  openRun: (r: Run) => void;
  refreshModels?: (force?: boolean) => Promise<void>;
};

type RunSummary = {
  count: number;
  correct: number;
  errors: number;
  accuracy: number | null;
  error_rate: number | null;
  avg_latency_ms: number | null;
  by_category: Record<string, {count: number; correct: number; errors: number; accuracy: number | null; error_rate: number | null; avg_latency_ms: number | null}>;
  by_difficulty: Record<string, {count: number; correct: number; errors: number; accuracy: number | null}>;
  by_model: Record<string, {count: number; correct: number; errors: number; accuracy: number | null; avg_latency_ms: number | null}>;
  by_mode: Record<string, {count: number; correct: number; errors: number; accuracy: number | null}>;
  confusion: Record<string, Record<string, Record<string, number>>>;
  sets: Record<string, {tp: number; fp: number; fn: number; precision: number | null; recall: number | null; f1: number | null}>;
  comparison: {comparable: boolean; reason: string; task_count: number; models: string[]};
};

type RunDetail = {run: Run; rows: Row[]; metrics: RunSummary};

function useRunDetail(runId: string) {
  const [detail, setDetail] = useState<RunDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState('');

  useEffect(() => {
    if (!runId) {
      setDetail(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setErr('');
    api<RunDetail>('/api/runs/' + encodeURIComponent(runId))
      .then((res) => {
        if (!cancelled) setDetail(res);
      })
      .catch((e) => {
        if (!cancelled) setErr(e instanceof Error ? e.message : 'Unable to load run details.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [runId]);

  return {detail, loading, err};
}

function RowInspectorModal({row, data, close}: {row: Row; data: State; close: () => void}) {
  const task = data.tasks.find((t) => t.id === row.task_id);
  const sceneUrl = task?.image_url || data.scenes.find((s) => s.id === row.scene_id)?.image_url || `/api/scenes/${row.scene_id}/image`;
  return (
    <Modal title={`Attempt · ${row.task_id}`} close={close}>
      <div className="inspect-grid">
        <img src={sceneUrl} alt={`Traffic scene ${row.scene_id}`} />
        <div>
          <div className="tag-row">
            <Tag text={row.model} />
            <Tag text={readable(row.category)} />
            <Tag text={row.mode} />
            <Tag text={row.error ? 'Provider error' : row.correct ? 'Match' : 'Miss'} tone={row.correct && !row.error ? 'green' : 'red'} />
          </div>
          <h3>{row.instruction}</h3>
          <dl>
            <dt>Expected reference</dt>
            <dd className="mono">{show(row.expected)}</dd>
            <dt>Model prediction</dt>
            <dd className="mono">{row.prediction === null || row.prediction === undefined ? '—' : show(row.prediction)}</dd>
            {row.error && (
              <>
                <dt>Provider error</dt>
                <dd className="error-text">{row.error}</dd>
              </>
            )}
            <dt>Timing &amp; tokens</dt>
            <dd>{ms(row.latency_ms)} · {row.tokens ?? 'unavailable'} tokens · {date(row.timestamp)}</dd>
          </dl>
        </div>
      </div>
    </Modal>
  );
}

function AttemptTable({rows, data}: {rows: Row[]; data: State}) {
  const [inspect, setInspect] = useState<Row | null>(null);
  if (!rows.length) return <Empty>No recorded attempts match the current selection.</Empty>;
  return (
    <>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Task</th>
              <th>Model</th>
              <th>Category</th>
              <th>Reference</th>
              <th>Prediction / Error</th>
              <th>Outcome</th>
              <th>Latency</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={`${r.run_id}:${r.task_id}:${r.model}`}>
                <td>
                  <button className="textbtn mono" onClick={() => setInspect(r)}>
                    {r.task_id}
                  </button>
                </td>
                <td className="mono">{r.model}</td>
                <td>{readable(r.category)}</td>
                <td className="mono cell-clip" title={show(r.expected)}>{show(r.expected)}</td>
                <td className="mono cell-clip" title={r.error || show(r.prediction)}>
                  {r.error ? <span className="error-text">{r.error}</span> : show(r.prediction)}
                </td>
                <td>
                  <Tag
                    text={r.error ? 'Error' : r.correct ? 'Match' : 'Miss'}
                    tone={r.error ? 'amber' : r.correct ? 'green' : 'red'}
                  />
                </td>
                <td>{ms(r.latency_ms)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {inspect && <RowInspectorModal row={inspect} data={data} close={() => setInspect(null)} />}
    </>
  );
}

export function Analytics({data, run, go}: ViewProps) {
  const [filter, setFilter] = useState<Filter>({...allFilters, run});
  useEffect(() => {
    if (run) setFilter((f) => ({...f, run}));
  }, [run]);

  const [inspectRunDetail, setInspectRunDetail] = useState<RunDetail | null>(null);
  const activeRunId = filter.run || data.runs[0]?.id || '';
  const {detail} = useRunDetail(activeRunId);
  useEffect(() => {
    setInspectRunDetail(detail);
  }, [detail]);

  const rows = filtered(data.rows, filter);
  const summary = stats(rows);
  const runOptions = uniq(data.rows.map((r) => r.run_id));
  const modelOptions = uniq(data.rows.map((r) => r.model));
  const categoryOptions = uniq(data.rows.map((r) => r.category));

  const confusionEntries = Object.entries(inspectRunDetail?.metrics.confusion || {});
  const setEntries = Object.entries(inspectRunDetail?.metrics.sets || {});

  return (
    <>
      <div className="toolbar">
        <span className="toolbar-label"><ListFilter size={15} /> Filters</span>
        <select aria-label="Filter by run" value={filter.run} onChange={(e) => setFilter({...filter, run: e.target.value})}>
          <option value="">All runs</option>
          {runOptions.map((id) => <option key={id} value={id}>{id}</option>)}
        </select>
        <select aria-label="Filter by model" value={filter.model} onChange={(e) => setFilter({...filter, model: e.target.value})}>
          <option value="">All models</option>
          {modelOptions.map((m) => <option key={m} value={m}>{m}</option>)}
        </select>
        <select aria-label="Filter by category" value={filter.category} onChange={(e) => setFilter({...filter, category: e.target.value})}>
          <option value="">All categories</option>
          {categoryOptions.map((c) => <option key={c} value={c}>{readable(c)}</option>)}
        </select>
        {(filter.run || filter.model || filter.category) && (
          <Button onClick={() => setFilter(allFilters)}>Reset</Button>
        )}
        <Tag text={`${rows.length} attempts`} />
      </div>

      <div className="metrics">
        <Metric title="Filtered attempts" value={summary.n} note={`${summary.correct} exact matches`} icon={BarChart3} tone="mint" />
        <Metric title="Exact-match accuracy" value={pct(summary.accuracy)} note="Errors count as misses" icon={CheckCircle2} tone="amber" />
        <Metric title="Mean latency" value={ms(summary.latency)} note="Includes timed failures" icon={Timer} tone="blue" />
        <Metric title="Provider errors" value={summary.errors} note={summary.n ? `${Math.round((summary.errors / summary.n) * 100)}% error rate` : 'No attempts'} icon={TriangleAlert} tone="violet" />
      </div>

      <div className="overview-grid">
        <Panel title="Accuracy by category" icon={Layers3}>
          <Bars rows={rows} dimension="category" measure="accuracy" />
        </Panel>
        <Panel title="Accuracy by model" icon={Activity}>
          <Bars rows={rows} dimension="model" measure="accuracy" />
        </Panel>
      </div>

      <div className="overview-grid">
        <Panel title="Accuracy by difficulty" icon={ShieldCheck}>
          <Bars rows={rows} dimension="difficulty" measure="accuracy" />
        </Panel>
        <Panel title="Mean latency by model" icon={Timer}>
          <Bars rows={rows} dimension="model" measure="latency" />
        </Panel>
      </div>

      {activeRunId && (confusionEntries.length > 0 || setEntries.length > 0) && (
        <div className="overview-grid">
          <Panel title={`Set retrieval metrics · ${activeRunId}`} icon={Layers3}>
            {setEntries.length ? (
              <div className="scroll">
                <table>
                  <thead>
                    <tr><th>Category</th><th>TP</th><th>FP</th><th>FN</th><th>Precision</th><th>Recall</th><th>F1</th></tr>
                  </thead>
                  <tbody>
                    {setEntries.map(([cat, m]) => (
                      <tr key={cat}>
                        <td>{readable(cat)}</td>
                        <td>{m.tp}</td><td>{m.fp}</td><td>{m.fn}</td>
                        <td>{pct(m.precision)}</td><td>{pct(m.recall)}</td><td>{pct(m.f1)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : <Empty>No set-valued tasks in this run.</Empty>}
          </Panel>

          <Panel title={`Confusion summary · ${activeRunId}`} icon={AlertTriangle}>
            {confusionEntries.length ? (
              <div className="confusion-list">
                {confusionEntries.map(([cat, matrix]) => (
                  <div key={cat} className="confusion-block">
                    <strong>{readable(cat)}</strong>
                    {Object.entries(matrix).map(([expectedLabel, preds]) => (
                      <div key={expectedLabel} className="confusion-row">
                        <span className="mono">{expectedLabel}</span>
                        <span>→ {Object.entries(preds).map(([p, count]) => `${p} (${count})`).join(', ')}</span>
                      </div>
                    ))}
                  </div>
                ))}
              </div>
            ) : <Empty>No categorical tasks in this run.</Empty>}
          </Panel>
        </div>
      )}

      <Panel
        title="Attempt log"
        icon={ScanEye}
        extra={<LinkBtn onClick={() => go('comparison')}>Compare models</LinkBtn>}
      >
        <AttemptTable rows={rows.slice(0, 100)} data={data} />
      </Panel>
    </>
  );
}

export function Comparison({data, run, go}: ViewProps) {
  const multiModelRun = data.runs.find((r) => r.models.length >= 2);
  const [selectedRunId, setSelectedRunId] = useState(run || multiModelRun?.id || data.runs[0]?.id || '');
  const [category, setCategory] = useState('');

  useEffect(() => {
    if (run) setSelectedRunId(run);
  }, [run]);

  const activeRun = data.runs.find((r) => r.id === selectedRunId) ?? multiModelRun ?? data.runs[0];
  const {detail} = useRunDetail(activeRun?.id || '');
  const cohort = activeRun ? matched(data.rows, activeRun, category) : [];
  const categories = uniq(data.rows.filter((r) => r.run_id === activeRun?.id).map((r) => r.category));
  const compInfo = detail?.metrics.comparison;
  const isComparable = cohort.length > 0 && (compInfo ? compInfo.comparable : true);

  const byTask = groups(cohort, (r) => r.task_id);
  const byModel = activeRun ? activeRun.models.map((m) => ({model: m, ...stats(cohort.filter((r) => r.model === m))})) : [];

  return (
    <>
      <div className="toolbar">
        <span className="toolbar-label"><GitCompare size={15} /> Paired run</span>
        <select aria-label="Select run to compare" value={activeRun?.id || ''} onChange={(e) => setSelectedRunId(e.target.value)}>
          {data.runs.map((r) => (
            <option key={r.id} value={r.id}>
              {r.id} · {r.models.length} model{r.models.length === 1 ? '' : 's'} ({r.mode})
            </option>
          ))}
        </select>
        <select aria-label="Filter comparison category" value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">All categories</option>
          {categories.map((c) => <option key={c} value={c}>{readable(c)}</option>)}
        </select>
        {activeRun && <Tag text={`${activeRun.task_ids.length} paired tasks`} tone={isComparable ? 'green' : 'amber'} />}
      </div>

      {activeRun ? (
        <>
          <Panel
            title="Comparability gate"
            icon={ShieldCheck}
            extra={<Tag text={isComparable ? 'Matched cohort' : 'Not comparable'} tone={isComparable ? 'green' : 'amber'} />}
          >
            <div className="body">
              <p className="explain">
                {compInfo?.reason || (isComparable ? 'Each model attempted the exact same task IDs in this run.' : 'Select a completed multi-model run in a single mode to compare matched task IDs.')}
              </p>
              {!isComparable && (
                <div className="actions-row">
                  <LinkBtn onClick={() => go('evaluation')}>Queue a paired multi-model run</LinkBtn>
                </div>
              )}
            </div>
          </Panel>

          <div className="metrics">
            {byModel.map((m, idx) => (
              <Metric
                key={m.model}
                title={m.model}
                value={pct(m.accuracy)}
                note={`${m.correct}/${m.n} matches · ${m.errors} errors · ${ms(m.latency)}`}
                icon={GitCompare}
                tone={['mint', 'amber', 'blue', 'violet'][idx % 4]}
              />
            ))}
          </div>

          {isComparable ? (
            <>
              <div className="overview-grid">
                <Panel title="Matched accuracy by model" icon={BarChart3}>
                  <Bars rows={cohort} dimension="model" measure="accuracy" />
                </Panel>
                <Panel title="Matched latency by model" icon={Timer}>
                  <Bars rows={cohort} dimension="model" measure="latency" />
                </Panel>
              </div>

              <Panel title="Task-by-task paired outcomes" icon={Layers3}>
                <div className="scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>Task ID</th>
                        <th>Category</th>
                        <th>Reference</th>
                        {activeRun.models.map((m) => <th key={m} className="mono">{m}</th>)}
                      </tr>
                    </thead>
                    <tbody>
                      {byTask.map(([taskId, taskRows]) => {
                        const first = taskRows[0];
                        return (
                          <tr key={taskId}>
                            <td className="mono">{taskId}</td>
                            <td>{readable(first.category)}</td>
                            <td className="mono">{show(first.expected)}</td>
                            {activeRun.models.map((m) => {
                              const row = taskRows.find((r) => r.model === m);
                              if (!row) return <td key={m}>—</td>;
                              return (
                                <td key={m}>
                                  <div className="paired-cell">
                                    <Tag
                                      text={row.error ? 'Error' : row.correct ? 'Match' : 'Miss'}
                                      tone={row.error ? 'amber' : row.correct ? 'green' : 'red'}
                                    />
                                    <span className="mono cell-clip" title={row.error || show(row.prediction)}>
                                      {row.error || show(row.prediction)}
                                    </span>
                                  </div>
                                </td>
                              );
                            })}
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </Panel>
            </>
          ) : (
            <Empty>Select a completed run with at least two models in the same mode and identical task IDs.</Empty>
          )}
        </>
      ) : (
        <Empty>No evaluation runs recorded yet. Queue a run in Model Evaluation.</Empty>
      )}
    </>
  );
}

export function Reports({data, run, openRun, act, busy}: ViewProps) {
  const [selectedId, setSelectedId] = useState(run || data.runs[0]?.id || '');
  useEffect(() => {
    if (run) setSelectedId(run);
  }, [run]);

  const activeRun = data.runs.find((r) => r.id === selectedId) ?? data.runs[0];
  const {detail, loading, err} = useRunDetail(activeRun?.id || '');
  const [markdownPreview, setMarkdownPreview] = useState('');

  useEffect(() => {
    if (!activeRun?.id) {
      setMarkdownPreview('');
      return;
    }
    let cancelled = false;
    fetch(`/api/runs/${encodeURIComponent(activeRun.id)}/report.md`)
      .then((res) => (res.ok ? res.text() : ''))
      .then((txt) => {
        if (!cancelled) setMarkdownPreview(txt);
      })
      .catch(() => {
        if (!cancelled) setMarkdownPreview('');
      });
    return () => {
      cancelled = true;
    };
  }, [activeRun?.id]);

  return (
    <>
      <div className="form-grid">
        <Panel title="Saved evaluation runs" icon={Database}>
          <RunTable
            runs={data.runs}
            select={(r) => {
              setSelectedId(r.id);
              openRun(r);
            }}
          />
        </Panel>

        <Panel
          title={activeRun ? `Export · ${activeRun.id}` : 'Export report'}
          icon={FileText}
          extra={activeRun && <Tag text={activeRun.mode} tone={activeRun.mode === 'live' ? 'green' : ''} />}
        >
          {activeRun ? (
            <div className="body form">
              <div className="facts">
                <div>Dataset<b className="mono">{activeRun.dataset_id}</b></div>
                <div>Progress<b>{activeRun.completed} / {activeRun.total}</b></div>
              </div>
              <p className="hint">
                CSV escapes spreadsheet formulas and keeps one row per attempt. JSON includes run metadata, metrics and raw attempt records. Markdown summarizes category findings and limitations.
              </p>
              <div className="download-row">
                <a className="btn primary" href={`/api/runs/${encodeURIComponent(activeRun.id)}/report.csv`} download={`${activeRun.id}.csv`}>
                  <Download size={15} /> CSV
                </a>
                <a className="btn" href={`/api/runs/${encodeURIComponent(activeRun.id)}/report.json`} download={`${activeRun.id}.json`}>
                  <Download size={15} /> JSON
                </a>
                <a className="btn" href={`/api/runs/${encodeURIComponent(activeRun.id)}/report.md`} download={`${activeRun.id}.md`}>
                  <Download size={15} /> Markdown
                </a>
                {(activeRun.status === 'interrupted' || activeRun.status === 'failed') && (
                  <Button
                    primary
                    disabled={!!busy}
                    onClick={() =>
                      void act(
                        'resume',
                        () => api(`/api/runs/${encodeURIComponent(activeRun.id)}/resume`, {}),
                        `Resumed ${activeRun.id}. Remaining tasks queued.`,
                      )
                    }
                  >
                    <RefreshCw size={14} /> {busy === 'resume' ? 'Resuming…' : 'Resume run'}
                  </Button>
                )}
              </div>
              {err && <p className="error-text">{err}</p>}
              {loading && <p className="hint">Loading run summary…</p>}
              {detail && (
                <div className="facts">
                  <div>Overall accuracy<b>{pct(detail.metrics.accuracy)}</b></div>
                  <div>Provider errors<b>{detail.metrics.errors}</b></div>
                </div>
              )}
            </div>
          ) : (
            <Empty>Run an evaluation to export reports.</Empty>
          )}
        </Panel>
      </div>

      {markdownPreview && (
        <Panel title="Markdown report preview" icon={FileText}>
          <pre className="report-preview">{markdownPreview}</pre>
        </Panel>
      )}

      {detail && (
        <Panel title={`Recorded predictions · ${activeRun?.id}`} icon={ScanEye}>
          <AttemptTable rows={detail.rows} data={data} />
        </Panel>
      )}
    </>
  );
}

export function Settings({data, models, busy, refreshModels}: ViewProps) {
  const [probing, setProbing] = useState(false);

  async function probe() {
    if (!refreshModels) return;
    setProbing(true);
    try {
      await refreshModels(true);
    } finally {
      setProbing(false);
    }
  }

  return (
    <div className="form-grid">
      <Panel
        title="Provider & model discovery"
        icon={SettingsIcon}
        extra={
          refreshModels && (
            <Button onClick={probe} disabled={probing || !!busy}>
              <RefreshCw size={14} /> {probing ? 'Checking…' : 'Refresh status'}
            </Button>
          )
        }
      >
        <div className="body model-list">
          <p className="hint">
            Server-side adapters run a 96 × 96 blue-square PNG probe to verify vision capability. API credentials remain on the server and are never exposed to the browser.
          </p>
          {models.map((m) => (
            <div key={m.model} className="model-option">
              {m.available ? <CheckCircle2 size={18} className="mint" /> : <XCircle size={18} className="red" />}
              <div>
                <small>{m.provider}</small>
                <strong>{m.model}</strong>
                <p>{m.detail}</p>
                {m.rate_limits && Object.keys(m.rate_limits).length > 0 && (
                  <small className="mono">
                    Limits: {Object.entries(m.rate_limits).map(([k, v]) => `${k}=${v}`).join(' · ')}
                  </small>
                )}
              </div>
              <Tag text={m.available ? (m.provider === 'offline' ? 'Offline' : 'Available') : 'Unavailable'} tone={m.available ? 'green' : 'amber'} />
            </div>
          ))}
          {!models.length && <Empty>No model status available yet.</Empty>}
        </div>
      </Panel>

      <Panel title="Workspace runtime settings" icon={Database}>
        <div className="body">
          <dl className="settings-dl">
            {Object.entries(data.settings).map(([key, val]) => (
              <div key={key} className="settings-row">
                <dt>{readable(key)}</dt>
                <dd className="mono">{show(val)}</dd>
              </div>
            ))}
            <div className="settings-row">
              <dt>Stored scenes</dt>
              <dd className="mono">{data.scenes.length}</dd>
            </div>
            <div className="settings-row">
              <dt>Stored datasets</dt>
              <dd className="mono">{data.datasets.length}</dd>
            </div>
            <div className="settings-row">
              <dt>Validated tasks</dt>
              <dd className="mono">{data.tasks.length}</dd>
            </div>
            <div className="settings-row">
              <dt>Evaluation runs</dt>
              <dd className="mono">{data.runs.length}</dd>
            </div>
          </dl>
          <p className="hint">
            This benchmark evaluates synthetic top-down intersections under Innodata Track 2. Offline baseline outputs are clearly separated from live vision inference.
          </p>
        </div>
      </Panel>
    </div>
  );
}
