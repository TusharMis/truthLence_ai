"""
TruthLens AI - Tests for Gemini LLM Client & JSON Parser
========================================================
"""

import pytest
from unittest.mock import MagicMock, patch
from core.llm import GeminiClient


def test_client_init_unconfigured():
    client = GeminiClient(api_key="")
    assert client._client is None
    with pytest.raises(ValueError, match="Gemini client is not initialized"):
        client.generate_text("Hello")


def test_client_generate_text_mocked():
    client = GeminiClient(api_key="AIzaSyMockKeyForTesting123456")
    mock_sdk = MagicMock()
    mock_response = MagicMock()
    mock_response.text = "Mocked output from Gemini"
    mock_sdk.models.generate_content.return_value = mock_response
    client._client = mock_sdk

    result = client.generate_text("Test prompt", system_instruction="Be concise")
    assert result == "Mocked output from Gemini"
    mock_sdk.models.generate_content.assert_called_once()


def test_client_generate_json_clean_json():
    client = GeminiClient(api_key="AIzaSyMockKeyForTesting123456")
    client.generate_text = MagicMock(return_value='{"key": "value", "numbers": [1, 2, 3]}')
    
    parsed = client.generate_json("Prompt")
    assert isinstance(parsed, dict)
    assert parsed["key"] == "value"
    assert parsed["numbers"] == [1, 2, 3]


def test_client_generate_json_strips_markdown_fences():
    client = GeminiClient(api_key="AIzaSyMockKeyForTesting123456")
    markdown_wrapped = """```json
    {
        "status": "success",
        "verdict": "VERIFIED TRUE"
    }
    ```"""
    client.generate_text = MagicMock(return_value=markdown_wrapped)

    parsed = client.generate_json("Prompt")
    assert parsed["status"] == "success"
    assert parsed["verdict"] == "VERIFIED TRUE"


def test_client_generate_json_embedded_in_text():
    client = GeminiClient(api_key="AIzaSyMockKeyForTesting123456")
    surrounded = 'Here is the analysis:\n{"confidence": 0.95, "verdict": "MOSTLY TRUE"}\nHope this helps!'
    client.generate_text = MagicMock(return_value=surrounded)

    parsed = client.generate_json("Prompt")
    assert parsed["confidence"] == 0.95
    assert parsed["verdict"] == "MOSTLY TRUE"


def test_client_generate_json_invalid_raises_value_error():
    client = GeminiClient(api_key="AIzaSyMockKeyForTesting123456")
    client.generate_text = MagicMock(return_value="This is plain text with no JSON brackets.")

    with pytest.raises(ValueError, match="Failed to parse structured JSON"):
        client.generate_json("Prompt")


def test_model_fallback_on_404():
    client = GeminiClient(api_key="AIzaSyMockKeyForTesting123456", model_name="gemini-3.1-flash-lite")
    mock_sdk = MagicMock()
    
    # First call raises 404, second call succeeds
    error_404 = Exception("404 Model NOT_FOUND")
    mock_resp = MagicMock()
    mock_resp.text = "Fallback model succeeded"
    
    mock_sdk.models.generate_content.side_effect = [error_404, mock_resp]
    client._client = mock_sdk

    result = client.generate_text("Prompt")
    assert result == "Fallback model succeeded"
    assert mock_sdk.models.generate_content.call_count == 2


def test_analyze_image_and_extract_claims():
    from PIL import Image
    client = GeminiClient(api_key="AIzaSyMockKeyForTesting123456")
    mock_sdk = MagicMock()
    mock_resp = MagicMock()
    mock_resp.text = "NASA discovered liquid water on Mars."
    mock_sdk.models.generate_content.return_value = mock_resp
    client._client = mock_sdk

    dummy_img = Image.new("RGB", (50, 50), color="blue")
    extracted_claim = client.extract_claim_from_image(dummy_img, optional_context="Check headline")
    assert extracted_claim == "NASA discovered liquid water on Mars."
    mock_sdk.models.generate_content.assert_called_once()


def test_extract_claim_from_url_content():
    client = GeminiClient(api_key="AIzaSyMockKeyForTesting123456")
    client.generate_text = MagicMock(return_value="Eating carrots prevents vitamin A deficiency.")

    claim = client.extract_claim_from_url_content(
        url="https://health.example.com/carrots",
        content="Article content discussing beta carotene and ocular health."
    )
    assert claim == "Eating carrots prevents vitamin A deficiency."
    client.generate_text.assert_called_once()
