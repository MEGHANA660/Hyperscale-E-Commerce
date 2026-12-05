import { useState, useEffect } from 'react'
import { BarChart3, Zap, Shield, GitBranch, Package, TrendingUp, Cpu, RefreshCw, BarChart } from 'lucide-react'
import DsaBadge from '../components/DsaBadge'

// Preserved Segment Tree range query logic for live interactive analytics demo
class SegmentTree {
  constructor(data) {
    this.n = data.length
    this.tree = new Array(4 * this.n).fill(0)
    if (this.n > 0) this._build(data, 1, 0, this.n - 1)
  }
  _build(data, node, start, end) {
    if (start === end) { this.tree[node] = data[start]; return }
    const mid = Math.floor((start + end) / 2)
    this._build(data, 2 * node, start, mid)
    this._build(data, 2 * node + 1, mid + 1, end)
    this.tree[node] = this.tree[2 * node] + this.tree[2 * node + 1]
  }
  query(L, R) { return this._query(1, 0, this.n - 1, L, R) }
  _query(node, start, end, L, R) {
    if (R < start || end < L) return 0
    if (L <= start && end <= R) return this.tree[node]
    const mid = Math.floor((start + end) / 2)
    return this._query(2 * node, start, mid, L, R) + this._query(2 * node + 1, mid + 1, end, L, R)
  }
}

const salesData = [120, 85, 200, 150, 300, 250, 180, 95, 320, 410, 290, 175]
const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
const segTree = new SegmentTree(salesData)

