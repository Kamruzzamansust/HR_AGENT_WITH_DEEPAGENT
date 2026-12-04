"""The guardrails of the interview, as plain logic: the clock, the fixed lines, the order of the questions, and the check on anything the model says.

The model runs the conversation (see `brain.py`): it reads what was said and decides to listen, reply, move on or end. It never writes a question, never ends
the interview by itself on time, and nothing it says is spoken unless it passes `safe_say`. No audio, no model and no clock of its own in this file.
"""
import logging
import re
import unicodedata
from dataclasses import dataclass

WARN_AT_LEFT = 60  # seconds left when the one-minute warning is said
MIN_LEFT_FOR_QUESTION = 90  # no new question starts with less than this left
MAX_REPLIES_PER_QUESTION = 4  # after this much back and forth on one question, the next question is read out
log = logging.getLogger("hr_agent.interview")
MAX_SAY_WORDS = 45
MIN_ANSWER_WORDS = 8  # a question counts as answered when the candidate said at least this much on it (or the model says so)
MAX_LEAD_IN_WORDS = 6  # "Thanks, understood." / "ধন্যবাদ, বুঝেছি।"

WARNING = "We have about one minute left."
CLOSING = "That is all the time we have. Thank you for your answers. A person from our HR team will review this interview and contact you about the next steps. Goodbye."
HUMAN = "Understood. I will note that you would like a person to follow up with you. Thank you for your time. Goodbye."
DID_NOT_CATCH = "Sorry, I did not catch that. Could you say it again?"  # only when the model could not be reached

# The same fixed lines in Bangla (numbers in Bangla digits, for the TTS).
# shortcut: drafted with the English lines, not yet checked by a Bangla-speaking HR person; have HR review them before real candidates.
LINES = {
    "en": {"warning": WARNING, "closing": CLOSING, "human": HUMAN, "did_not_catch": DID_NOT_CATCH, "question": "Question {n}."},
    "bn": {
        "warning": "আমাদের হাতে আর প্রায় এক মিনিট সময় আছে।",
        "closing": "আমাদের সময় শেষ। আপনার উত্তরগুলোর জন্য ধন্যবাদ। আমাদের এইচআর টিমের একজন এই ইন্টারভিউটি দেখবেন এবং পরে আপনার সঙ্গে যোগাযোগ করবেন। বিদায়।",
        "human": "বুঝেছি। আমি লিখে রাখছি যে আপনি একজন মানুষের সঙ্গে কথা বলতে চান। আপনার সময়ের জন্য ধন্যবাদ। বিদায়।",
        "did_not_catch": "দুঃখিত, আমি ঠিক শুনতে পাইনি। আরেকবার বলবেন কি?",
        "question": "প্রশ্ন {n}।",
    },
}
_BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


def intro(minutes: int, questions: int, lang: str = "en") -> str:
    if lang == "bn":
        return (f"হ্যালো, যোগ দেওয়ার জন্য ধন্যবাদ। আমি মেঘনা ডিজিটাল লিমিটেডের একজন এআই ইন্টারভিউয়ার। এই ইন্টারভিউ চলবে {minutes} মিনিট, এবং আমি আপনার অভিজ্ঞতা "
                f"নিয়ে প্রায় {questions}টি প্রশ্ন করব। আপনার উত্তরগুলো লেখায় রূপান্তর করে আমাদের এইচআর টিমের পর্যালোচনার জন্য রাখা হবে। আমি কোনো সিদ্ধান্ত নিই না। "
                "যেকোনো সময় একজন মানুষের সঙ্গে কথা বলতে চাইলে শুধু বলুন, মানুষ। আমরা কি শুরু করতে পারি?").translate(_BN_DIGITS)
    return (f"Hello, and thank you for joining. I am an AI interviewer for Meghna Digital Ltd. This interview lasts {minutes} minutes, and I will ask you about "
            f"{questions} questions about your experience. Your answers are turned into text and kept for our HR team to review. I do not make any hiring decision. "
            "If you would like to speak to a person instead, just say human at any time. Are you ready to begin?")


_BENGALI = re.compile(r"[\u0980-\u09FF]")
_LATIN = re.compile(r"[A-Za-z]")


def blocked_by(t: str, lang: str = "en") -> str | None:
    """Why a line the model wrote may not be spoken. Only rules that do not depend on vocabulary: what may be talked about is in the model's
    SPEAKING RULES (brain.py), which it checks its own draft against."""
    if len(t.split()) > MAX_SAY_WORDS:
        return "too_long"
    if t.count("?") > 1:
        return "two_questions"
    if re.search(r"https?:|@|\d", t):
        return "digit_or_link"
    if lang == "bn" and len(_BENGALI.findall(t)) <= len(_LATIN.findall(t)):
        return "wrong_language"  # mostly not Bangla: the model answered in English
    if lang == "en" and _BENGALI.search(t):
        return "wrong_language"
    return None


