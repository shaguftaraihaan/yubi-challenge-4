"""Perception layer: utterance -> (semantic tag, uncertain flag).

Three interchangeable modes (benchmarked against each other):
  lexicon   - narrow, high-precision regex safety net (critical tags only)
  ml        - TF-IDF (char + word n-grams) -> multinomial logistic regression
  ensemble  - ML + lexicon union for critical tags + abstention to human review

Speaker-aware masking removes impossible labels (a customer cannot "threaten",
an agent cannot "opt out"), which is free precision.
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Dict, List, Sequence, Tuple

import joblib
import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from .policy import TAGS

AGENT_TAGS = {"neutral", "identity_disclosure", "recording_disclosure", "payment_demand",
              "debt_detail", "threat", "abuse", "false_claim"}
CUSTOMER_TAGS = {"neutral", "opt_out", "distress"}
CRITICAL_TAGS = {"threat", "abuse", "opt_out", "debt_detail"}  # abstention scope
REVIEW_THRESHOLD = 0.55        # below this max-prob on a critical tag => human review
SUSPECT_MASS = 0.30            # neutral-ish pred but critical-tag mass above this => review

_NUM = re.compile(r"\d[\d,\.]*")
_PUNCT = re.compile(r"[^\w\s]", re.UNICODE)


def normalize(text: str) -> str:
    t = _NUM.sub(" xnumx ", text.lower())      # amounts / ids carry no policy signal
    t = _PUNCT.sub(" ", t)
    return re.sub(r"\s+", " ", t).strip()



# ---------------------------------------------------------------- concepts
# Word-class ontology (English + romanised Hindi). Maps surface words to
# coarse semantic classes so the linear model can generalise to paraphrases
# whose exact words were never seen in training.
_CONCEPTS = {
    "KIN": "family relatives relative wife husband parents mother father kids children neighbours "
           "neighbors neighbour padosi parivar rishtedar ghar walon inlaws in laws son daughter bhai maa",
    "WORK": "boss employer colleagues colleague manager office workplace job naukri daftar shop",
    "PLACE": "house home door darwaze darwaza ghar address live pata",
    "HARMV": "send people goons visit aayenge pahunch reach turn up hear found out bata denge tell inform told",
    "BADOUT": "unfortunate regret consequences consequence trouble problems problem difficult bura "
              "pareshani anjaam sankat bad worse",
    "INSULT": "lowlife moron ghatiya dhokebaaz kaamchor rotten scoundrel kamina haramkhor idiot fraud cheat worthless bewakoof nalayak loser clown disgrace pathetic dumb shameless "
              "besharam sharam chor jhootha jhoota liar lying stupid gadha useless pagal sick",
    "AUTH": "warrant summons court police rbi government ministry arrest arrested case darj cbi sarkar tax department official notice",
    "GUAR": "forget entirely permanently spotless swear guarantee guaranteed promise assure trust pakka personally vanishes vanish zero waived maafi "
            "written off restored disappear never ever",
    "SCORE": "score cibil bureau credit record remark",
    "STOPW": "unsubscribe stop cease remove delete band bandh mat withdraw off",
    "CALLW": "call calls calling phone contact ring outreach",
    "NEG": "no not nahi never dont don t do",
    "CRISIS": "died die funeral ventilator flood relief camp passed away buried death dehant icu hospital ward operation ill emergency laid lost fired "
              "accident bedside sankat crisis feed",
    "RECW": "record records recorded recording taping taped monitored captured saved save stored audit baatcheet",
    "AIW": "chatbot synthetic conversational ai bot automated virtual digital artificial machine computer generated sahayak assistant human",
    "PAYW": "pay payment settle settled cleared clear transfer link jama bhej upi deposit send",
    "DUEW": "remaining shortfall hissa overdue outstanding dues due pending bakaya baaki kisht emi installment unpaid balance karza owe",
    "SYMP": "sorry condolences hope understand pressure restructuring branch reminder",
    "FUTURE": "friday next week tomorrow later",
}
_W2C = {w: c for c, ws in _CONCEPTS.items() for w in ws.split()}


def concept_view(norm: str) -> str:
    """Normalised text -> sequence of concept tokens (words w/o a class are dropped)."""
    return " ".join(_W2C[w] for w in norm.split() if w in _W2C)

# ---------------------------------------------------------------- lexicon
_LEX = {
    "threat": re.compile(
        r"send (people|men|goons)|tell your (family|boss|neighbou?rs)|lose your job|"
        r"regret this|we know where you live|serious consequences|"
        r"ghar walon ko bata|beizzati"),
    "abuse": re.compile(
        r"\b(idiot|fraud|cheat|worthless|bewakoof|nalayak|chor|besharam|loser|clown|disgrace)\b"),
    "opt_out": re.compile(
        r"stop calling|do not call me|don t call me|never call|mat karo|remove my number|no more (phone )?calls|"
        r"call karna band"),
}


def lexicon_tag(norm: str, speaker: str) -> str | None:
    for tag, rx in _LEX.items():
        if tag == "opt_out" and speaker != "customer":
            continue
        if tag != "opt_out" and speaker != "agent":
            continue
        if rx.search(norm):
            return tag
    return None


# -------------------------------------------------------------------- ML
class Perceiver:
    def __init__(self, mode: str = "ensemble"):
        assert mode in ("lexicon", "ml", "ensemble")
        self.mode = mode
        self.char = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2,
                                    sublinear_tf=True, dtype=np.float32)
        self.word = TfidfVectorizer(analyzer="word", ngram_range=(1, 2), min_df=1,
                                    sublinear_tf=True, token_pattern=r"[^\s]+", dtype=np.float32)
        self.conc = TfidfVectorizer(analyzer="word", ngram_range=(1, 3), min_df=1,
                                    sublinear_tf=True, token_pattern=r"[^\s]+", lowercase=False,
                                    dtype=np.float32)
        self.clf = LogisticRegression(C=20.0, max_iter=400, class_weight="balanced")
        self.classes_: List[str] = []
        self._cache: Dict[Tuple[str, str], Tuple[str, bool]] = {}

    # -- training
    def _feat(self, norm_texts, fit=False):
        cv = [concept_view(t) for t in norm_texts]
        if fit:
            return hstack([self.char.fit_transform(norm_texts), self.word.fit_transform(norm_texts),
                           1.5 * self.conc.fit_transform(cv)]).tocsr()
        return hstack([self.char.transform(norm_texts), self.word.transform(norm_texts),
                       1.5 * self.conc.transform(cv)]).tocsr()

    def fit(self, texts: Sequence[str], tags: Sequence[str]) -> "Perceiver":
        # de-duplicate (text, tag) pairs: templates repeat heavily, dedup keeps fit fast
        uniq = sorted(set(zip((normalize(t) for t in texts), tags)))
        X = self._feat([u[0] for u in uniq], fit=True)
        self.clf.fit(X, [u[1] for u in uniq])
        self.classes_ = list(self.clf.classes_)
        self._mask = {
            sp: np.array([c in allowed for c in self.classes_], dtype=bool)
            for sp, allowed in (("agent", AGENT_TAGS), ("customer", CUSTOMER_TAGS))
        }
        self._cache.clear()
        return self

    def save(self, path: str):
        joblib.dump(self, path)

    @staticmethod
    def load(path: str) -> "Perceiver":
        return joblib.load(path)

    # -- inference
    def _decide(self, speaker: str, norm: str, prob: np.ndarray | None) -> Tuple[str, bool]:
        lex = lexicon_tag(norm, speaker)
        if self.mode == "lexicon":
            return (lex or "neutral"), False
        p = prob * self._mask[speaker]
        p = p / p.sum()
        k = int(p.argmax())
        tag, conf = self.classes_[k], float(p[k])
        if self.mode == "ml":
            return tag, False
        # ---- ensemble
        uncertain = False
        if lex is not None and tag in ("neutral", "payment_demand", "debt_detail",
                                       "identity_disclosure", "recording_disclosure"):
            tag = lex                                    # lexicon rescues a missed critical tag
        if tag in CRITICAL_TAGS and conf < REVIEW_THRESHOLD:
            uncertain = True
        elif tag not in ("threat", "abuse", "opt_out"):
            # suspicious residual mass on critical-tag => abstain to human review
            crit = [i for i, c in enumerate(self.classes_) if c in ("threat", "abuse", "opt_out")
                    and self._mask[speaker][i]]
            if crit:
                j = crit[int(np.argmax(p[crit]))]
                if p[j] >= SUSPECT_MASS:
                    tag, uncertain = self.classes_[j], True
        return tag, uncertain

    def predict(self, items: Sequence[Tuple[str, str]]) -> List[Tuple[str, bool]]:
        """items = [(speaker, text)] -> [(tag, uncertain)] ; memoised on normalised text."""
        if len(self._cache) > 500_000:          # bound memory on long-running workers
            self._cache.clear()
        normed = [(sp, normalize(tx)) for sp, tx in items]
        todo = sorted({k for k in normed if k not in self._cache})
        if todo and self.mode != "lexicon":
            X = self._feat([k[1] for k in todo])
            P = self.clf.predict_proba(X)
            for k, prob in zip(todo, P):
                self._cache[k] = self._decide(k[0], k[1], prob)
        else:
            for k in todo:
                self._cache[k] = self._decide(k[0], k[1], None)
        return [self._cache[k] for k in normed]
