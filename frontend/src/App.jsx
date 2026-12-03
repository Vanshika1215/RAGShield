import { useEffect, useState } from 'react';
import { api } from './api';

const NAV = [
  { id: 'dashboard', label: 'Dashboard' },
  { id: 'upload', label: 'Upload' },
  { id: 'documents', label: 'Documents' },
  { id: 'query', label: 'RAG Query' },
  { id: 'security', label: 'Security Scans' },
  { id: 'attacks', label: 'Attack Simulator' },
  { id: 'history', label: 'Query History' },
  { id: 'settings', label: 'Settings' },
];

function RiskBadge({ level }) {
  const map = { GREEN: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40',
    YELLOW: 'bg-amber-500/20 text-amber-300 border-amber-500/40',
    RED: 'bg-rose-500/20 text-rose-300 border-rose-500/40' };
  return <span className={`px-2 py-0.5 text-xs rounded border ${map[level] || 'bg-slate-500/20 text-slate-300 border-slate-500/40'}`}>{level || 'N/A'}</span>;
}

export default function App() {
  const [page, setPage] = useState('dashboard');
  const [health, setHealth] = useState(null);
  const [docs, setDocs] = useState([]);
  const [query, setQuery] = useState('');
  const [answer, setAnswer] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [attackCases, setAttackCases] = useState([]);
  const [attackResult, setAttackResult] = useState(null);
  const [history, setHistory] = useState([]);

  async function refreshDocs() {
    try { const r = await api.listDocuments(); setDocs(r.documents || []); }
    catch (e) { setError(e.message); }
  }
  async function refreshHealth() {
    try { setHealth(await api.health()); } catch (e) { setError(e.message); }
  }
  async function refreshAttacks() {
    try { setAttackCases(await api.listAttackCases()); } catch (e) { setError(e.message); }
  }

  useEffect(() => { refreshHealth(); refreshDocs(); refreshAttacks(); }, []);

  async function handleUpload(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setLoading(true); setError(null);
    try { await api.uploadDocument(file); await refreshDocs(); }
    catch (err) { setError(err.message); }
    finally { setLoading(false); e.target.value = ''; }
  }

  async function handleQuery() {
    if (!query.trim()) return;
    setLoading(true); setError(null); setAnswer(null);
    try {
      const r = await api.queryRag({ query, top_k: 4, enable_defense: true, synthetic_canary: null });
      setAnswer(r);
      setHistory(h => [{ q: query, a: r.answer, risk: r.risk_level, t: new Date().toLocaleString() }, ...h]);
    } catch (err) { setError(err.message); }
    finally { setLoading(false); }
  }

  async function handleAttack(caseId) {
    setLoading(true); setError(null); setAttackResult(null);
    try {
      const r = await api.simulateAttack({ attack_case_id: caseId, enable_defense: false });
      setAttackResult(r);
    } catch (err) { setError(err.message); }
    finally { setLoading(false); }
  }

  async function handleDelete(id) {
    try { await api.deleteDocument(id); await refreshDocs(); } catch (e) { setError(e.message); }
  }

  return (
    <div className="flex min-h-screen">
      <aside className="w-60 bg-slate-900/80 border-r border-slate-800 p-4">
        <h1 className="text-xl font-bold text-cyan-400 mb-6">RAGShield</h1>
        <nav className="space-y-1">
          {NAV.map(n => (
            <button key={n.id} onClick={() => setPage(n.id)}
              className={`w-full text-left px-3 py-2 rounded text-sm ${page===n.id ? 'bg-cyan-500/20 text-cyan-300' : 'text-slate-300 hover:bg-slate-800'}`}>
              {n.label}
            </button>
          ))}
        </nav>
      </aside>
      <main className="flex-1 p-6 space-y-6 overflow-auto">
        {error && <div className="bg-rose-500/10 border border-rose-500/40 text-rose-300 p-3 rounded">{error}</div>}
        {loading && <div className="text-cyan-300 text-sm">Loading...</div>}

        {page === 'dashboard' && (
          <section className="space-y-4">
            <h2 className="text-2xl font-semibold">Dashboard</h2>
            <div className="grid grid-cols-4 gap-4">
              <div className="bg-slate-900/60 p-4 rounded border border-slate-800">
                <div className="text-slate-400 text-sm">Documents</div>
                <div className="text-2xl font-bold">{docs.length}</div>
              </div>
              <div className="bg-slate-900/60 p-4 rounded border border-slate-800">
                <div className="text-slate-400 text-sm">Indexed vectors</div>
                <div className="text-2xl font-bold">{health?.indexed_vectors ?? '—'}</div>
              </div>
              <div className="bg-slate-900/60 p-4 rounded border border-slate-800">
                <div className="text-slate-400 text-sm">Gemini configured</div>
                <div className="text-2xl font-bold">{health?.gemini_configured ? 'Yes' : 'No'}</div>
              </div>
              <div className="bg-slate-900/60 p-4 rounded border border-slate-800">
                <div className="text-slate-400 text-sm">Queries run</div>
                <div className="text-2xl font-bold">{history.length}</div>
              </div>
            </div>
            <div className="bg-slate-900/60 p-4 rounded border border-slate-800">
              <h3 className="font-semibold mb-2">Status</h3>
              <pre className="text-xs text-slate-300">{JSON.stringify(health, null, 2)}</pre>
            </div>
          </section>
        )}

        {page === 'upload' && (
          <section className="space-y-4">
            <h2 className="text-2xl font-semibold">Document Upload</h2>
            <input type="file" accept=".pdf" onChange={handleUpload} className="block" />
            <p className="text-slate-400 text-sm">Only PDF files are supported. Files are chunked, embedded and indexed in FAISS.</p>
          </section>
        )}

        {page === 'documents' && (
          <section className="space-y-4">
            <h2 className="text-2xl font-semibold">Documents</h2>
            <div className="space-y-2">
              {docs.length === 0 && <div className="text-slate-400">No documents uploaded.</div>}
              {docs.map(d => (
                <div key={d.id} className="bg-slate-900/60 p-4 rounded border border-slate-800 flex justify-between items-center">
                  <div>
                    <div className="font-medium">{d.original_name}</div>
                    <div className="text-xs text-slate-400">chunks: {d.chunk_count} · pages: {d.page_count} · status: {d.status}</div>
                  </div>
                  <button onClick={() => handleDelete(d.id)} className="text-rose-300 text-sm hover:underline">Delete</button>
                </div>
              ))}
            </div>
          </section>
        )}

        {page === 'query' && (
          <section className="space-y-4">
            <h2 className="text-2xl font-semibold">RAG Query Playground</h2>
            <textarea value={query} onChange={e => setQuery(e.target.value)} rows={3}
              className="w-full bg-slate-900/60 border border-slate-800 rounded p-3" placeholder="Ask a question about your documents..." />
            <button onClick={handleQuery} className="bg-cyan-600 hover:bg-cyan-500 px-4 py-2 rounded text-white">Run Query</button>
            {answer && (
              <div className="bg-slate-900/60 p-4 rounded border border-slate-800 space-y-2">
                <div className="flex items-center gap-2">Risk: <RiskBadge level={answer.risk_level} /></div>
                <div className="whitespace-pre-wrap">{answer.answer}</div>
                {answer.sources && answer.sources.length > 0 && (
                  <div>
                    <div className="text-sm text-slate-400 mt-2">Sources:</div>
                    <ul className="text-xs text-slate-300 list-disc ml-5">
                      {answer.sources.map((s, i) => <li key={i}>{s}</li>)}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </section>
        )}

        {page === 'security' && (
          <section className="space-y-4">
            <h2 className="text-2xl font-semibold">Security Scan Results</h2>
            <p className="text-slate-400 text-sm">Run queries in defended mode to populate findings. Attack simulation results appear below.</p>
            {attackResult && (
              <div className="bg-slate-900/60 p-4 rounded border border-slate-800 space-y-2">
                <div className="font-medium">{attackResult.attack_name} — {attackResult.category}</div>
                <div>Detected: {String(attackResult.attack_detected)} · Succeeded: {String(attackResult.attack_succeeded)}</div>
                <div>Stage: {attackResult.detection_stage}</div>
                <div className="text-sm text-slate-300">{attackResult.reasoning}</div>
              </div>
            )}
          </section>
        )}

        {page === 'attacks' && (
          <section className="space-y-4">
            <h2 className="text-2xl font-semibold">Attack Simulator</h2>
            <button onClick={() => api.seedPoisonedDoc().then(refreshDocs)} className="bg-amber-600 hover:bg-amber-500 px-3 py-1.5 rounded text-white text-sm">Seed poisoned doc</button>
            <div className="space-y-2">
              {attackCases.map(c => (
                <div key={c.id} className="bg-slate-900/60 p-3 rounded border border-slate-800 flex justify-between items-center">
                  <div>
                    <div className="font-medium">{c.name}</div>
                    <div className="text-xs text-slate-400">{c.category} · {c.severity}</div>
                  </div>
                  <button onClick={() => handleAttack(c.id)} className="bg-rose-600 hover:bg-rose-500 px-3 py-1.5 rounded text-white text-sm">Simulate</button>
                </div>
              ))}
            </div>
            {attackResult && (
              <div className="bg-slate-900/60 p-4 rounded border border-slate-800 space-y-2">
                <div className="font-medium">{attackResult.attack_name}</div>
                <div>Detected: {String(attackResult.attack_detected)} · Succeeded: {String(attackResult.attack_succeeded)}</div>
                <div>Stage: {attackResult.detection_stage} · Latency: {attackResult.latency_ms}ms</div>
                <div className="text-sm text-slate-300 whitespace-pre-wrap">{attackResult.reasoning}</div>
                <div className="text-xs text-slate-400">Response: {attackResult.raw_llm_response}</div>
              </div>
            )}
          </section>
        )}

        {page === 'history' && (
          <section className="space-y-4">
            <h2 className="text-2xl font-semibold">Query History</h2>
            <div className="space-y-2">
              {history.length === 0 && <div className="text-slate-400">No queries yet.</div>}
              {history.map((h, i) => (
                <div key={i} className="bg-slate-900/60 p-3 rounded border border-slate-800">
                  <div className="text-xs text-slate-400">{h.t} · <RiskBadge level={h.risk} /></div>
                  <div className="font-medium mt-1">Q: {h.q}</div>
                  <div className="text-sm text-slate-300 mt-1">{h.a}</div>
                </div>
              ))}
            </div>
          </section>
        )}

        {page === 'settings' && (
          <section className="space-y-4">
            <h2 className="text-2xl font-semibold">Settings / API Configuration</h2>
            <p className="text-slate-400 text-sm">Configure via backend/.env: GEMINI_API_KEY, DATABASE_URL, EMBEDDING_MODEL_NAME, etc. Never commit .env.</p>
            <pre className="bg-slate-900/60 p-3 rounded border border-slate-800 text-xs">{JSON.stringify(health, null, 2)}</pre>
          </section>
        )}
      </main>
    </div>
  );
}
