// k6 load test: mixed read/write traffic against the Nexus API.
// Usage: k6 run -e BASE_URL=http://localhost:8000 load-test/k6-smoke.js
import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE = __ENV.BASE_URL || 'http://localhost:8000';
const HEADERS = { 'Content-Type': 'application/json', 'X-API-Key': __ENV.API_KEY || '' };

export const options = {
  stages: [
    { duration: '1m', target: 20 },
    { duration: '3m', target: 100 },
    { duration: '1m', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<250'],
  },
};

export default function () {
  const key = `k6-${__VU}`;
  const w = http.post(`${BASE}/api/v1/cache`, JSON.stringify({ key, value: 'x', ttl: 60 }), { headers: HEADERS });
  check(w, { 'write 200': (r) => r.status === 200 });
  const r = http.get(`${BASE}/api/v1/cache/${key}`);
  check(r, { 'read 200': (r) => r.status === 200 });
  check(http.get(`${BASE}/api/v1/info`), { 'info 200': (r) => r.status === 200 });
  sleep(0.2);
}
