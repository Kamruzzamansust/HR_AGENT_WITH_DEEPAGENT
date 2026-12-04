"""Score one STT endpoint on set.json. Usage: score.py NAME URL MODEL KEY_ENV"""
import json
import os
import statistics
import sys
import time

import jiwer
import requests
from whisper_normalizer.english import EnglishTextNormalizer

name, url, model, key_env = sys.argv[1:5]
norm = EnglishTextNormalizer()
items = json.load(open("/home/data/hr_interview_services/eval/set.json"))
out, by = [], {}
for it in items:
    with open(it["wav"], "rb") as f:
        t = time.monotonic()
        r = requests.post(url, headers={"Authorization": f"Bearer {os.environ[key_env]}"}, files={"file": ("a.wav", f, "audio/wav")},
                          data={"model": model, "language": "en"}, timeout=120)
        dt = time.monotonic() - t
    r.raise_for_status()
    hyp = r.json()["text"]
    out.append({**it, "hyp": hyp, "sec": dt})
    by.setdefault(it["set"], []).append((norm(it["ref"]), norm(hyp), dt))
json.dump(out, open(f"/home/data/hr_interview_services/eval/hyp_{name}.json", "w"), indent=1, ensure_ascii=False)
allr, allh = [], []
for s, rows in sorted(by.items()):
    refs, hyps, dts = zip(*rows)
    allr += refs; allh += hyps
    print(f"{name:9} {s:20} WER {100 * jiwer.wer(list(refs), list(hyps)):5.2f}%  latency avg {statistics.mean(dts):.2f}s p90 {sorted(dts)[int(.9 * len(dts))]:.2f}s  n={len(rows)}")
print(f"{name:9} {'ALL':20} WER {100 * jiwer.wer(allr, allh):5.2f}%")
