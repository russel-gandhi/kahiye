from kahiye import policy
from kahiye.conversation import Conversation, clock
from kahiye.intake import Intake, apply_update
from kahiye.policy import Intervention, Policy

# --- conversation ---------------------------------------------------------------------------


def make_conversation() -> Conversation:
    c = Conversation(started_at=0.0)
    c.add(
        speaker_id="d", speaker_name="Dr Rao", role="doctor", lang="en", text="When did the pain start?", at=5
    )
    t = c.add(speaker_id="p", speaker_name="Sunita", role="patient", lang="bho", text="तीन दिन से", at=9)
    t.translations["en"] = "For three days"
    return c


def test_turn_ids_are_sequential_and_original_is_kept():
    c = make_conversation()
    assert [t.id for t in c.turns] == ["L1", "L2"]
    assert c.get("L2").original == "तीन दिन से"
    assert c.get("L2").english == "For three days"
    assert c.get("L1").english == "When did the pain start?"


def test_llm_view_shows_english_and_original():
    view = make_conversation().render_for_llm()
    assert "[L2 00:09 Patient Sunita | spoke bho] For three days  (original: तीन दिन से)" in view
    assert "(original:" not in view.splitlines()[0]  # English speakers have no original suffix


def test_clock_formats_minutes():
    assert clock(65.7) == "01:05"


# --- intake ---------------------------------------------------------------------------------


def test_value_without_real_evidence_is_rejected():
    intake = Intake()
    changed = apply_update(intake, {"duration": {"value": "3 days", "evidence": ["L99"]}}, {"L1", "L2"})
    assert changed == []
    assert not intake.items["duration"].filled


def test_value_with_evidence_fills_the_field():
    intake = Intake()
    apply_update(intake, {"duration": {"value": "3 days", "evidence": ["L2"]}}, {"L1", "L2"})
    assert intake.items["duration"].value == "3 days"
    assert "duration" not in intake.not_yet_asked()


def test_filled_field_only_changes_with_a_later_turn():
    intake = Intake()
    ids = {"L1", "L2", "L3"}
    apply_update(intake, {"duration": {"value": "3 days", "evidence": ["L2"]}}, ids)
    apply_update(intake, {"duration": {"value": "2 days", "evidence": ["L1"]}}, ids)  # older: ignored
    assert intake.items["duration"].value == "3 days"
    apply_update(intake, {"duration": {"value": "4 days", "evidence": ["L3"]}}, ids)  # correction
    assert intake.items["duration"].value == "4 days"


def test_garbage_update_changes_nothing():
    intake = Intake()
    bad_updates = [
        None,
        "text",
        [],
        {"unknown_field": {"value": "x", "evidence": ["L1"]}},
        {"duration": "3 days"},
    ]
    for bad in bad_updates:
        assert apply_update(intake, bad, {"L1"}) == []
    assert intake.not_yet_asked() == ["chief_complaint", "duration", "current_medicines", "allergies"]


# --- policy ---------------------------------------------------------------------------------


def test_wake_word_in_several_scripts():
    assert policy.addresses_kahiye("Kahiye, what did she say?")
    assert policy.addresses_kahiye("कहिए, बुखार के बारे में क्या कहा?")
    assert not policy.addresses_kahiye("Please tell me more")


def test_closing_phrases():
    assert policy.sounds_like_closing("Okay, take care")
    assert policy.sounds_like_closing("theek hai, dawa le lena")
    assert not policy.sounds_like_closing("Does it hurt when you climb stairs?")


def iv(kind, at=0.0, about=None):
    return Intervention(kind=kind, to_speaker="d", message_en="...", created_at=at, about=about)


def test_waits_for_silence():
    p = Policy()
    p.propose(iv("missing", about="current_medicines"))
    assert p.next(now=10, someone_speaking=True, last_speech_end=None) is None
    assert p.next(now=10, someone_speaking=False, last_speech_end=9.5) is None  # only 0.5 s quiet
    assert p.next(now=10, someone_speaking=False, last_speech_end=8.0).kind == "missing"


def test_cooldown_blocks_unsolicited_but_not_addressed():
    p = Policy()
    p.propose(iv("reask", at=0))
    assert p.next(now=2, someone_speaking=False, last_speech_end=0) is not None
    p.propose(iv("reask", at=5, about="L3"))
    assert p.next(now=10, someone_speaking=False, last_speech_end=5) is None  # cooling down
    p.propose(iv("addressed", at=10))
    assert p.next(now=12, someone_speaking=False, last_speech_end=10).kind == "addressed"


def test_addressed_goes_first():
    p = Policy()
    p.propose(iv("reask", at=0, about="L1"))
    p.propose(iv("addressed", at=1))
    assert p.next(now=5, someone_speaking=False, last_speech_end=2).kind == "addressed"


def test_stale_items_expire():
    p = Policy()
    p.propose(iv("reask", at=0, about="L1"))
    assert p.next(now=60, someone_speaking=False, last_speech_end=50) is None


def test_never_reminds_twice_about_the_same_item():
    p = Policy()
    p.propose(iv("missing", at=0, about="allergies"))
    assert p.next(now=3, someone_speaking=False, last_speech_end=0) is not None
    p.propose(iv("missing", at=100, about="allergies"))
    assert p.pending == []
