"""Ask Prometheus how the canary (api-green) behaved. Exit 1 = roll back."""
import json
import sys
import urllib.parse
import urllib.request

PROM = "http://localhost:9090/api/v1/query"
MAX_ERROR_RATE = 0.02     # 2% of requests may fail
MAX_P95_SECONDS = 0.5


def query(promql: str) -> float:
    url = f"{PROM}?{urllib.parse.urlencode({'query': promql})}"
    result = json.load(urllib.request.urlopen(url, timeout=10))["data"]["result"]
    return float(result[0]["value"][1]) if result else 0.0


green = 'job="fairquote", instance="api-green:8000"'
requests = query(f"sum(increase(http_requests_total{{{green}}}[5m]))")
errors = query(f'sum(increase(http_requests_total{{{green}, status="5xx"}}[5m]))')
p95 = query(f"histogram_quantile(0.95, sum by (le) (rate(http_request_duration_highr_seconds_bucket{{{green}}}[5m])))")

error_rate = errors / requests if requests else 1.0
print(f"canary: {requests:.0f} requests, error rate {error_rate:.2%}, p95 {p95 * 1000:.0f} ms")
if requests < 20:
    sys.exit("CANARY FAILED: not enough traffic to judge")
if error_rate > MAX_ERROR_RATE or p95 > MAX_P95_SECONDS:
    sys.exit("CANARY FAILED: rolling back")
print("CANARY PASSED")