export default function PerformanceDashboard() {
  const [activeTab, setActiveTab] = useState('lru')
  const [rangeL, setRangeL] = useState(2)
  const [rangeR, setRangeR] = useState(7)
  const [animated, setAnimated] = useState(false)
  
  // Real session metrics pulled from window
  const [sessionMetrics, setSessionMetrics] = useState({
    lruHits: 0,
    lruMisses: 0,
    trieMs: null,
    bloomBlocked: 0,
    bloomTotal: 0,
    heapSize: 0,
  })

  useEffect(() => {
    setTimeout(() => setAnimated(true), 100)
    
    // Pull session stats recorded by the algorithms running in the background
    const hits = window.__lruHits || 0
    const misses = window.__lruMisses || 0
    const totalBloom = window.__bloomChecked || 0
    const blockedBloom = window.__bloomBlocked || 0
    const trieTimeVal = window.__lastTrieTime ? parseFloat(window.__lastTrieTime) : null
    const queueSizeVal = window.__lastHeapQueue ? window.__lastHeapQueue.length : 0

    setSessionMetrics({
      lruHits: hits,
      lruMisses: misses,
      trieMs: trieTimeVal,
      bloomBlocked: blockedBloom,
      bloomTotal: totalBloom,
      heapSize: queueSizeVal,
    })
  }, [])

  const handleRefresh = () => {
    setSessionMetrics({
      lruHits: window.__lruHits || 0,
      lruMisses: window.__lruMisses || 0,
      trieMs: window.__lastTrieTime ? parseFloat(window.__lastTrieTime) : null,
      bloomBlocked: window.__bloomBlocked || 0,
      bloomTotal: window.__bloomChecked || 0,
      heapSize: window.__lastHeapQueue ? window.__lastHeapQueue.length : 0,
    })
  }

  const lruTotal = sessionMetrics.lruHits + sessionMetrics.lruMisses
  const hitRatio = lruTotal ? `${(sessionMetrics.lruHits / lruTotal * 100).toFixed(1)}%` : '-'

  // Numbers marked "measured" come from benchmarks/results.csv (in-memory micro-benchmarks).
  // Counters marked "this session" are live and start at zero.
  const DSA_METRICS = [
    {
      id: 'lru', name: 'LRU Cache', color: 'blue', icon: Zap,
      iconColor: 'text-blue-600', bgColor: 'bg-blue-50 border-blue-100', borderColor: 'border-blue-200',
      stats: [
        { label: 'Cache hits (this session)', value: sessionMetrics.lruHits, unit: '' },
        { label: 'Cache misses (this session)', value: sessionMetrics.lruMisses, unit: '' },
        { label: 'Hit ratio (this session)', value: hitRatio, unit: '' },
        { label: 'Benchmark', value: 'Estimate', unit: '' },
      ],
      comparison: { baseline: 'Database read: about 45 ms (assumed)', optimized: 'In-memory lookup: about 0.4 ms (assumed)', gain: 'Estimate, not measured' },
      complexity: { time: 'O(1)', space: 'O(n)' },
      description: 'Keeps recently used items in a map ordered by use, so a lookup is O(1) and the least recently used item is dropped when the cache is full. The timings above are assumptions, not measurements.',
      bar: null,
    },
    {
      id: 'trie', name: 'Trie Search', color: 'purple', icon: TrendingUp,
      iconColor: 'text-purple-600', bgColor: 'bg-purple-50 border-purple-100', borderColor: 'border-purple-200',
      stats: [
        { label: 'Linear scan (measured)', value: '64.13', unit: 'us' },
        { label: 'Trie lookup (measured)', value: '0.56', unit: 'us' },
        { label: 'Speed-up (measured)', value: '115x', unit: '' },
        { label: 'Last search incl. network', value: sessionMetrics.trieMs === null ? '-' : sessionMetrics.trieMs.toFixed(1), unit: sessionMetrics.trieMs === null ? '' : 'ms' },
      ],
      comparison: { baseline: 'Linear scan: 64.13 us', optimized: 'Trie prefix lookup: 0.56 us', gain: '115x faster' },
      complexity: { time: 'O(m)', space: 'O(ALPHABET * N)' },
      description: 'A prefix tree: each node is one letter, so finding every word that starts with a prefix takes time proportional to the prefix length, not the number of products.',
      bar: 99.1,
    },
    {
      id: 'bloom', name: 'Bloom Filter', color: 'green', icon: Shield,
      iconColor: 'text-emerald-600', bgColor: 'bg-emerald-50 border-emerald-100', borderColor: 'border-emerald-200',
      stats: [
        { label: 'Searches with no match (this session)', value: sessionMetrics.bloomBlocked, unit: '' },
        { label: 'Searches (this session)', value: sessionMetrics.bloomTotal, unit: '' },
        { label: 'DB lookups skipped (measured)', value: '54.5%', unit: '' },
        { label: 'False negatives', value: '0', unit: '' },
      ],
      comparison: { baseline: 'Without the filter: every invalid ID reaches the database', optimized: 'With the filter: 54.5% of those lookups are skipped', gain: '54.5% fewer DB queries' },
      complexity: { time: 'O(k)', space: 'O(m)' },
      description: 'A compact set that can say "definitely not here" for a product ID, so the database is only asked about IDs that might exist. It never misses an ID that exists.',
      bar: 54.5,
    },
    {
      id: 'bfs', name: 'Graph BFS', color: 'yellow', icon: GitBranch,
      iconColor: 'text-amber-600', bgColor: 'bg-amber-50 border-amber-100', borderColor: 'border-amber-200',
      stats: [
        { label: 'Naive search (measured)', value: '36.12', unit: 'us' },
        { label: 'BFS (measured)', value: '6.00', unit: 'us' },
        { label: 'Speed-up (measured)', value: '6x', unit: '' },
        { label: 'Used for', value: 'Also bought', unit: '' },
      ],
      comparison: { baseline: 'Naive O(V*E) search: 36.12 us', optimized: 'BFS O(V+E): 6.00 us', gain: '6x faster' },
      complexity: { time: 'O(V+E)', space: 'O(V)' },
      description: 'Products are nodes and "bought together" links are edges. A breadth-first search from one product finds the nearest related products first.',
      bar: 83.4,
    },
    {
      id: 'heap', name: 'Min Heap', color: 'red', icon: Package,
      iconColor: 'text-red-600', bgColor: 'bg-red-50 border-red-100', borderColor: 'border-red-200',
      stats: [
        { label: 'Orders in queue (this session)', value: sessionMetrics.heapSize, unit: '' },
        { label: 'Sort each time (measured)', value: '116.62', unit: 'us' },
        { label: 'Heap pop (measured)', value: '6.69', unit: 'us' },
        { label: 'Speed-up (measured)', value: '17x', unit: '' },
      ],
      comparison: { baseline: 'Sort the list every time: 116.62 us', optimized: 'Min-Heap pop: 6.69 us', gain: '17x faster' },
      complexity: { time: 'O(log n)', space: 'O(n)' },
      description: 'Keeps orders in a binary heap so the most urgent one (1 Express, 2 Priority, 3 Standard) is always at the top and comes out in O(log n).',
      bar: 94.3,
    },
    {
      id: 'segment', name: 'Segment Tree', color: 'cyan', icon: BarChart3,
      iconColor: 'text-cyan-600', bgColor: 'bg-cyan-50 border-cyan-100', borderColor: 'border-cyan-200',
      stats: [
        { label: 'Linear sum (measured)', value: '80.15', unit: 'us' },
        { label: 'Segment tree (measured)', value: '9.28', unit: 'us' },
        { label: 'Speed-up (measured)', value: '9x', unit: '' },
        { label: 'Demo below', value: 'Sample data', unit: '' },
      ],
      comparison: { baseline: 'Linear sum over the range: 80.15 us', optimized: 'Segment tree query: 9.28 us', gain: '9x faster' },
      complexity: { time: 'O(log n)', space: 'O(n)' },
      description: 'Stores sums of intervals in a tree, so the total over any date range is found in O(log n) instead of adding every day up.',
      bar: 88.4,
    },
    {
      id: 'dp', name: 'Dynamic Programming', color: 'pink', icon: Cpu,
      iconColor: 'text-pink-600', bgColor: 'bg-pink-50 border-pink-100', borderColor: 'border-pink-200',
      stats: [
        { label: 'Algorithm', value: '0/1 Knapsack', unit: '' },
        { label: 'Goal', value: 'Best savings', unit: '' },
        { label: 'Table', value: 'Bottom-up', unit: '' },
        { label: 'Compared with', value: 'Greedy', unit: '' },
      ],
      comparison: { baseline: 'Greedy: takes the best-looking voucher first, can miss the best set', optimized: 'DP: finds the best set of vouchers within the budget', gain: 'Best result, not a speed-up' },
      complexity: { time: 'O(n*W)', space: 'O(n*W)' },
      description: 'Chooses which discounts to apply so the total saving is as large as possible within the allowed budget. It is about getting the best answer, so there is no speed-up figure.',
      bar: null,
    },
  ]

  const active = DSA_METRICS.find(d => d.id === activeTab)
  const rangeSum = segTree.query(rangeL, rangeR)

  return (
    <div className="space-y-8 animate-in text-slate-800">

      {/* Developer Context Banner */}
      <div className="bg-amber-50 border border-amber-200 rounded-2xl px-5 py-3.5 flex items-center gap-3">
        <div className="w-8 h-8 rounded-xl bg-amber-100 flex items-center justify-center shrink-0">
          <Cpu size={16} className="text-amber-700" />
        </div>
        <div>
          <p className="text-xs font-extrabold text-amber-900 uppercase tracking-wider">🔧 Developer & Faculty View</p>
          <p className="text-xs text-amber-700 font-medium mt-0.5">Benchmarks for the 7 algorithms, measured in memory (benchmarks/results.csv), plus live counters from this browser session. Not meant for shoppers.</p>
        </div>
      </div>

      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-200 pb-4">
        <div>
          <h1 className="text-3xl font-black text-slate-900 tracking-tight">System Performance Metrics</h1>
          <p className="text-slate-500 text-xs mt-0.5">Measured benchmark results and live counters for the 7 algorithms</p>
        </div>
        <button 
          onClick={handleRefresh}
          className="p-2 border border-slate-200 hover:bg-slate-100 rounded-xl transition-colors text-slate-600 hover:text-slate-900 flex items-center gap-1.5 text-xs font-semibold"
        >
          <RefreshCw size={14} className="animate-spin-slow" />
          Refresh Stats
        </button>
      </div>

      {/* Summary Scorecard Row (measured, benchmarks/results.csv) */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div className="stat-card">
          <div className="text-2xl font-black text-purple-600">115x</div>
          <div className="text-xs text-slate-500 font-semibold uppercase tracking-wider">Trie vs linear scan</div>
        </div>
        <div className="stat-card">
          <div className="text-2xl font-black text-red-600">17x</div>
          <div className="text-xs text-slate-500 font-semibold uppercase tracking-wider">Min-Heap vs sorting</div>
        </div>
        <div className="stat-card">
          <div className="text-2xl font-black text-cyan-600">9x</div>
          <div className="text-xs text-slate-500 font-semibold uppercase tracking-wider">Segment tree vs linear sum</div>
        </div>
        <div className="stat-card">
          <div className="text-2xl font-black text-amber-600">6x</div>
          <div className="text-xs text-slate-500 font-semibold uppercase tracking-wider">Graph BFS vs naive</div>
        </div>
      </div>
      <p className="text-xs text-slate-400 -mt-4">Measured in memory on synthetic data (benchmarks/results.csv). These are micro-benchmarks, not load tests.</p>

      {/* Bar Chart — Visualizing Performance Gains */}
      <div className="bg-white p-6 rounded-3xl border border-slate-200 shadow-sm space-y-4">
        <h2 className="text-sm font-bold text-slate-800 flex items-center gap-2">
          <BarChart3 size={16} className="text-blue-600" />
          Measured improvement by DSA (bars show % saved; blank = not a speed-up or not measured)
        </h2>
        <div className="space-y-3.5">
          {DSA_METRICS.map(dsa => (
            <div key={dsa.id} className="flex items-center gap-4">
              <div className="w-32 shrink-0">
                <DsaBadge name={dsa.name} color={dsa.color} />
              </div>
              <div className="flex-1 h-6 bg-slate-100 rounded-lg overflow-hidden border border-slate-200">
                {dsa.bar != null && (
                  <div
                    className="h-full rounded-lg perf-bar flex items-center justify-end pr-2.5 text-xs font-black text-white"
                    style={{ width: animated ? `${dsa.bar}%` : '0%' }}
                  >
                    {dsa.bar}%
                  </div>
                )}
              </div>
              <div className="w-28 text-right text-xs font-bold text-slate-800 shrink-0">
                {dsa.comparison.gain}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Interactive Tabs for each of the 7 algorithms */}
      <div className="space-y-4">
        <div className="flex flex-wrap gap-2" role="tablist">
          {DSA_METRICS.map(dsa => (
            <button
              key={dsa.id}
              role="tab"
              aria-selected={activeTab === dsa.id}
              onClick={() => setActiveTab(dsa.id)}
              className={`flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold transition-all border
                ${activeTab === dsa.id
                  ? 'bg-blue-50 text-blue-700 border-blue-200 shadow-sm'
                  : 'bg-white text-slate-500 hover:text-slate-800 hover:bg-slate-50 border-slate-200'}`}
            >
              <dsa.icon size={13} />
              {dsa.name}
            </button>
          ))}
        </div>

        {/* Algorithm Detail View Card */}
        {active && (
          <div className={`bg-white p-6 rounded-3xl border border-slate-200 shadow-sm animate-in space-y-6`}>
            
            {/* Header info */}
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <div className={`w-12 h-12 rounded-xl ${active.bgColor} flex items-center justify-center mb-3 border`}>
                  <active.icon size={22} className={active.iconColor} />
                </div>
                <h3 className="text-lg font-bold text-slate-900">{active.name} Optimization</h3>
                <p className="text-slate-500 text-xs mt-1 max-w-xl leading-relaxed">{active.description}</p>
              </div>
              <div className="flex gap-4">
                <div className="text-center bg-slate-50 border border-slate-200 py-1.5 px-3 rounded-lg">
                  <div className="font-mono text-emerald-600 font-bold text-sm">{active.complexity.time}</div>
                  <div className="text-xs text-slate-400 font-medium">Time Complexity</div>
                </div>
                <div className="text-center bg-slate-50 border border-slate-200 py-1.5 px-3 rounded-lg">
                  <div className="font-mono text-blue-600 font-bold text-sm">{active.complexity.space}</div>
                  <div className="text-xs text-slate-400 font-medium">Space Complexity</div>
                </div>
              </div>
            </div>

            {/* Stats Dashboard Grid */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
              {active.stats.map(s => (
                <div key={s.label} className="bg-slate-50 border border-slate-200 rounded-2xl p-4">
                  <div className="text-lg font-black text-slate-800 font-mono">
                    {s.value}<span className="text-xs text-slate-400 ml-1 font-semibold">{s.unit}</span>
                  </div>
                  <div className="text-xs text-slate-500 font-medium mt-0.5">{s.label}</div>
                </div>
              ))}
            </div>

            {/* Timings comparison */}
            <div className="flex flex-col sm:flex-row gap-3 pt-2">
              <div className="flex-1 bg-red-50 border border-red-200 rounded-2xl p-4 text-xs">
                <div className="text-red-600 font-bold mb-1 uppercase tracking-wider text-xs">Standard System</div>
                <div className="text-slate-700 font-mono font-medium">{active.comparison.baseline}</div>
              </div>
              <div className="flex items-center justify-center text-xl font-black text-emerald-600 px-2 shrink-0">→</div>
              <div className="flex-1 bg-emerald-50 border border-emerald-200 rounded-2xl p-4 text-xs">
                <div className="text-emerald-600 font-bold mb-1 uppercase tracking-wider text-xs">Optimized System ({active.name})</div>
                <div className="text-slate-700 font-mono font-bold">{active.comparison.optimized}</div>
              </div>
            </div>

          </div>
        )}
      </div>

      {/* Segment Tree Live Interactive Calculator Demo */}
      <div className="bg-white p-6 rounded-3xl border border-slate-200 shadow-sm space-y-6">
        
        {/* Title */}
        <div className="flex items-center justify-between border-b border-slate-100 pb-3">
          <div className="flex items-center gap-3">
            <div className="p-2.5 bg-cyan-50 border border-cyan-100 text-cyan-600 rounded-xl">
              <BarChart3 size={20} />
            </div>
            <div>
              <h3 className="font-bold text-slate-800">Segment Tree — Range Sum Query</h3>
              <p className="text-xs text-slate-500">Query monthly units sold metrics in O(log n) time</p>
            </div>
          </div>
          <DsaBadge name="Segment Tree" color="cyan" />
        </div>

        {/* Live Monthly Sales Bars Chart */}
        <div className="flex items-end gap-1 h-32 pt-4 bg-slate-50 border border-slate-200 rounded-2xl px-4">
          {salesData.map((v, i) => {
            const inRange = i >= rangeL && i <= rangeR
            const height = (v / Math.max(...salesData)) * 80
            return (
              <div key={i} className="flex-1 flex flex-col items-center gap-1.5 h-full justify-end">
                <div
                  className={`w-full rounded-t-md transition-all duration-300 ${
                    inRange 
                      ? 'bg-cyan-500 border-x border-cyan-600 shadow-sm' 
                      : 'bg-slate-300'
                  }`}
                  style={{ height: `${height}%` }}
                />
                <span className="text-xs text-slate-500 font-semibold mb-1 select-none">{months[i]}</span>
              </div>
            )
          })}
        </div>

        {/* Range Selector Controls */}
        <div className="flex flex-col sm:flex-row items-center gap-4">
          <div className="flex items-center gap-3 w-full sm:w-auto">
            <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">From:</span>
            <select 
              id="range-start" 
              value={rangeL} 
              onChange={e => setRangeL(parseInt(e.target.value))}
              className="flex-1 sm:w-28 bg-slate-50 border border-slate-300 rounded-xl px-3 py-1.5 text-xs text-slate-700 outline-none focus:border-cyan-500"
            >
              {months.map((m, i) => <option key={i} value={i} disabled={i > rangeR}>{m}</option>)}
            </select>
          </div>
          
          <div className="flex items-center gap-3 w-full sm:w-auto">
            <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">To:</span>
            <select 
              id="range-end" 
              value={rangeR} 
              onChange={e => setRangeR(parseInt(e.target.value))}
              className="flex-1 sm:w-28 bg-slate-50 border border-slate-300 rounded-xl px-3 py-1.5 text-xs text-slate-700 outline-none focus:border-cyan-500"
            >
              {months.map((m, i) => <option key={i} value={i} disabled={i < rangeL}>{m}</option>)}
            </select>
          </div>
          
          <div className="bg-cyan-50 border border-cyan-100 px-5 py-2.5 rounded-2xl flex items-center gap-2 ml-auto w-full sm:w-auto justify-center sm:justify-start">
            <span className="text-slate-600 text-xs font-semibold">Segment Tree Range Sum:</span>
            <span className="text-xl font-mono font-black text-cyan-600">{rangeSum.toLocaleString()}</span>
            <span className="text-slate-500 text-xs font-semibold">units</span>
          </div>
        </div>
        
      </div>
    </div>
  )
}
