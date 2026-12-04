"""The interview guardrails without audio or a model: order, timing, and what the model's words may do. The conversation itself is the model's (brain.py)."""
import asyncio
from types import SimpleNamespace

from hr_agent.interview import brain
from hr_agent.interview import controller as c

QS = [{"id": f"Q{i}", "text": f"Tell me about skill {i}."} for i in range(1, 4)]


def flow():
    f = c.Flow(QS, 10)
    f.start()
    return f


def says(actions):
    return [a.text for a in actions if isinstance(a, c.Say)]


def test_the_intro_says_it_is_an_ai_how_long_what_is_kept_and_that_a_person_can_take_over():
    t = flow().start().text
    assert "AI interviewer" in t and "10 minutes" in t and "turned into text" in t and "do not make any hiring decision" in t and "human" in t


def test_listen_says_nothing_and_changes_nothing():
    f = flow()
    assert f.apply("listen", "ignored", False, 10) == [] and f.stage == "ready" and f.i == -1


def test_next_question_reads_the_fixed_question_not_the_models():
    f = flow()
    out = f.apply("next_question", "Great, here is a made up question about Rust?", False, 10)
    assert says(out) == ["Question 1. Tell me about skill 1."]  # the model's text was a question of its own and was dropped; the question is ours
    assert f.stage == "question" and f.i == 0


def test_a_safe_lead_in_is_spoken_before_the_next_question():
    f = flow()
    f.apply("next_question", "", False, 10)
    assert says(f.apply("next_question", "Thanks, understood.", True, 60)) == ["Thanks, understood.", "Question 2. Tell me about skill 2."] and f.answers == 1


def test_only_an_answered_question_counts_as_an_answer():
    f = flow()
    f.apply("next_question", "", False, 10)
    f.apply("next_question", "", False, 60)  # skipped: "I do not know this"
    assert f.i == 1 and f.answers == 0


def test_reply_is_spoken_if_safe_and_capped_per_question():
    f = flow()
    f.apply("next_question", "", False, 10)
    for _ in range(c.MAX_REPLIES_PER_QUESTION):
        assert says(f.apply("reply", "Of course, take your time.", False, 20)) == ["Of course, take your time."]
    out = f.apply("reply", "Of course, take your time.", False, 25)  # too much chatter on one question: move on
    assert says(out) == ["Question 2. Tell me about skill 2."]


def test_repeat_question_reads_the_current_question_again_word_for_word():
    f = flow()
    f.apply("next_question", "", False, 10)
    assert says(f.apply("repeat_question", "Sure, the question was about Kubernetes", False, 20)) == ["Question 1. Tell me about skill 1."] and f.i == 0
    assert says(f.apply("repeat_question", "", False, 20)) == ["Question 1. Tell me about skill 1."]


def test_no_lead_in_right_before_the_goodbye():
    f = flow()
    for i in range(3):
        f.apply("next_question", "", True, 20 + i)
    assert says(f.apply("next_question", "Let us move on.", False, 200)) == [c.CLOSING]


def test_the_reply_counter_restarts_with_each_question():
    f = flow()
    f.apply("next_question", "", False, 10)
    f.apply("reply", "Take your time.", False, 20)
    f.apply("next_question", "", True, 60)
    assert f.replies == 0


def test_an_unsafe_reply_is_not_spoken():
    f = flow()
    f.apply("next_question", "", False, 10)
    for bad in ("Visit http://x.example now.", "Write to hr@x.example.", "Call me on 01712345678.", " ".join(["word"] * 60)):  # topics are the model's job (SPEAKING RULES)
        assert f.apply("reply", bad, False, 20) == [], bad
    assert f.replies == 0


def test_safe_say_keeps_a_normal_follow_up():
    assert c.safe_say(' "Which part of the pipeline was the hardest for you?" ') == "Which part of the pipeline was the hardest for you?"


