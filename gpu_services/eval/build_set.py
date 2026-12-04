"""English STT test set: LibriSpeech test-clean / test-other (real readers) + interview-style lines spoken by Maya2 voices."""
import io
import json
import urllib.request

import soundfile as sf
from datasets import Audio, load_dataset

OUT = "/home/data/hr_interview_services/eval"
items = []
for cfg in ("clean", "other"):
    ds = load_dataset("openslr/librispeech_asr", cfg, split="test", streaming=True).cast_column("audio", Audio(decode=False))
    for k, ex in enumerate(ds):
        if k >= 40:
            break
        audio, rate = sf.read(io.BytesIO(ex["audio"]["bytes"]))
        path = f"{OUT}/wav/ls_{cfg}_{k:02d}.wav"
        sf.write(path, audio, rate)
        items.append({"set": f"librispeech-{cfg}", "wav": path, "ref": ex["text"]})
LINES = [
    "I have used Python for about four years, mostly to build data pipelines and small APIs with FastAPI.",
    "In my last job I wrote SQL queries in PostgreSQL to prepare the monthly sales report for the finance team.",
    "We deployed the services with Docker and Kubernetes, and I set up the CI pipeline in GitHub Actions.",
    "Once a nightly job failed after a deployment, so I checked the logs, rolled back the migration and added a test.",
    "I trained a small machine learning model with scikit-learn to predict which customers might stop paying.",
    "Our team of six people handled about twelve thousand transactions every day.",
    "Could you please repeat the question? I did not hear the last part clearly.",
    "I am not sure about that tool, but I have used something similar called Airflow.",
    "The hardest part was cleaning the data, because many records had missing dates and wrong phone numbers.",
    "I led the migration from MySQL to PostgreSQL and it took us about three months.",
]
VOICES = ["Ahana", "Anirban", "Vaidehi", "Nakul", "Charvi"]
for k, line in enumerate(LINES):
    v = VOICES[k % len(VOICES)]
    req = urllib.request.Request("http://192.168.68.246:8002/v1/audio/speech", headers={"content-type": "application/json"},
                                 data=json.dumps({"model": "maya2", "input": line, "voice": v, "response_format": "wav", "language": "en"}).encode())
    data = urllib.request.urlopen(req, timeout=60).read()
    path = f"{OUT}/wav/iv_{k:02d}_{v}.wav"
    audio, rate = sf.read(io.BytesIO(data))
    sf.write(path, audio, rate)
    items.append({"set": "interview-synthetic", "wav": path, "ref": line})
json.dump(items, open(f"{OUT}/set.json", "w"), indent=1)
print({s: sum(i["set"] == s for i in items) for s in sorted({i["set"] for i in items})})
