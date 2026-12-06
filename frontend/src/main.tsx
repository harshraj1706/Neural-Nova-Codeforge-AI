import {StrictMode, useCallback, useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {
  Activity, BarChart3, Database, FileText, FlaskConical, GitCompare,
  Layers3, LayoutDashboard, Search, Settings as SettingsIcon,
} from 'lucide-react';
import {api, type Model, type Run, type State} from './data';
import {Datasets, Evaluation, Explorer, Factory, Overview} from './workbench';
import {Analytics, Comparison, Reports, Settings} from './analysis';
import './styles.css';

const PAGES = [
  {id: 'overview', label: 'Overview', icon: LayoutDashboard, subtitle: 'Pipeline status, synthetic scenes and recent runs'},
  {id: 'datasets', label: 'Dataset Generator', icon: Database, subtitle: 'Generate deterministic seeded intersections'},
  {id: 'factory', label: 'Task Factory', icon: Layers3, subtitle: 'Derive and validate visual reasoning tasks'},
  {id: 'explorer', label: 'Task Explorer', icon: Search, subtitle: 'Inspect questions, references and bounding evidence'},
  {id: 'evaluation', label: 'Model Evaluation', icon: FlaskConical, subtitle: 'Run offline control or verified vision models'},
  {id: 'analytics', label: 'Analytics', icon: BarChart3, subtitle: 'Category accuracy, latency and confusion breakdown'},
  {id: 'comparison', label: 'Model Comparison', icon: GitCompare, subtitle: 'Matched task-ID comparisons across models'},
  {id: 'reports', label: 'Reports', icon: FileText, subtitle: 'Download CSV, JSON and Markdown audit reports'},
  {id: 'settings', label: 'Settings', icon: SettingsIcon, subtitle: 'Server-side provider discovery and runtime info'},
] as const;

const EMPTY_STATE: State = {datasets: [], scenes: [], tasks: [], runs: [], rows: [], settings: {}};

function App() {
  const [page, setPage] = useState<string>('overview');
  const [data, setData] = useState<State>(EMPTY_STATE);
  const [models, setModels] = useState<Model[]>([]);
  const [busy, setBusy] = useState('');
  const [selectedRun, setSelectedRun] = useState('');
  const [notice, setNotice] = useState<{tone: 'ok' | 'err'; text: string} | null>(null);
  const [loading, setLoading] = useState(true);

  const loadState = useCallback(async () => {
    const next = await api<State>('/api/state');
    setData(next);
    return next;
  }, []);

  const loadModels = useCallback(async (force = false) => {
    const res = await api<{models: Model[]}>(force ? '/api/models?refresh=true' : '/api/models');
    setModels(res.models);
  }, []);

  useEffect(() => {
    let mounted = true;
    Promise.all([
      loadState().catch((e) => {
        if (mounted) setNotice({tone: 'err', text: e instanceof Error ? e.message : 'Failed to load workspace state.'});
      }),
      loadModels().catch(() => {
        /* Model discovery may fail if offline or quota-limited; keep UI usable. */
      }),
    ]).finally(() => {
      if (mounted) setLoading(false);
    });
    return () => {
      mounted = false;
    };
  }, [loadState, loadModels]);

  // Poll while any run is queued or running.
  const hasActiveRun = data.runs.some((r) => r.status === 'queued' || r.status === 'running');
  useEffect(() => {
    if (!hasActiveRun) return;
    const timer = window.setInterval(() => {
      void loadState().catch(() => {});
    }, 1500);
    return () => window.clearInterval(timer);
  }, [hasActiveRun, loadState]);

  const act = useCallback(async (key: string, work: () => Promise<unknown>, success: string) => {
    setBusy(key);
    setNotice(null);
    try {
      await work();
      await loadState();
      setNotice({tone: 'ok', text: success});
    } catch (e) {
      setNotice({tone: 'err', text: e instanceof Error ? e.message : 'Action failed.'});
    } finally {
      setBusy('');
    }
  }, [loadState]);

  const openRun = useCallback((r: Run) => {
    setSelectedRun(r.id);
    setPage('reports');
  }, []);

  const current = PAGES.find((p) => p.id === page) ?? PAGES[0];
  const props = {data, go: setPage, act, busy, models, run: selectedRun, openRun, refreshModels: loadModels};

  return (
    <div className="shell">
      <aside className="sidebar" aria-label="Primary navigation">
        <div className="brand">
          <div className="brand-mark" aria-hidden="true">JS</div>
          <div>
            <strong>JunctionSight AI</strong>
            <small>Neural Nova · Track 2</small>
          </div>
        </div>
        <nav className="nav">
          {PAGES.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                type="button"
                className={'nav-item ' + (page === item.id ? 'active' : '')}
                onClick={() => setPage(item.id)}
              >
                <Icon size={17} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>
        <div className="sidebar-foot">
          <div className="status-pill">
            <Activity size={14} className={hasActiveRun ? 'amber' : 'mint'} />
            <span>{hasActiveRun ? 'Evaluation running…' : loading ? 'Loading…' : 'SQLite ready'}</span>
          </div>
        </div>
      </aside>

      <main className="workspace">
        <header className="topbar">
          <div>
            <h1>{current.label}</h1>
            <p>{current.subtitle}</p>
          </div>
          <div className="topbar-meta">
            <span className="tag">{data.scenes.length} scenes</span>
            <span className="tag">{data.tasks.length} tasks</span>
            <span className="tag">{data.runs.length} runs</span>
          </div>
        </header>

        {notice && (
          <div className={'banner ' + notice.tone} role="status">
            <span>{notice.text}</span>
            <button type="button" className="iconbtn" aria-label="Dismiss message" onClick={() => setNotice(null)}>×</button>
          </div>
        )}

        <div className="content">
          {page === 'overview' && <Overview {...props} />}
          {page === 'datasets' && <Datasets {...props} />}
          {page === 'factory' && <Factory {...props} />}
          {page === 'explorer' && <Explorer {...props} />}
          {page === 'evaluation' && <Evaluation {...props} />}
          {page === 'analytics' && <Analytics {...props} />}
          {page === 'comparison' && <Comparison {...props} />}
          {page === 'reports' && <Reports {...props} />}
          {page === 'settings' && <Settings {...props} />}
        </div>
      </main>
    </div>
  );
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
