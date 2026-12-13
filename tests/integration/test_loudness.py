import math
import wave
from array import array

import pytest

from zap_radio.audio.tools import MediaToolError
from zap_radio.library.normalization import NormalizationSettings, Normalizer
from zap_radio.library.sources import fingerprint, inspect_source


def synthesize(path, amplitude, *, peaks=False):
    rate = 44100
    data = array("h")
    for frame in range(rate * 4):
        value = amplitude * math.sin(2 * math.pi * 997 * frame / rate)
        if peaks and frame % 7013 == 0:
            value = 32000
        data.append(round(value))
    with wave.open(str(path), "wb") as stream:
        stream.setparams((1, 2, rate, 0, "NONE", "not compressed"))
        stream.writeframes(data.tobytes())


@pytest.mark.parametrize("amplitude", [280, 18000])
def test_real_quiet_and_loud_pcm_meet_final_measurements(media_tools, tmp_path, amplitude):
    source_path = tmp_path / "source.wav"
    synthesize(source_path, amplitude)
    source = inspect_source(source_path, media_tools)
    settings = NormalizationSettings()
    normalizer = Normalizer(media_tools, lambda: False)
    output = tmp_path / "render.wav"
    result = normalizer.render(source, output, settings)
    assert result == normalizer.measure(output, settings)
    assert result.integrated == pytest.approx(-18, abs=1)
    assert result.true_peak <= -2
    assert result.range_lu >= 0
    assert fingerprint(source_path) == source.digest
    with wave.open(str(output), "rb") as stream:
        assert stream.getframerate() == 48000
        assert stream.getnchannels() == 2


def test_real_peaky_pcm_passes_or_is_explicitly_rejected(media_tools, tmp_path):
    path = tmp_path / "peaky.wav"
    synthesize(path, 800, peaks=True)
    source = inspect_source(path, media_tools)
    try:
        metrics = Normalizer(media_tools, lambda: False).render(
            source, tmp_path / "candidate.wav", NormalizationSettings()
        )
    except MediaToolError as error:
        assert error.code == "outside_tolerance"
    else:
        assert metrics.true_peak <= -2
        assert metrics.integrated == pytest.approx(-18, abs=1)


def test_real_silence_is_rejected(media_tools, tmp_path):
    path = tmp_path / "silent.wav"
    synthesize(path, 0)
    source = inspect_source(path, media_tools)
    output = tmp_path / "candidate.wav"
    with pytest.raises(MediaToolError, match="invalid_loudness"):
        Normalizer(media_tools, lambda: False).render(source, output, NormalizationSettings())
    assert not output.exists()


def test_original_level_preparation_skips_correction_and_preserves_input_level(
    media_tools, tmp_path
):
    source_path = tmp_path / "quiet.wav"
    synthesize(source_path, 2000)
    source = inspect_source(source_path, media_tools)
    settings = NormalizationSettings(enabled=False)
    filters = []

    class TracingRunner:
        def run(self, tool, args, *, timeout):
            filters.append(args[args.index("-af") + 1])
            return media_tools.run(tool, args, timeout=timeout)

    renderer = Normalizer(TracingRunner(), lambda: False)
    result = renderer.render(source, tmp_path / "original.wav", settings)
    assert len(filters) == 2 and "loudnorm" not in filters[0] and "loudnorm" in filters[1]
    original = Normalizer(media_tools, lambda: False).measure(source_path, settings)
    assert result.integrated == pytest.approx(original.integrated, abs=0.1)
    assert abs(result.integrated - settings.target_lufs) > 1
    assert fingerprint(source_path) == source.digest


def test_original_level_preparation_still_rejects_excessive_true_peak(media_tools, tmp_path):
    source_path = tmp_path / "loud.wav"
    synthesize(source_path, 32000)
    source = inspect_source(source_path, media_tools)
    settings = NormalizationSettings(maximum_dbtp=-6, enabled=False)
    normalizer = Normalizer(media_tools, lambda: False)
    with pytest.raises(MediaToolError, match="outside_tolerance"):
        normalizer.render(source, tmp_path / "too-loud.wav", settings)
