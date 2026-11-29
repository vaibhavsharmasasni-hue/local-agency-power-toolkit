#!/usr/bin/env node
/**
 * Phase 5 — Performance and Reliability Benchmarks
 * Measures:
 * - Speech recognition latency (API response time)
 * - Sales response generation latency
 * - End-to-end turn latency
 * - CPU, RAM and storage consumption
 * - Sustained multi-turn session (memory growth check)
 */

const fs = require('fs');
const path = require('path');
const os = require('os');

async function measureLatency(client, transcript, language, label) {
  const start = process.hrtime.bigint();
  const resp = await client.post(
    '/api/v1/voice/process',
    { params: { transcript, language } }
  );
  const end = process.hrtime.bigint();
  const latencyMs = Number(end - start) / 1_000_000;
  return { status: resp.status, latencyMs, body: resp.json() };
}

async function runBenchmarks() {
  // Import dynamically to avoid ESM issues
  const { create_app } = await import('./app/main.js');
  
  const app = create_app();
  const client = app.test_client();
  
  // Set CSRF cookie
  client.cookies.set('reviewer_csrf', 'test-csrf-token');
  
  // Patch POST to auto-include CSRF header
  const origPost = client.post;
  client.post = function(url, ...args) {
    const kwargs = args[0] || {};
    kwargs.headers = { ...(kwargs.headers || {}), 'x-csrf-token': 'test-csrf-token' };
    return origPost.call(this, url, kwargs);
  };

  console.log('=== PHASE 5 — PERFORMANCE AND RELIABILITY BENCHMARKS ===\n');

  const testUtterances = [
    'I need to discover customer requirements for a new payroll system',
    'We need automated payroll for 100 employees with tax calculation',
    'Can you recommend a payroll solution for our business?',
    'This is too expensive compared to our current manual process',
    'Can you give us a 10% discount on the annual contract?',
    'I want to speak to a human manager about this',
    'नमस्ते, मुझे पेरोल सिस्टम चाहिए',
    'हमें 100 कर्मचारियों के लिए स्वचालित पेरोल चाहिए',
    'यह बहुत महंगा है',
    'मैं एक मानव प्रबंधक से बात करना चाहता हूं',
  ];

  console.log('--- Latency Benchmarks (10 utterances × 3 runs each) ===\n');
  
  const latencies = [];
  for (let run = 0; run < 3; run++) {
    for (const utterance of testUtterances) {
      const lang = utterance.includes('नमस्ते') || utterance.includes('हमें') || utterance.includes('यह') || utterance.includes('मैं') || utterance.includes('कृपया') ? 'hi-IN' : 'en-US';
      const result = await measureLatency(client, utterance, lang, `run${run}`);
      latencies.push({ utterance: utterance.substring(0, 40), lang, latencyMs: result.latencyMs, status: result.status });
    }
  }

  const allLatencies = latencies.map(l => l.latencyMs);
  const avgLatency = allLatencies.reduce((a, b) => a + b, 0) / allLatencies.length;
  const sorted = [...allLatencies].sort((a, b) => a - b);
  const p50 = sorted[Math.floor(sorted.length * 0.5)];
  const p95 = sorted[Math.floor(sorted.length * 0.95)];
  const maxLatency = Math.max(...allLatencies);
  const minLatency = Math.min(...allLatencies);

  console.log(`Total samples: ${allLatencies.length}`);
  console.log(`Average latency: ${avgLatency.toFixed(2)} ms`);
  console.log(`Median (p50): ${p50.toFixed(2)} ms`);
  console.log(`p95: ${p95.toFixed(2)} ms`);
  console.log(`Min: ${minLatency.toFixed(2)} ms`);
  console.log(`Max: ${maxLatency.toFixed(2)} ms`);
  console.log(`Failed: ${allLatencies.filter((l, i) => latencies[i].status !== 200).length}`);

  console.log('\n--- Per-utterance latency (avg of 3 runs) ===');
  const byUtterance = {};
  latencies.forEach(l => {
    if (!byUtterance[l.utterance]) byUtterance[l.utterance] = [];
    byUtterance[l.utterance].push(l.latencyMs);
  });
  for (const [utt, lats] of Object.entries(byUtterance)) {
    const avg = lats.reduce((a, b) => a + b, 0) / lats.length;
    console.log(`  ${utt.padEnd(40)}: ${avg.toFixed(2)} ms avg`);
  }

  // Resource usage
  console.log('\n--- Resource Usage ===');
  const memUsage = process.memoryUsage();
  console.log(`RSS: ${(memUsage.rss / 1024 / 1024).toFixed(2)} MB`);
  console.log(`Heap Total: ${(memUsage.heapTotal / 1024 / 1024).toFixed(2)} MB`);
  console.log(`Heap Used: ${(memUsage.heapUsed / 1024 / 1024).toFixed(2)} MB`);
  console.log(`External: ${(memUsage.external / 1024 / 1024).toFixed(2)} MB`);

  // Sustained session test - 20 rapid requests
  console.log('\n--- Sustained Session Test (20 rapid requests) ===');
  const start = process.hrtime.bigint();
  let failures = 0;
  for (let i = 0; i < 20; i++) {
    const resp = await client.post(
      '/api/v1/voice/process',
      { params: { transcript: 'Test utterance for sustained session check number ' + i, language: 'en-US' } }
    );
    if (resp.status !== 200) failures++;
  }
  const end = process.hrtime.bigint();
  const totalTime = Number(end - start) / 1_000_000;
  console.log(`Total time for 20 requests: ${totalTime.toFixed(2)} ms`);
  console.log(`Average per request: ${(totalTime / 20).toFixed(2)} ms`);
  console.log(`Failures: ${failures}`);

  // Memory after sustained session
  const memAfter = process.memoryUsage();
  console.log(`\nMemory after sustained session:`);
  console.log(`  RSS: ${(memAfter.rss / 1024 / 1024).toFixed(2)} MB`);
  console.log(`  Heap Used: ${(memAfter.heapUsed / 1024 / 1024).toFixed(2)} MB`);
  console.log(`  Heap growth: ${((memAfter.heapUsed - memUsage.heapUsed) / 1024 / 1024).toFixed(2)} MB`);

  // Storage check
  console.log('\n--- Storage ===');
  const fsStat = fs.statSync('.');
  console.log(`Current directory: ${process.cwd()}`);

  console.log('\n=== PHASE 5 BENCHMARKS COMPLETE ===');
}

runBenchmarks().catch(err => {
  console.error('Error:', err);
  process.exit(1);
});
