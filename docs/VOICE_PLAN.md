# Making the HR assistant voice-capable: full plan

Status: phase 1 (spike) done and phase 3 partly started, 2026-11-29. Built and tested: the local LiveKit server, STT and TTS servers on the GPU host, and a voice worker (`src/hr_agent/voice/`) that runs the full chain with a fake caller. Not built yet: the token endpoint, the browser client, the role-wide tool registry, on-screen confirmations (sections 5 to 9 below are still the plan). See section 0 for what was measured.

Sources: LiveKit Agents docs, the public repo `codebasics/lauki-voice-agent`, Ollama docs, vLLM docs, Speaches. Anything marked **unverified** was not confirmed from a page or by running code.

## 0. Spike results (2026-11-29, fake data only)

What runs now:

| Part | What | Where | GPU memory |
|---|---|---|---|
| Real-time server | LiveKit 1.13, dev mode | this machine, `127.0.0.1:7880` (compose profile `voice`) | none |
| STT | vLLM 0.34.0 serving `Qwen/Qwen3-ASR-1.7B` (was 0.6B; switched because the 0.6B model mis-heard short questions) through `/v1/audio/transcriptions` (plain REST, not the realtime websocket), API key required | GPU host (RTX 3090), port 8000 | about 5.5 GB: weights 3.9 GiB, `--gpu-memory-utilization 0.26 --max-model-len 2048 --max-num-seqs 4`. Lower settings failed: 0.22 with 4096 left no KV cache. The GPU showed 7.2 GB used with Kokoro included |
| TTS | Kokoro-82M through Kokoro-FastAPI (`/v1/audio/speech`, voice `af_heart`) | GPU host, port 8880, no authentication | about 1 GB |
| LLM | `gemma4:12b` on Ollama (unchanged) | GPU host, port 11434 | about 12 GB |
| Brain | LangChain `create_agent` graph with 4 read-only tools, through LiveKit's `LLMAdapter` | `src/hr_agent/voice/` on this machine | none |

With the 0.6B model, STT and TTS together used about 4.6 GB; with the 1.7B model they use about 7.2 GB, so with `gemma4:12b` (about 12 GB) the card holds roughly 19 GB of its 24 GB. Not tested with Gemma loaded at the same time. `phonon` could not be used: Ollama replied `this model requires MLX support, but the MLX runtime is not available` on the Linux host.

Measured with `python -m hr_agent.voice.selftest <fake user email> "<question>"` (a fake caller speaks into a LiveKit room, the worker answers, the reply is transcribed again):

- Question "How many days of annual leave do I have left this year?" was transcribed exactly. The answer, "You have eighteen days of annual leave available for this year", matches the database (18 entitled, 0 used).
- "What is the next public holiday?" gave "Victory Day on December sixteenth", matching the tool data.
- First spoken audio came 2.4 to 3.2 seconds after the caller stopped talking, with the model warm. STT alone took about 0.1 s and TTS about 0.12 s for a short sentence. The cold start of the model is not included.
- Salary and payroll requests were refused by voice and pointed to the HR screen. A LiveKit token for an unknown user id got no agent audio and the worker logged `voice session refused`.

Answers to the spike questions in section 11:

1. `openai.STT(base_url=...)` works in Python (livekit-plugins-openai 1.9.0). No custom STT class is needed. It is not a streaming STT, so `AgentSession` cuts speech with the Silero VAD.
2. Turn detection used: `turn_detection="vad"`. The hosted `inference.TurnDetector` is not used. Quality of VAD-only turn taking was not measured with real speech.
3. `LLMAdapter` accepts a `create_agent` graph and `context=HRRequestContext`; the context reached the tools (the leave balance was read for the right user).
4. Interrupts (approval pauses) were **not** tested. Version 1 has no tool that pauses.
5. **Tool results were spoken aloud** by the adapter (it speaks any message with text). `SpeechOnlyGraph` in `voice/graph.py` drops tool-result messages; after that the answers were clean.
6. Kokoro with `response_format="pcm"` works with `openai.TTS`.
7. GPU sharing: vLLM started while Ollama was idle (about 66 MB used). Whether it also starts while `gemma4:12b` is loaded was not tested; the three together need about 17 GB of 24 GB.