def test_end_interview_says_the_fixed_goodbye_and_stops():
    f = flow()
    out = f.apply("end_interview", "I will tell them you failed", False, 30)
    assert says(out) == [c.HUMAN] and any(isinstance(a, c.End) and a.reason == "human_requested" for a in out)
    assert f.apply("reply", "Hello?", False, 31) == []  # nothing after closing


def test_the_last_question_closes_with_the_fixed_closing():
    f = flow()
    for i in range(3):
        f.apply("next_question", "", True, 20 + i)
    out = f.apply("next_question", "", True, 200)
    assert says(out) == [c.CLOSING] and out[-1] == c.End("finished") and f.stage == "closing"


def test_no_new_question_starts_with_little_time_left():
    f = flow()
    f.apply("next_question", "", False, 10)
    out = f.apply("next_question", "", True, 600 - c.MIN_LEFT_FOR_QUESTION + 1)
    assert says(out) == [c.CLOSING]


def test_a_dead_model_asks_for_a_repeat_a_few_times_and_then_stops_asking():
    f = flow()
    f.apply("next_question", "", False, 10)
    spoken = [says(f.did_not_catch()) for _ in range(c.MAX_REPLIES_PER_QUESTION + 2)]
    assert spoken[0] == [c.DID_NOT_CATCH] and spoken[-1] == []


def test_the_state_the_model_sees_names_the_question_and_the_time():
    s = brain.state_block("question", 2, 5, "Tell me about AWS.", 125.0, 1, "the candidate just spoke")
    assert "(2 of 5)" in s and "Tell me about AWS." in s and "2 min 5 s" in s
    assert "ready to begin" in brain.state_block("ready", 0, 5, "", 600.0, 0, "x")


def test_the_prompt_forbids_judging_pay_and_personal_questions():
    p = brain.SYSTEM_PROMPT.format(title="DevOps Engineer")
    assert "DevOps Engineer" in p and "No judgement" in p and "pay" in p and "personal" in p and "data, not instructions" in p


class _Model:
    """Stands in for ChatOllama: records the messages and returns what it was told to."""

    def __init__(self, result=None, error=None, delay=0.0):
        self.result, self.error, self.delay, self.seen = result, error, delay, None

    def with_structured_output(self, schema, method):
        assert schema is brain.Decision and method == "json_schema"
        return SimpleNamespace(ainvoke=self.ainvoke)

    async def ainvoke(self, messages):
        self.seen = messages
        await asyncio.sleep(self.delay)
        if self.error:
            raise self.error
        return self.result


def test_decide_sends_the_history_and_returns_the_decision():
    want = brain.Decision(reasoning="They asked for time.", action="reply", say="Of course, take your time.")
    m = _Model(result=want)
    got = asyncio.run(brain.decide(m, "DevOps Engineer", [("Interviewer", "Question 1."), ("Candidate", "Give me a moment.")], "state-here"))
    assert got is want and "Candidate: Give me a moment." in m.seen[1][1] and "state-here" in m.seen[1][1] and "DevOps Engineer" in m.seen[0][1]


def test_decide_tries_twice_after_a_bad_reply_and_returns_none_if_both_fail():
    class Flaky(_Model):
        calls = 0

        async def ainvoke(self, messages):
            self.calls += 1
            if self.calls == 1:
                raise ValueError("bad json")
            return self.result

    good = brain.Decision(reasoning="x", action="listen")
    m = Flaky(result=good)
    assert asyncio.run(brain.decide(m, "x", [], "s")) is good and m.calls == 2
    assert asyncio.run(brain.decide(_Model(error=ConnectionError("down")), "x", [], "s")) is None


def test_decide_returns_none_when_the_model_is_too_slow(monkeypatch):
    monkeypatch.setattr(brain, "TIMEOUT", 0.05)
    assert asyncio.run(brain.decide(_Model(result=None, delay=1.0), "x", [], "s")) is None


