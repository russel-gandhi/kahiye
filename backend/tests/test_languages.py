import pytest

from kahiye import routing
from kahiye.languages import Language, Registry, UnsupportedLanguage, registry


def test_registry_has_the_six_launch_languages():
    codes = {lang.code for lang in registry().all()}
    assert codes == {"hi", "en", "kn", "gu", "mr", "bho"}


def test_bhojpuri_is_experimental_and_on_bhashini():
    bho = registry().get("bho")
    assert bho.status == "experimental"
    assert bho.provider("stt") == "bhashini"
    assert bho.code_for("bhashini") == "bho"


def test_sarvam_codes_use_region_suffix():
    assert registry().get("kn").code_for("sarvam") == "kn-IN"


def test_bhojpuri_has_no_sarvam_code():
    with pytest.raises(UnsupportedLanguage):
        registry().get("bho").code_for("sarvam")


def test_detected_provider_code_maps_back():
    assert registry().from_provider_code("sarvam", "GU-in").code == "gu"
    assert registry().from_provider_code("sarvam", "ta-IN") is None


def test_unknown_language_raises():
    with pytest.raises(UnsupportedLanguage):
        registry().get("xx")


def test_registry_rejects_a_provider_without_a_code():
    broken = Language(
        code="zz",
        name="Z",
        native="Z",
        status="stable",
        stt="sarvam",
        translate="sarvam",
        tts="sarvam",
        mayura=False,
        codes={"bhashini": "zz"},
    )
    with pytest.raises(UnsupportedLanguage):
        Registry([broken])


@pytest.mark.parametrize(
    ("src", "dst", "engine"),
    [
        ("hi", "hi", "none"),
        ("hi", "en", "mayura"),
        ("en", "kn", "mayura"),
        ("kn", "gu", "sarvam-translate"),
        ("mr", "hi", "sarvam-translate"),
        ("bho", "en", "bhashini"),
        ("hi", "bho", "bhashini"),
    ],
)
def test_translation_routing(src, dst, engine):
    r = registry()
    assert routing.pick(r.get(src), r.get(dst)).engine == engine


def test_bhojpuri_voice_falls_back_to_hindi_without_bhashini():
    r = registry()
    assert routing.tts_language(r.get("bho"), r, bhashini_ready=False).code == "hi"
    assert routing.tts_language(r.get("bho"), r, bhashini_ready=True).code == "bho"
    assert routing.tts_language(r.get("kn"), r, bhashini_ready=False).code == "kn"