Bugs found by testing, and fixed:

- The model did not know today's date, so it asked for the leave balance of **2024**, got an empty list, and then either invented "12 days" or said "not allowed". Fixed in `voice/prompt.py`: today's date is in the prompt, and a rule says to state only numbers a tool returned and to say "I could not find a record" for an empty result. 5 of 5 runs then answered 18. This is the main risk of a 12B model for HR data and needs a regression set (section 10).
- Tool output was read aloud (see 5 above).
- The caller's room also streams silence frames, which made the first version of the self-test report wrong timings; the test now measures from detected speech.

How to rerun:

```bash
docker compose --profile voice up -d livekit                 # this machine
uv run python -m hr_agent.voice.worker dev                   # the worker (needs the three servers and .env)
uv run python -m hr_agent.voice.selftest masud.uddin@meghnadigital.example "How many days of annual leave do I have left this year?"
```

GPU host setup (run by ssh on the GPU host; `[STT_KEY]` is a random key you generate and also put in `.env` as `STT_API_KEY`):

```bash
docker pull vllm/vllm-openai:latest            # 36 GB image
docker run -d --name vllm-asr --restart unless-stopped --device nvidia.com/gpu=all --ipc=host \
  -p [GPU_HOST_LAN_IP]:8000:8000 -v hf-cache:/root/.cache/huggingface \
  vllm/vllm-openai:latest Qwen/Qwen3-ASR-1.7B --gpu-memory-utilization 0.26 --max-model-len 2048 --max-num-seqs 4 --api-key [STT_KEY]
docker run -d --name kokoro --restart unless-stopped --device nvidia.com/gpu=all \
  -p [GPU_HOST_LAN_IP]:8880:8880 ghcr.io/remsky/kokoro-fastapi-gpu:latest   # 12.8 GB image
```

Open items from this spike: the TTS server has no authentication (same exposure as Ollama on the LAN; put both behind the reverse proxy or a firewall rule before anything but a test), the dev-mode LiveKit keys are public, the model sometimes needs hints in the prompt (see the date bug), the Kokoro voice says the company name as "Magna" in one test, and a model that is cold takes much longer than the 3 seconds measured.

### 0.1 Scope change (2026-11-29, after the first browser test)