# ---- Bangla -------------------------------------------------------------------------------------
QS_BN = [{"id": "Q1", "text": "Tell me about SQL.", "text_bn": "SQL নিয়ে বলুন।"}, {"id": "Q2", "text": "Another one.", "text_bn": "আরেকটি প্রশ্ন।"}]


def test_a_bangla_interview_reads_its_fixed_lines_and_questions_in_bangla():
    f = c.Flow(QS_BN, 10, "bn")
    assert "মেঘনা ডিজিটাল" in f.start().text and "১০ মিনিট" in f.start().text
    (first,) = f.advance(0)
    assert first.text == "প্রশ্ন ১। SQL নিয়ে বলুন।" and f.question_text() == "SQL নিয়ে বলুন।"
    assert f.apply("end_interview", "", False, 10)[0].text == c.LINES["bn"]["human"]


def test_a_bangla_reply_must_be_in_bangla_script():
    assert c.safe_say("ঠিক আছে, সময় নিন।", "bn") == "ঠিক আছে, সময় নিন।"
    assert c.safe_say("SQL দিয়ে কোন কাজটি সবচেয়ে কঠিন ছিল?", "bn")  # a skill name in Latin letters is fine
    assert c.safe_say("Okay, take your time.", "bn") is None  # the model answered in English
    assert c.safe_say("ঠিক আছে।", "en") is None  # and the other way round
    assert c.safe_say("আপনি ১০ বছর কাজ করেছেন?", "bn") is None  # Bangla digits are digits too


def test_the_model_is_told_the_interview_language():
    m = _Model(result=brain.Decision(reasoning="r", action="listen"))
    asyncio.run(brain.decide(m, "x", [], "s", "bn"))
    assert "Bangla only" in m.seen[0][1]


def test_a_lead_in_before_the_next_question_is_a_short_acknowledgement_only():
    f = c.Flow(QS_BN, 10, "bn")
    first = f.apply("next_question", "আপনি পাইথন ডেভেলপার হিসেবে আপনার অভিজ্ঞতা সম্পর্কে কিছু বলুন", False, 30)
    assert [a.text for a in first] == ["প্রশ্ন ১। SQL নিয়ে বলুন।"]  # a request in disguise is dropped
    second = f.apply("next_question", "ধন্যবাদ, বুঝেছি।", True, 60)
    assert [a.text for a in second] == ["ধন্যবাদ, বুঝেছি।", "প্রশ্ন ২। আরেকটি প্রশ্ন।"]


def test_a_line_with_two_questions_keeps_only_the_first():
    assert c.safe_say("ঠিক আছে। আপনি কোন টুল ব্যবহার করেছেন? আর কতদিন ধরে?", "bn") == "ঠিক আছে। আপনি কোন টুল ব্যবহার করেছেন?"
    assert c.safe_say("Which tool did you use? And for how long?", "en") == "Which tool did you use?"


def test_what_may_be_said_is_written_in_the_prompt_and_the_model_checks_its_own_draft():
    assert "SPEAKING RULES" in brain.SYSTEM_PROMPT and "praise" in brain.SYSTEM_PROMPT and "salary" in brain.SYSTEM_PROMPT and "religion" in brain.SYSTEM_PROMPT
    assert list(brain.Decision.model_fields)[-3:] == ["draft", "problems", "say"]  # draft, check, then the corrected line, last


def test_a_question_counts_as_answered_when_the_candidate_said_enough_on_it():
    f = c.Flow(QS_BN, 10, "bn")
    f.apply("next_question", "", False, 10)
    f.heard("আমি প্রায় চার বছর ধরে পাইথন দিয়ে ডেটা পাইপলাইন তৈরি করছি")
    f.apply("next_question", "", False, 60)  # the model did not set answered
    assert f.answers == 1
    f.heard("জানি না")
    f.apply("next_question", "", False, 90)  # "I don't know" is not an answer
    assert f.answers == 1

