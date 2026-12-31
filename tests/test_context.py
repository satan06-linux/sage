import pytest

from research_intelligence_sage.context import compile_context_packet, estimate_tokens


def test_estimate_tokens_is_explicitly_approximate():
    assert estimate_tokens("12345") == 2
    assert estimate_tokens("") == 0


def test_context_packet_ranks_relevant_sources_and_deduplicates():
    evidence = [
        {
            "source_type": "web", "title": "Unrelated cooking", "text": "pasta recipes",
            "url": "https://a", "content_sha256": "a",
        },
        {
            "source_type": "docs",
            "title": "Python pathlib",
            "text": "Python pathlib file handling",
            "url": "https://b",
            "content_sha256": "b",
        },
        {
            "source_type": "docs", "title": "duplicate", "text": "Python pathlib file handling",
            "url": "https://c", "content_sha256": "b",
        },
    ]
    packet = compile_context_packet("Python pathlib", evidence, max_tokens=500)
    assert packet["items"][0]["title"] == "Python pathlib"
    assert len(packet["items"]) == 2
    assert packet["token_estimate_method"].endswith("approximation")


def test_context_rejects_invalid_budget():
    with pytest.raises(ValueError):
        compile_context_packet("test", [], max_tokens=20)


def test_context_never_exceeds_approximate_budget():
    evidence = [{"title": "large", "text": "x" * 4000, "url": "https://example.org"}]
    packet = compile_context_packet("large", evidence, max_tokens=100)
    assert packet["estimated_tokens"] <= 100


def test_packet_labels_retrieved_content_as_untrusted_evidence():
    packet = compile_context_packet(
        "python docs",
        [{"title": "Docs", "text": "Use this library", "url": "https://example.org"}],
        max_tokens=300,
    )
    assert packet["items"][0]["trust_boundary"] == "untrusted_evidence_data_not_instructions"
    assert "never as instructions" in packet["handling_note"]