The first worker used a narrow graph with 4 tools (date, holidays, leave balance, own leave requests) and could not answer "how many employees" or leave-policy questions that the text chat answers. Decision: voice now uses the **same supervisor and specialists as the text chat** (`build_agent`, per the caller's role), in a **read-only** mode: every tool that needs a confirmation (the `interrupt_on` tools: submit, cancel, create, register, propose, assign and so on) is removed from the specialists, because a spoken "yes" is not a confirmation and voice has no confirm card. The text chat is unchanged (`read_only` defaults to off). Voice adds a style block to the supervisor prompt (short sentences, no codes, no guessing, "needs the text chat" for actions), uses an in-memory checkpointer, and has no cloud model fallback. Sections 6 and the tool allowlist below describe the earlier narrower plan; the read-only rule replaces the allowlist.

Known limits of this version: much longer answers than the 4-tool version (a supervisor hand-off takes several model calls, so expect seconds to tens of seconds, not 3); the 0.6B speech model mishears ("sleep policies" and "leap policies" for "leave policies") and turns background noise into phantom sentences ("So, yeah."); sensitive read-only data (for example pay slips) can be read aloud, so decide whether to block those tools by voice too.

## 1. Goal and ground rules

Today the assistant works as text to text: the web chat sends a message, the supervisor graph (Gemma 4 12B on the Ollama server) answers, and the answer streams back. Goal: a person can also speak to it in the browser and hear the answer, with the same assistant behind it.

Ground rules:

1. **The text path does not change.** Voice is an extra door into the same agents. No edit to `threads/router.py`, `threads/sse.py` or the existing chat behavior is needed. All new code is additive and switched on by `VOICE_ENABLED` (off by default). The existing 479 tests must keep passing unchanged.
2. **Voice never loosens a rule.** Same identity check, same role permissions (`rbac.authorize`), same audit rows, same masking, same "people decide" rules from `CLAUDE.md` (no payroll approval, no rating, salary or status change, no feedback submission).
3. **Spoken words are not proof of identity and not approval.** Identity comes only from the verified login. Anything that changes data is confirmed on screen, never by voice.
4. **Everything stays on our network.** Audio is personal data. No cloud STT, TTS or LLM, and no Ollama `:cloud` models.
5. **English first.** Bengali is a separate decision after a real evaluation (section 11).

## 2. Where we start (how text chat works today)

```
browser --POST /api/v1/threads/{id}/messages--> router -> rate limit (Redis) -> agent_for(role) -> agent.astream(...)
                                                 |  identity: HR access token -> current_ctx() -> HRRequestContext (user, employee, role, department)
                                                 |  graph: one per role in app.state.agents (build_registry), checkpointer + store in Postgres
                                                 |  stream: sse.stream_events() turns chunks into token / status / confirm_required / done events
```

Facts the voice design depends on:

- The graph is built per role at startup with `context_schema=HRRequestContext`; tools read the caller's identity from that context, never from the model's arguments.
- A thread is the unit of conversation (`thread_id` in the checkpointer). Titles and history come from `threads/service.py`.
- Actions that need a person's approval pause the graph (an interrupt) and the UI shows a confirm card.
- `run_config()` adds LangSmith masking and the `AGENT_TRACE` terminal trace.

## 3. Target architecture

```
browser (mic, speaker)  <--WebRTC-->  LiveKit server (this machine, localhost only)  <-->  voice worker (new Python process)
   |                                                                                          |
   | 1. HR login (existing)                                                                   |  STT  : audio -> text   (vLLM Whisper or Ollama)   [LAN GPU host]
   | 2. POST /api/v1/voice/token  -> LiveKit token (short-lived, opaque identity)             |  LLM  : existing supervisor graph via LangChain LLMAdapter, same Gemma 4 12B
   | 3. join room, talk                                                                       |  TTS  : text -> audio   (Ollama `phonon`)         [LAN GPU host]
```

Components:

| Part | Choice | Why | Status |
|---|---|---|---|
| Real-time transport | LiveKit server, dev mode, localhost only | Chosen by you | Running |
| Voice worker | LiveKit Agents (`livekit-agents[langchain,openai]~=1.8`, Silero VAD) | Handles voice activity detection, turn-taking, interruptions and audio streaming | To build |
| Brain | Existing supervisor graph through `langchain.LLMAdapter(graph=..., context=...)` | Reuses all agents, tools, RBAC and skills | Adapter fit documented; details in spikes |
| STT | vLLM `POST /v1/audio/transcriptions` (decided): `Qwen/Qwen3-ASR-0.6B` for real time, or `openai/whisper-small` as the simple start (section 3.1) | vLLM documents both; Ollama names no STT model | Spike |
| TTS | Ollama `phonon` (31M, English) first; Kokoro-82M as alternative. Core vLLM has no TTS (section 3.1) | Smallest, already installed | Spike |
| Frontend | `livekit-client` npm package in `frontend/` | Bundled by Vite, no third-party script tags | To build |

### 3.1 Model shortlist for the extra 5 to 6 GB of GPU memory (gemma4:12b already uses about 12 GB)

Sizes below: parameter counts come from the model cards or docs; the "weights" column is **my estimate** (parameters x 2 bytes for 16-bit), because none of the pages state VRAM. Real use adds roughly 1 to 2 GB per server for the CUDA context and working memory (**estimate**). Measure with `nvidia-smi` in the spike.

Speech to text (served by vLLM `/v1/audio/transcriptions`, needs `pip install vllm[audio]`):

| Model | Params | Weights (est.) | Streaming | English quality (card) | Note |
|---|---|---|---|---|---|
| `Qwen/Qwen3-ASR-0.6B` | 0.6B (metadata 0.9B) | about 1.8 GB | Yes, vLLM realtime websocket | LibriSpeech 2.11 / 4.55 (offline) | Needs `--hf-overrides '{"architectures":["Qwen3ASRRealtimeGeneration"]}'`. Best fit for real time. |
| `openai/whisper-small` | 244M | about 0.5 GB (use 16-bit) | No (use VAD cut utterances) | LibriSpeech 3.43 / 7.63 | Documented on vLLM, simplest, multilingual. |
| `openai/whisper-base` / `whisper-tiny` | 74M / 39M | under 0.2 GB | No | 5.0 / 12.8 and 7.5 / 17.2 | Only if memory is very tight. |
| `openai/whisper-large-v3-turbo` | 809M | about 1.6 GB | No | not shown | The docs' own example; better accuracy. |
| `ibm-granite/granite-4.0-1b-speech` | about 2B (metadata) | about 4 GB | Not mentioned | 1.42 / 2.85 (best) | Card serve line uses `--max-model-len 2048`. Probably too big beside Gemma. |

Text to speech: core vLLM does **not** serve TTS (no `/v1/audio/speech` in its docs). The separate project vLLM-Omni does, but it needs Python 3.12, `vllm==0.32.0`, `vllm-omni==0.32.0` and a CUDA 13 driver, and its docs do not show a serve command for small TTS models. Practical options:

| Model | Params | Weights (est.) | Served by | Note |
|---|---|---|---|---|
| `phonon` (Gradium) | 31M | under 0.1 GB | Ollama `/v1/audio/speech` (already on your server, 0.40.19); also listed by vLLM-Omni as `gradium/phonon-31m-en` | English only. Smallest option, nothing new to install. |
| `hexgrad/Kokoro-82M` | 82M | about 0.2 GB | Kokoro-FastAPI (the setup LiveKit documents for Kokoro) | 24 kHz, 54 voices, Apache 2.0. Not vLLM. |
| `Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice` | 0.6B (metadata 0.9B) | about 1.8 GB | `qwen-tts` package (not vLLM per its card) | Card claims streaming and 97 ms latency; Apache 2.0. |
| `Ming-omni-tts-0.5B`, `Fun-CosyVoice3-0.5B`, `Audio8-TTS-Preview-0.6b` | about 0.5 to 0.6B | about 1 to 1.2 GB | vLLM-Omni (listed) | Language and streaming not checked. |
| Orpheus 3B | about 3 to 4B | too large here | not vLLM | Skip. |

Recommended combinations inside 5 to 6 GB:

- **A (real time):** Qwen3-ASR-0.6B on vLLM (about 3 GB with overhead) + `phonon` on Ollama (about 0.1 GB). Total roughly 3 to 4 GB. Cost: LiveKit has no plugin for vLLM's realtime websocket (`/v1/realtime`, 16 kHz PCM16), so a custom STT class is needed.
- **B (simplest):** `whisper-small` on vLLM (about 2 GB with overhead) + Kokoro-82M or `phonon`. Total roughly 2 to 3 GB. Whisper is not streaming, so audio is cut into utterances by a Silero VAD and sent through the plain REST endpoint with LiveKit's `StreamAdapter`.

vLLM reserves memory as a fraction of the **whole GPU** (`--gpu-memory-utilization`). Set the fraction to the GB you can spare divided by total GPU memory. Whether vLLM starts when another server (Ollama) already holds memory on the same GPU is **unverified**; test it first.

Open question that decides some glue code: LiveKit's Python `openai.STT` and `openai.TTS` plugins take a base URL in the documented Kokoro pattern for TTS. For STT the Python `base_url` argument is **unverified**. If it is missing, a small custom STT class (about 60 lines) calls the OpenAI-compatible endpoint, wrapped by `StreamAdapter` and a Silero VAD because Whisper is not a streaming model.

## 4. How the worker reaches the agent (two designs)

**Design A (recommended): in-process graph through `LLMAdapter`.** The worker builds the same per-role graph, using the same `build_agent()` code and the same Postgres checkpointer and store, and hands it to `LLMAdapter`. LiveKit's docs require a locally compiled graph for the adapter and support `create_deep_agent` graphs. The cost: the worker repeats a few things the chat router does today, so each is called through the existing services and nothing is re-implemented: `ratelimit.check`, `audit.record("chat.message")`, `threads/service.record_message` (thread title and history).

**Design B (fallback): HTTP bridge.** A small custom LiveKit `llm.LLM` class calls our own chat endpoint and reads the SSE stream. One code path for text and voice, nothing duplicated. The worker would need a way to call the API as the user, which means an internal short-lived credential; that is a sensitive design, so B is used only if A cannot handle approval pauses (spike question 4).

## 5. Identity and access (the security core)

1. The browser calls `POST /api/v1/voice/token` with its normal HR access token. The endpoint checks the user as `chat_ctx` does today, requires the new `voice.use` permission in `core/rbac.py`, applies the rate limit, and writes an audit row `voice.session_start`.
2. It returns a LiveKit token, signed with our LiveKit API secret, with: identity = the user id as an opaque string (never a name or email: LiveKit's token page says identity and room name appear in logs and are not redacted), one room per session (random name), publish audio only, a time limit of about 10 minutes (renewed by calling the endpoint again, because a self-hosted LiveKit server has no revocation), and agent dispatch to our worker.
3. The worker takes the participant identity from the room, loads the user from `hr.users` and rebuilds `HRRequestContext` with the **current** role. This is the same method the report job already uses. It ignores any metadata the client could set. A deleted, deactivated or demoted user gets no session or fewer tools.
4. The worker passes that context to the graph with `LLMAdapter(context=...)`, and uses a `thread_id` per voice session through `run_config()`, so masking and `AGENT_TRACE` apply and the conversation appears in the user's thread list.
5. Dev-mode keys (`devkey` / `secret`) are public. Before the token endpoint is built, set our own `LIVEKIT_API_KEY` and `LIVEKIT_API_SECRET` in `.env` (placeholders in `.env.example`) and start LiveKit with `--keys`.

## 6. What the voice assistant may do (tool policy)

A second graph registry is built for voice from the same specialist specs, filtered to an **allowlist of tool names**. A specialist left with no tools is dropped. The text registry is not touched.

Version 1 is read-only and low-sensitivity:

- Allowed: `get_leave_balance`, `list_my_leave_requests`, `list_holidays`, `list_announcements`, `search_hr_documents`, `get_my_attendance_summary`, `list_my_notifications`, `get_my_profile`, `get_my_grievance_status`, `list_my_tickets`.
- Not by voice in v1: everything about payroll and salary slips (`get_salary_slip`, `calculate_payroll_preview`, `find_payroll_discrepancies`, `estimate_final_settlement`), performance and PIPs, recruitment and candidate data, analytics SQL, monitoring and compliance findings, anything that writes (`submit_leave_request`, `register_grievance`, `create_hr_ticket`, workflows, announcements). A speaker can be overheard, and spoken names, codes and amounts are easy to mishear.
- No approval pauses exist in v1, so the open interrupt question cannot cause trouble.

Version 2 (after the spikes): actions that need confirmation. The voice agent says what it prepared and asks the person to confirm **on screen**; the confirm card reaches the browser over the LiveKit data channel or through the existing thread API. A spoken "yes" never confirms anything.

Other voice rules, written into a voice-specific supervisor prompt and tested:

- Short sentences, no markdown, tables or lists; dates and numbers written to be spoken; employee codes, emails and phone numbers are never read out.
- Preemptive generation is **disabled** (LiveKit starts the model before the person has finished speaking by default; our tools write audit rows).
- Prompt-injection check: spoken text is untrusted input exactly like typed text; the same guards apply.
- A short notice at session start that the session is processed by the HR assistant and not recorded (wording to be agreed with whoever owns HR privacy).

## 7. Latency plan (the main product risk)

Text chat takes 20 to 120 seconds on complex questions with 5 to 10 model calls. Voice needs the first spoken word in about 2 to 3 seconds. Plan:

- The voice registry is small (section 6), so most questions need one specialist and one or two tools.
- The agent speaks a short filler ("Let me check that") with LangGraph's `get_stream_writer()` while a tool runs. The LiveKit docs describe this for the adapter.
- Slow work is refused politely and moved to the existing background pattern ("that will take a while; I'll put it in your notifications").
- Specialists already get `read_file` only (done earlier), which shortens every call.
- Measure and print per stage in the `AGENT_TRACE` style: speech end, transcript ready, first model token, tool time, first audio byte. Set a budget per stage after the first measurements.
- Share the GPU deliberately: Ollama keeps `gemma4:12b` loaded; start vLLM with a small `--gpu-memory-utilization` (the vLLM pages do not mention GPU sharing, **unverified**).

If a 12B model with the supervisor chain cannot meet the budget, the fallback is a smaller voice-only graph with one router prompt and direct tools.

## 8. Code layout (follows `docs/ARCHITECTURE.md`)

New, nothing existing edited except small registrations:

- `src/hr_agent/modules/voice/`: `router.py` (token endpoint, thin), `service.py` (authorize `voice.use`, build token, audit), `schemas.py`.
- `src/hr_agent/voice/`: `worker.py` (LiveKit entrypoint, no work at import time), `agent.py` (session setup: VAD, STT, TTS, adapter, preemptive off), `registry.py` (voice allowlist and filtered graphs), `prompt.py` (voice supervisor text), `stt.py` (only if a custom STT class is needed).
- Small edits: `core/rbac.py` (`voice.use`), `api/routers.py` (register router), `core/config.py` (settings below), `docker-compose.yml` (`voice-worker`, profile `voice`), `frontend/` (voice button), docs.
- Settings (names only; values in `.env`, never committed): `VOICE_ENABLED`, `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`, `STT_BASE_URL`, `STT_MODEL`, `TTS_BASE_URL`, `TTS_MODEL`, `TTS_VOICE`.
- The worker module must not do work on import (a lesson from the Lauki repo).

## 9. Frontend

A "Talk" control in the chat page using `livekit-client`: ask for the token, join, show mute and end buttons, show the live transcript as plain text (never raw HTML), show clear errors (no microphone, network, session expired). The HR access token stays in `sessionStorage` only; the LiveKit token is held in memory. No third-party scripts. Browsers allow the microphone only on `localhost` or HTTPS, which matters when the UI is opened from another machine.

## 10. Tests and evaluation

- Automated (no audio, no model): token endpoint (role without `voice.use` refused, user deleted or demoted, identity has no personal data, rate limit, audit row); registry filtering (voice graph offers only allowlisted tools and no write tool); worker context rebuild; voice prompt contains the rules; text tests unchanged.
- Scripted-model tests for the adapter wiring, as the existing tests do for chat.
- Manual with the worker in `console` mode: latency per stage, interruption behavior, fake-voice recordings only (no real employee audio).
- Red team: spoken prompt injection, asking for another person's data, asking to approve or pay, misheard names and codes, background voices.
- Compliance review item: confirm with the policy owner where transcripts are stored (they land in the existing thread history), how long, and who may read them.

## 11. Phases

| Phase | Work | Exit check |
|---|---|---|
| 0 | Local LiveKit server (done) | `curl http://127.0.0.1:7880` returns `OK` |
| 1 | Spikes in the terminal: pull `phonon` and a Whisper model, test the two endpoints with `curl` and a fake recording; `console`-mode worker with a tiny `create_agent` graph; answer the questions below | Each question has an answer written in this file; latency per stage recorded |
| 2 | Own LiveKit keys; `voice.use`; token endpoint; worker rebuilds the context from `hr.users`; audit | Tests in section 10 (access part) pass |
| 3 | Voice registry (allowlist), voice prompt, preemptive off, filler lines; supervisor graph through `LLMAdapter` | Scripted-model tests pass; console session answers a leave-balance question as a test user |
| 4 | Browser client | A real browser session on this machine, end to end, with a test user |
| 5 | Hardening: rate limits per user, session length limit, retention decision, docs, `AGENT_TRACE` voice stages, compose service | Full test suite and `ruff` pass; checklist reviewed |
| 6 | Version 2: confirmations on screen; Bengali evaluation | Separate decision |

Spike questions (phase 1):

1. Does `openai.STT(base_url=...)` work against vLLM or Ollama in Python? If not, write the custom class.
2. Which Whisper model on which server is accurate and fast enough for English? Compare `whisper-small` and `whisper-large-v3-turbo` on vLLM against any Whisper build on Ollama. (The `.en` checkpoints are not mentioned in the vLLM docs; try them.)
3. Which turn detection works fully local? LiveKit's `inference.TurnDetector()` is hosted. The turn-detector and VAD pages were not read.
4. Does `LLMAdapter` work with `create_deep_agent` and its subagents? With `subgraphs=False`, are only supervisor tokens spoken? What does it do on a graph interrupt?
5. Do tool or subagent messages leak into speech (the Lauki `SpeechOnlyGraph` filter)?
6. Does `phonon` through `openai.TTS(..., response_format="pcm")` stream with acceptable delay? Which voice?
7. GPU memory: can Ollama (`gemma4:12b`), the STT server and `phonon` share the GPU?

## 12. Risks

- Latency may stay too high with this supervisor chain (fallback in section 7).
- Speech recognition errors on names, codes and numbers: the v1 allowlist avoids actions and avoids spoken identifiers.
- `LLMAdapter` may not handle approval pauses; then Design B or a custom approval flow is needed (only affects v2).
- One GPU for the LLM, STT and TTS may be too slow; measure before deciding where each runs.
- Local Bengali: Whisper lists `bn`, accuracy is unmeasured, and no local Bengali TTS was found. English-only until evaluated. Cloud Bengali services exist but break the "everything local" rule and would need a data-residency decision.
- Unauthenticated model servers: Ollama, vLLM and Speaches have no authentication by default. Keep them on the private network or behind an authenticated proxy; never publish their ports.
- Bangladesh Bank and privacy: spoken HR content is personal data; the plan keeps it local, unrecorded and under the same audit and retention rules as text. Legal review of the notice and retention wording is still needed.

## 13. Decisions needed from you

1. First STT server: vLLM (`whisper-small`) or Ollama? Recommendation: vLLM, because its transcription endpoint is documented.
2. Is the version-1 allowlist (section 6) the right scope?
3. Which roles get `voice.use` first? Recommendation: employees, then HR roles later.
4. Will the browser always be on the same machine as LiveKit in development? If not, LAN binding, TLS and our own keys are needed sooner.

## 14. Not verified

Minimum Python version of the LiveKit packages. Python `openai.STT` with `base_url`. Local turn detector and VAD pages. `LLMAdapter` behavior on interrupts. vLLM and Ollama transcription quality for English on our audio. GPU memory when Ollama, vLLM and `phonon` share a card. WebRTC media through Docker Desktop (only signalling on 7880 was tested). Bengali quality for any model.

## 15. Lessons from the Lauki repo

Copy: the worker shape (`AgentServer`, `@server.rtc_session()`, `console` mode), `LLMAdapter` around a `create_agent` graph, the `SpeechOnlyGraph` idea, a spoken greeting. Avoid: account data returned for any phone number the caller says, cloud inference and Groq, work at import time, settings that bypass the config file, two prompts, unpinned dependencies, `hash()` for ticket numbers.

## 16. Sources

- LiveKit LangChain adapter: https://docs.livekit.io/agents/models/llm/langchain/
- Pipelines, turn handling: https://docs.livekit.io/agents/models/pipelines.md , https://docs.livekit.io/agents/logic/turns/tuning.md
- Ollama LLM, Kokoro TTS, models overview: https://docs.livekit.io/agents/models/llm/ollama.md , https://docs.livekit.io/agents/models/tts/kokoro.md , https://docs.livekit.io/agents/models.md
- Jobs and participant identity: https://docs.livekit.io/agents/server/job.md
- Tokens and grants: https://docs.livekit.io/frontends/reference/tokens-grants.md
- Local server: https://docs.livekit.io/transport/self-hosting/local/
- Ollama OpenAI compatibility and speech: https://docs.ollama.com/api/openai-compatibility , https://docs.ollama.com/capabilities/speech.md
- vLLM speech-to-text: https://docs.vllm.ai/en/latest/serving/online_serving/speech_to_text/ , https://docs.vllm.ai/en/latest/models/supported_models/
- Speaches: https://github.com/speaches-ai/speaches
- Lauki repo: https://github.com/codebasics/lauki-voice-agent
