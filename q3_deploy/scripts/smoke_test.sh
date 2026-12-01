#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
base=${BASE:-http://127.0.0.1:8080}
api="$base/api"
request() { curl --fail --silent --show-error --max-time 30 "$@"; }
field() { python3 -c 'import json,sys; print(json.load(sys.stdin)[sys.argv[1]])' "$1"; }

upload=$(request -F 'file=@../data/account_applications.csv' "$api/batches")
batch_id=$(field batch_id <<< "$upload")
accepted=$(field accepted <<< "$upload")
batch="$api/batches/$batch_id"
echo "Imported batch $batch_id ($accepted accepted)"

request -X POST "$batch/process" >/dev/null
deadline=$((SECONDS + 480))
while true; do
    state=$(request "$batch")
    pending=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["status_counts"].get("pending", 0))' <<< "$state")
    if (( pending == 0 )); then break; fi
    if (( SECONDS >= deadline )); then echo "OCR deadline exceeded: $state" >&2; exit 1; fi
    sleep 1
done
echo "OCR complete: $state"

listing=$(request "$batch/cases?status=ocr_done&page_size=1")
case_id=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["items"][0]["id"])' <<< "$listing")
for stage in 1 2; do
    review=$(request -H 'Content-Type: application/json' -d "{\"stage\":$stage,\"decision\":\"approve\"}" "$api/cases/$case_id/review")
    echo "Review: $review"
    [[ $(field status <<< "$review") == "stage${stage}_approved" ]]
done

result=$(request -X POST "$batch/export")
echo "Export: $result"
[[ $(field case_count <<< "$result") == 1 ]]
docker compose exec -T mock_onboarding python -c '
import json, sys, urllib.request
result = json.loads(sys.argv[1])
with urllib.request.urlopen("http://127.0.0.1:9200/debug/deliveries", timeout=5) as response:
    records = json.load(response)
matches = [r for r in records if r["idempotency_key"] == result["export_id"]]
if len(matches) != 1 or matches[0]["delivery_id"] != result["receipt"]["delivery_id"]:
    sys.exit("Expected exactly one matching onboarding receipt")
print("Confirmed onboarding receipt", matches[0]["delivery_id"])
' "$result"
state=$(request "$batch")
echo "Final batch: $state"
python3 -c 'import json,sys; sys.exit(json.load(sys.stdin)["status_counts"].get("exported") != 1)' <<< "$state"