def safe_say(text: str | None, lang: str = "en") -> str | None:
    """The model's words if they are one or two short sentences in the interview's language, with at most one question, no digits and no links;
    otherwise None (and nothing is said; the rule is logged, never the words)."""
    if not text:
        return None
    t = unicodedata.normalize("NFC", " ".join(text.split()).strip().strip('"'))
    if not t:
        return None
    why = blocked_by(t, lang)
    if why == "two_questions":  # keep the first question only: one question at a time is the rule, not a reason for silence
        first = t[:t.index("?") + 1]
        if not blocked_by(first, lang):
            log.info("interviewer second question dropped")
            return first
    if why:
        log.info("interviewer line not spoken: %s", why)
        return None
    return t


@dataclass(frozen=True)
class Say:
    text: str
    question_id: str | None = None


@dataclass(frozen=True)
class End:
    reason: str  # finished | human_requested


class Flow:
    """Stages: ready -> question ... -> closing. The model picks what happens; this class decides whether it is allowed to and what is read out."""

    def __init__(self, questions: list[dict], minutes: int, lang: str = "en"):
        self.questions, self.total, self.lang = questions, minutes * 60, lang
        self.lines = LINES[lang]
        self.stage, self.i, self.replies, self.words = "ready", -1, 0, 0
        self.answers = 0

    def start(self) -> Say:
        return Say(intro(self.total // 60, len(self.questions), self.lang))

    def left(self, elapsed: float) -> float:
        return self.total - elapsed

    def _current(self) -> Say:
        q = self.questions[self.i]
        n = str(self.i + 1).translate(_BN_DIGITS) if self.lang == "bn" else self.i + 1
        return Say(f"{self.lines['question'].format(n=n)} {self._text(q)}", q["id"])

    def _text(self, q: dict) -> str:
        return q["text_bn"] if self.lang == "bn" else q["text"]

    def question_text(self) -> str:
        return self._text(self.questions[self.i]) if self.i >= 0 else ""

    def advance(self, elapsed: float) -> list:
        """Read out the next question, or close if there is none or too little time for one."""
        if self.i + 1 >= len(self.questions) or self.left(elapsed) < MIN_LEFT_FOR_QUESTION:
            self.stage = "closing"
            return [Say(self.lines["closing"]), End("finished")]
        self.i += 1
        self.stage, self.replies, self.words = "question", 0, 0
        return [self._current()]

    def apply(self, action: str, say: str | None, answered: bool, elapsed: float) -> list:
        """Turn the model's decision into what is said. `action` is listen | reply | repeat_question | next_question | end_interview."""
        if self.stage == "closing":
            return []
        spoken = safe_say(say, self.lang)
        qid = self.questions[self.i]["id"] if self.i >= 0 else None
        if action == "end_interview":
            self.stage = "closing"
            return [Say(self.lines["human"]), End("human_requested")]
        if action == "repeat_question":
            if self.stage == "ready":
                return [self.start()]
            self.replies += 1
            return self.advance(elapsed) if self.replies > MAX_REPLIES_PER_QUESTION else [self._current()]  # read out again word for word
        if action == "next_question":
            if (answered or self.words >= MIN_ANSWER_WORDS) and self.stage == "question":  # the model's flag is unreliable on its own
                self.answers += 1
            moved = self.advance(elapsed)
            lead_in = spoken if spoken and "?" not in spoken and len(spoken.split()) <= MAX_LEAD_IN_WORDS else None
            # a lead-in is a short acknowledgement, never a question of its own (a Bangla request like "... বলুন" has no "?"): the next question is ours
            return moved if not lead_in or any(isinstance(a, End) for a in moved) else [Say(lead_in, qid)] + moved  # no "let's move on" right before the goodbye
        if action == "reply":
            if self.replies >= MAX_REPLIES_PER_QUESTION:
                return self.advance(elapsed)  # enough back and forth: move on rather than loop
            if not spoken:
                return []
            self.replies += 1
            return [Say(spoken, qid)]
        return []  # listen

    def heard(self, text: str) -> None:
        """The candidate spoke: count their words on the current question (for whether it was answered)."""
        if self.stage == "question":
            self.words += len(text.split())

    def did_not_catch(self) -> list:
        """The model was slow or unusable: ask once for a repeat (counted, so a dead model cannot loop forever)."""
        if self.stage == "closing" or self.replies >= MAX_REPLIES_PER_QUESTION:
            return []
        self.replies += 1
        return [Say(self.lines["did_not_catch"])]
