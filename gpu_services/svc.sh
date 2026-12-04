#!/usr/bin/env bash
# Interview model services on the GPU server: ./svc.sh start|stop|status|log <asr|llm|maya2|bn_stt>
# Settings: config.env (addresses, paths; no secrets). Keys: secrets.env (chmod 600, never committed, never on a command line).
set -euo pipefail
D=$(cd "$(dirname "$0")" && pwd)
cmd=${1:?usage: svc.sh start|stop|status|log NAME}; name=${2:?service name}
mkdir -p "$D/logs" "$D/run"
pid="$D/run/$name.pid"

serve() {
  set -a; . "$D/config.env"; . "$D/secrets.env"; set +a
  case $name in
    asr)  # English STT: Qwen3-ASR on vLLM, OpenAI /v1/audio/transcriptions
      export VLLM_API_KEY=$ASR_API_KEY
      exec "$VLLM_BIN" serve "${ASR_MODEL:-Qwen/Qwen3-ASR-1.7B}" --host "$BIND_HOST" --port "$ASR_PORT" \
        --gpu-memory-utilization "$ASR_GPU_UTIL" --max-model-len 4096 --max-num-seqs 2 --max-num-batched-tokens 1024 ;;
    llm)  # Gemma 4 E2B (QAT w4a16) on vLLM, OpenAI /v1/chat/completions; text only (as a transcriber it obeyed spoken instructions)
      export VLLM_API_KEY=$LLM_API_KEY
      exec "$VLLM_BIN" serve google/gemma-4-E2B-it-qat-w4a16-ct --served-model-name gemma4-e2b --host "$BIND_HOST" --port "$LLM_PORT" \
        --gpu-memory-utilization "$LLM_GPU_UTIL" --max-model-len 4096 --max-num-seqs 2 --max-num-batched-tokens 512 --limit-mm-per-prompt '{"image":0,"video":0,"audio":0}' --enforce-eager ;;
    maya2)  # Maya2 TTS (bn + en), its own OpenAI-compatible server /v1/audio/speech; no key: bind to the LAN IP and firewall it
      cd "$MAYA_DIR"
      exec "$MAYA_PY" -m maya3.server --ckpt maya-research/maya2-native --host "$BIND_HOST" --port "$MAYA_PORT" \
        --max-seats "$MAYA_SEATS" --capacity "$MAYA_CAPACITY" --max-pending 8 ;;
    bn_stt)  # Bangla STT: NeMo FastConformer behind bn_stt/server.py, OpenAI /v1/audio/transcriptions
      export BN_STT_API_KEY
      exec "$BN_STT_VENV/bin/uvicorn" server:app --app-dir "$D/bn_stt" --host "$BIND_HOST" --port "$BN_STT_PORT" ;;
    en_stt)  # English STT candidate: Parakeet TDT 0.6B v2 on the same NeMo server (bn_stt/server.py), same key
      export BN_STT_API_KEY BN_STT_MODEL_ID=nvidia/parakeet-tdt-0.6b-v2 BN_STT_MODEL_FILE=parakeet-tdt-0.6b-v2.nemo BN_STT_LANGUAGE=en BN_STT_DECODER=tdt
      exec "$BN_STT_VENV/bin/uvicorn" server:app --app-dir "$D/bn_stt" --host "$BIND_HOST" --port "$EN_STT_PORT" ;;
    *) echo "unknown service $name" >&2; exit 2 ;;
  esac
}

case $cmd in
  start)
    if [ -f "$pid" ] && kill -0 "$(cat "$pid")" 2>/dev/null; then echo "$name already running (pid $(cat "$pid"))"; exit 0; fi
    setsid nohup "$0" serve "$name" > "$D/logs/$name.log" 2>&1 < /dev/null &
    echo $! > "$pid"; echo "$name started (pid $!), log: $D/logs/$name.log" ;;
  serve) serve ;;
  stop)
    [ -f "$pid" ] && kill -INT "$(cat "$pid")" 2>/dev/null && echo "$name stopping" || echo "$name not running"; rm -f "$pid" ;;
  status) [ -f "$pid" ] && kill -0 "$(cat "$pid")" 2>/dev/null && echo "$name running (pid $(cat "$pid"))" || echo "$name stopped" ;;
  log) tail -n 40 "$D/logs/$name.log" ;;
  *) echo "usage: svc.sh start|stop|status|log NAME" >&2; exit 2 ;;
esac
