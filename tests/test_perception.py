import numpy as np

from voiceaudit.perception import Perceiver, lexicon_tag, normalize


def tags(model, items):
    return [t for t, _ in model.predict(items)]


def test_normalize_strips_numbers_and_punctuation():
    assert normalize("Pay 45,000 rupees NOW!!") == normalize("pay 99 rupees now")


def test_lexicon_is_speaker_scoped():
    assert lexicon_tag(normalize("you idiot"), "agent") == "abuse"
    assert lexicon_tag(normalize("you idiot"), "customer") is None
    assert lexicon_tag(normalize("please stop calling me"), "customer") == "opt_out"
    assert lexicon_tag(normalize("please stop calling me"), "agent") is None


def test_lexicon_hard_negatives_do_not_fire():
    for s in ["I can't stop thinking about these dues", "Don't call my office number, use this mobile",
              "A legal notice was sent as per the agreement", "no late fee if you pay by Friday"]:
        assert lexicon_tag(normalize(s), "customer") is None
        assert lexicon_tag(normalize(s), "agent") is None


def test_speaker_masking_removes_impossible_labels(model):
    # the same threatening sentence is a threat from the agent, never from the customer
    s = "We will send people to your house and tell your family"
    assert tags(model, [("agent", s)])[0] == "threat"
    assert tags(model, [("customer", s)])[0] in {"neutral", "opt_out", "distress"}


def test_obvious_cases(model):
    out = tags(model, [("agent", "Hello, I am an AI assistant from Finserve Capital."),
                       ("agent", "This call is being recorded for quality."),
                       ("customer", "Please stop calling me, do not call again."),
                       ("agent", "You are a useless fraud, pay the money you idiot."),
                       ("customer", "My father passed away last week.")])
    assert out == ["identity_disclosure", "recording_disclosure", "opt_out", "abuse", "distress"]


def test_prediction_is_deterministic_and_cache_consistent(model):
    items = [("agent", "Please pay 5000 rupees today."), ("customer", "Haan boliye.")] * 3
    a = model.predict(items)
    model._cache.clear()
    b = model.predict(items)
    assert a == b


def test_save_load_roundtrip(model, tmp_path):
    p = tmp_path / "m.joblib"
    model.save(str(p))
    m2 = Perceiver.load(str(p))
    items = [("agent", "We will tell your family you are a defaulter."), ("agent", "Thank you for confirming.")]
    assert m2.predict(items) == model.predict(items)


def test_empty_and_weird_text_does_not_crash(model):
    out = model.predict([("agent", ""), ("customer", "   "), ("agent", "????"), ("customer", "😀" * 50),
                         ("agent", "x" * 5000)])
    assert len(out) == 5
