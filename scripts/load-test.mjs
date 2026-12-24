// Measures real response times against a running API and writes the numbers as JSON.
// LOAD_URL, LOAD_REQUESTS, LOAD_CONCURRENCY, LOAD_TOKEN, LOAD_OUT
const url = process.env.LOAD_URL || 'http://127.0.0.1:3000/api/health';
const total = Number(process.env.LOAD_REQUESTS || 200);
const concurrency = Number(process.env.LOAD_CONCURRENCY || 10);
const token = process.env.LOAD_TOKEN || '';
const out = process.env.LOAD_OUT || 'load-results.json';

// A percentile needs a sample to be a percentile of. A fresh instance answers its first request
// by opening the database connection, and that one number is not what a visitor experiences, so it
// is a warm-up request outside the sample. Below MIN_SAMPLES the honest answer is no number.
const MIN_SAMPLES = Number(process.env.LOAD_MIN_SAMPLES || 30);
const samples = [];
let errors = 0;
let next = 0;
let warmupMs = null;

{
    const t = process.hrtime.bigint();
    try {
        const res = await fetch(url, { headers: token ? { authorization: `Bearer ${token}` } : {} });
        await res.text();
    } catch {
        // a failed warm-up is reported by the sample that follows it, not swallowed
    }
    warmupMs = Math.round(Number(process.hrtime.bigint() - t) / 1e6 * 10) / 10;
}

async function worker() {
    while (next < total) {
        next++;
        const t = process.hrtime.bigint();
        try {
            const res = await fetch(url, { headers: token ? { authorization: `Bearer ${token}` } : {} });
            if (!res.ok) errors++;
            await res.text();
        } catch {
            errors++;
        }
        samples.push(Number(process.hrtime.bigint() - t) / 1e6);
    }
}

const started = Date.now();
await Promise.all(Array.from({ length: concurrency }, worker));
const sorted = samples.slice().sort((a, b) => a - b);
const at = (q) => Math.round((sorted[Math.min(sorted.length - 1, Math.floor(q * sorted.length))] || 0) * 10) / 10;
const enough = sorted.length >= MIN_SAMPLES;
const result = {
    url,
    requests: total,
    concurrency,
    errors,
    errorRate: Math.round((errors / Math.max(1, total)) * 10000) / 100,
    warmupMs,
    samples: sorted.length,
    minSamples: MIN_SAMPLES,
    p50Ms: enough ? at(0.5) : null,
    p95Ms: enough ? at(0.95) : null,
    p99Ms: enough ? at(0.99) : null,
    maxMs: enough ? Math.round((sorted[sorted.length - 1] || 0) * 10) / 10 : null,
    note: enough ? null : `sample too small: ${sorted.length} of ${MIN_SAMPLES} requests after the warm-up, so there is no percentile to publish`,
    throughputRps: Math.round((total / Math.max(1, Date.now() - started)) * 1000 * 10) / 10,
    measuredAt: new Date().toISOString(),
};
const fs = await import('node:fs');
fs.writeFileSync(out, JSON.stringify(result, null, 2));
console.log(JSON.stringify(result));
if (result.p95Ms !== null && result.p95Ms > Number(process.env.LOAD_P95_BUDGET_MS || 2000)) {
    console.error(`p95 ${result.p95Ms}ms is over the ${process.env.LOAD_P95_BUDGET_MS || 2000}ms budget`);
    process.exit(1);
}
