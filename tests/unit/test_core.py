"""Unit tests for the core module of SlideDeck AI."""

import json
import os
from pathlib import Path
from unittest import mock
from unittest.mock import patch

import pytest

# Apply BertTokenizer patch before importing anything that might use it
from .test_utils import (
    MockStreamResponse,
    get_mock_llm,
    get_mock_llm_response,
    patch_bert_tokenizer,
)

with patch('transformers.BertTokenizer', patch_bert_tokenizer()):
    from slidedeckai.core import (
        JSON_INPUT_MESSAGE,
        SlideDeckAI,
        _process_llm_chunk,
        _stream_llm_response,
    )

from slidedeckai.global_config import GlobalConfig

VALID_SLIDE = {'heading': 'A slide', 'bullet_points': ['A point']}


@pytest.fixture
def mock_env():
    """Set environment variables for testing."""
    with mock.patch.dict(os.environ, {'RUN_IN_OFFLINE_MODE': 'False'}):
        yield


@pytest.fixture
def mock_temp_file():
    """Mock temporary file creation."""
    with mock.patch('slidedeckai.core.tempfile.NamedTemporaryFile') as mock_temp:
        mock_temp.return_value.name = 'temp.pptx'
        yield mock_temp


@pytest.fixture
def slide_deck_ai():
    """Fixture to create a SlideDeckAI instance."""
    return SlideDeckAI(model='[or]openai/gpt-3.5-turbo', topic='Test Topic', api_key='dummy-key')


def test_process_llm_chunk_string():
    """Test processing string chunk."""
    chunk = 'test chunk'
    assert _process_llm_chunk(chunk) == 'test chunk'


def test_process_llm_chunk_object():
    """Test processing object chunk with content."""
    chunk = MockStreamResponse('test content')
    assert _process_llm_chunk(chunk) == 'test content'


@mock.patch('slidedeckai.core.llm_helper')
def test_stream_llm_response(mock_llm_helper):
    """Test streaming LLM response."""
    mock_llm = get_mock_llm()
    response = _stream_llm_response(mock_llm, 'test prompt')
    assert response == get_mock_llm_response()


@mock.patch('slidedeckai.core.llm_helper')
def test_stream_llm_response_with_callback(mock_llm_helper):
    """Test streaming LLM response with progress callback."""
    mock_llm = get_mock_llm()
    progress_values = []

    def progress_callback(value):
        progress_values.append(value)

    response = _stream_llm_response(mock_llm, 'test prompt', progress_callback)
    assert response == get_mock_llm_response()
    assert len(progress_values) > 0


def test_slide_deck_ai_init_invalid_model():
    """Test SlideDeckAI initialization with invalid model."""
    with pytest.raises(ValueError) as exc_info:
        SlideDeckAI(model='clearly-invalid-model-name', topic='test')
    assert 'Invalid model name' in str(exc_info.value)


def test_slide_deck_ai_init_valid(slide_deck_ai):
    """Test SlideDeckAI initialization with valid parameters."""
    assert slide_deck_ai.model == '[or]openai/gpt-3.5-turbo'
    assert slide_deck_ai.topic == 'Test Topic'
    assert slide_deck_ai.template_idx == 0


@mock.patch.dict(
    'slidedeckai.core.GlobalConfig.VALID_MODELS',
    {
        '[or]openai/gpt-3.5-turbo': ('openai', 'gpt-3.5-turbo'),
        'new-valid-model': ('openai', 'gpt-test'),
    },
)
def test_set_model_valid_updates_model(slide_deck_ai) -> None:
    """Test that set_model updates the model name and keeps api_key when
    no new api_key is provided.

    This test patches GlobalConfig.VALID_MODELS to a small controlled set so
    model validation is deterministic.
    """
    original_api_key = slide_deck_ai.api_key

    slide_deck_ai.set_model('new-valid-model')

    assert slide_deck_ai.model == 'new-valid-model'
    assert slide_deck_ai.api_key == original_api_key


@mock.patch.dict(
    'slidedeckai.core.GlobalConfig.VALID_MODELS',
    {
        '[or]openai/gpt-3.5-turbo': ('openai', 'gpt-3.5-turbo'),
        'new-valid-model': ('openai', 'gpt-test'),
    },
)
def test_set_model_valid_updates_api_key(slide_deck_ai) -> None:
    """Test that set_model updates both the model name and the api_key when
    an api_key is provided explicitly.
    """
    slide_deck_ai.set_model('new-valid-model', api_key='new-key')

    assert slide_deck_ai.model == 'new-valid-model'
    assert slide_deck_ai.api_key == 'new-key'


def test_set_model_invalid_raises(slide_deck_ai) -> None:
    """Test that set_model raises ValueError for an invalid model name."""
    with pytest.raises(ValueError) as exc_info:
        slide_deck_ai.set_model('clearly-invalid-model-name')
    assert 'Invalid model name' in str(exc_info.value)


@mock.patch('slidedeckai.core.llm_helper.get_provider_model')
@mock.patch('slidedeckai.core.llm_helper.get_litellm_llm')
def test_generate_slide_deck(mock_get_llm, mock_get_provider, mock_temp_file, slide_deck_ai):
    """Test generating a slide deck."""
    # Setup mocks
    mock_get_provider.return_value = ('openai', 'gpt-3.5-turbo')
    mock_get_llm.return_value = get_mock_llm()

    result = slide_deck_ai.generate()
    assert isinstance(result, Path)
    assert str(result).endswith('.pptx')


@mock.patch('slidedeckai.core.llm_helper.get_provider_model')
@mock.patch('slidedeckai.core.llm_helper.get_litellm_llm')
def test_slide_deck(mock_get_llm, mock_get_provider, mock_temp_file, slide_deck_ai):
    """Test revising a slide deck."""
    # Setup mocks
    mock_get_provider.return_value = ('openai', 'gpt-3.5-turbo')
    mock_get_llm.return_value = get_mock_llm()

    # First generate initial deck
    slide_deck_ai.generate()

    # Then test revision
    result = slide_deck_ai.revise('Make it better')
    assert isinstance(result, Path)
    assert str(result).endswith('.pptx')


def test_revise_without_generate(slide_deck_ai):
    """Test revising without generating first."""
    with pytest.raises(ValueError) as exc_info:
        slide_deck_ai.revise('Make it better')
    assert 'You must generate a slide deck before you can revise it' in str(exc_info.value)


@mock.patch('slidedeckai.core.llm_helper.get_provider_model')
@mock.patch('slidedeckai.core.llm_helper.get_litellm_llm')
def test_revise_with_new_template(mock_get_llm, mock_get_provider, mock_temp_file, slide_deck_ai):
    """Test revising with a new template index."""
    # Setup mocks
    mock_get_provider.return_value = ('openai', 'gpt-4.1')
    mock_get_llm.return_value = get_mock_llm()

    # First generate initial deck
    slide_deck_ai.generate()

    # Test valid template index
    result = slide_deck_ai.revise('Make it better', template_idx=2)
    assert isinstance(result, Path)
    assert str(result).endswith('.pptx')
    assert slide_deck_ai.template_idx == 2


def test_set_template(slide_deck_ai):
    """Test setting template index."""
    slide_deck_ai.set_template(1)
    assert slide_deck_ai.template_idx == 1
    # Test invalid index
    slide_deck_ai.set_template(999)
    assert slide_deck_ai.template_idx == 0


def test_reset(slide_deck_ai):
    """Test resetting the slide deck state."""
    slide_deck_ai.template_idx = 1
    slide_deck_ai.last_response = 'test'
    slide_deck_ai.reset()
    assert slide_deck_ai.template_idx == 0
    assert slide_deck_ai.last_response is None
    assert len(slide_deck_ai.chat_history.messages) == 0


@pytest.mark.parametrize(
    'is_refinement, placeholders',
    [
        (False, {'question': 'Q', 'additional_info': 'A'}),
        (True, {'instructions': 'I', 'previous_content': 'P', 'additional_info': 'A'}),
    ],
)
def test_get_prompt_templates(slide_deck_ai, is_refinement, placeholders):
    """The system prompt has the instructions and schema; the user template has the task."""
    system_prompt, user_template = slide_deck_ai._get_prompt_templates(is_refinement)

    # The system prompt is sent as is, so it must not contain escaped braces or placeholders
    assert system_prompt.startswith('You are an expert in creating PowerPoint slide decks.')
    assert '"slides": [' in system_prompt
    assert '{{' not in system_prompt
    for name in placeholders:
        assert f'{{{name}}}' not in system_prompt

    # The user template takes exactly its own placeholders and none of the instructions
    user_prompt = user_template.format(**placeholders)
    assert 'You are an expert' not in user_prompt
    assert '"slides": [' not in user_prompt
    for value in placeholders.values():
        assert f'\n{value}\n' in user_prompt
    with pytest.raises(KeyError):
        user_template.format()


def test_initial_and_refinement_prompts_differ(slide_deck_ai):
    """Generation and refinement use different system and user prompts."""
    initial = slide_deck_ai._get_prompt_templates(is_refinement=False)
    refinement = slide_deck_ai._get_prompt_templates(is_refinement=True)

    assert initial[0] != refinement[0]
    assert initial[1] != refinement[1]


@mock.patch('slidedeckai.core.llm_helper.get_provider_model')
@mock.patch('slidedeckai.core.llm_helper.get_litellm_llm')
def test_generate_sends_system_and_user_prompts(
    mock_get_llm, mock_get_provider, mock_temp_file, slide_deck_ai
):
    """generate() sends the system prompt separately from the topic."""
    mock_get_provider.return_value = ('openai', 'gpt-3.5-turbo')
    mock_llm = get_mock_llm()
    mock_get_llm.return_value = mock_llm
    expected_system, _ = slide_deck_ai._get_prompt_templates(is_refinement=False)

    slide_deck_ai.generate()

    mock_llm.stream.assert_called_once()
    (user_prompt,), kwargs = mock_llm.stream.call_args
    assert kwargs == {'system_prompt': expected_system}
    assert user_prompt.startswith('### Topic:\nTest Topic\n')
    assert 'You are an expert' not in user_prompt


@mock.patch('slidedeckai.core.llm_helper.get_provider_model')
@mock.patch('slidedeckai.core.llm_helper.get_litellm_llm')
def test_revise_sends_system_and_user_prompts(
    mock_get_llm, mock_get_provider, mock_temp_file, slide_deck_ai
):
    """revise() sends the refinement system prompt and puts the history in the user prompt."""
    mock_get_provider.return_value = ('openai', 'gpt-3.5-turbo')
    mock_llm = get_mock_llm()
    mock_get_llm.return_value = mock_llm
    expected_system, _ = slide_deck_ai._get_prompt_templates(is_refinement=True)

    slide_deck_ai.generate()
    previous = slide_deck_ai.last_response
    slide_deck_ai.revise('Make it shorter')

    assert mock_llm.stream.call_count == 2
    (user_prompt,), kwargs = mock_llm.stream.call_args
    assert kwargs == {'system_prompt': expected_system}
    instructions = user_prompt.split('### Previously generated slide deck content as JSON:')[0]
    assert instructions.startswith('### List of instructions:\n1. Test Topic\n')
    assert 'Make it shorter' in instructions
    assert previous in user_prompt
    assert 'You are an expert' not in user_prompt


def test_stream_llm_response_passes_system_prompt():
    """_stream_llm_response forwards the system prompt and joins the chunks."""
    mock_llm = mock.Mock()
    mock_llm.stream.return_value = iter(['Hello', ' world'])

    result = _stream_llm_response(mock_llm, 'user text', system_prompt='system text')

    assert result == 'Hello world'
    mock_llm.stream.assert_called_once_with('user text', system_prompt='system text')


@mock.patch('slidedeckai.core.llm_helper.get_provider_model')
@mock.patch('slidedeckai.core.llm_helper.get_litellm_llm')
def test_generate_with_pdf(mock_get_llm, mock_get_provider, slide_deck_ai):
    """Test generating a slide deck with PDF input."""
    mock_get_provider.return_value = ('openai', 'gpt-3.5-turbo')
    mock_get_llm.return_value = get_mock_llm()

    with mock.patch('slidedeckai.core.filem.get_pdf_contents') as mock_pdf:
        mock_pdf.return_value = 'PDF content'
        slide_deck_ai.pdf_path_or_stream = 'test.pdf'
        with mock.patch('slidedeckai.core.tempfile.NamedTemporaryFile') as mock_temp:
            mock_temp.return_value.name = 'temp.pptx'
            result = slide_deck_ai.generate()
            assert isinstance(result, Path)
            mock_pdf.assert_called_once()


def test_chat_history_limit(slide_deck_ai):
    """Test chat history limit in revise method."""
    # Fill up chat history
    for i in range(8):
        slide_deck_ai.chat_history.add_user_message(f'User message {i}')
        slide_deck_ai.chat_history.add_ai_message(f'AI message {i}')

    slide_deck_ai.last_response = 'Previous response'

    with pytest.raises(ValueError) as exc_info:
        slide_deck_ai.revise('One more message')
    assert 'Chat history is full' in str(exc_info.value)


@mock.patch('slidedeckai.core.json5.loads')
def test_generate_slide_deck_json_error(mock_json_loads, slide_deck_ai):
    """Test _generate_slide_deck with JSON parsing error."""
    mock_json_loads.side_effect = [ValueError('Bad JSON'), {'slides': [VALID_SLIDE]}]

    with mock.patch('slidedeckai.core.tempfile.NamedTemporaryFile') as mock_temp:
        mock_temp.return_value.name = 'temp.pptx'
        result = slide_deck_ai._generate_slide_deck('{"bad": "json"}')
        assert result is not None
        assert mock_json_loads.call_count == 2


@mock.patch('slidedeckai.core.json5.loads')
def test_generate_slide_deck_unrecoverable_json_error(mock_json_loads, slide_deck_ai):
    """Test _generate_slide_deck with unrecoverable JSON error."""
    mock_json_loads.side_effect = ValueError('Bad JSON')

    result = slide_deck_ai._generate_slide_deck('{"bad": "json"}')
    assert result is None
    assert slide_deck_ai.last_error is not None
    assert 'Invalid JSON: ' in slide_deck_ai.last_error

    slide_deck_ai.reset()
    assert slide_deck_ai.last_error is None


@mock.patch('slidedeckai.core.pptx_helper.generate_powerpoint_presentation')
@mock.patch('slidedeckai.core.json5.loads')
def test_generate_slide_deck_pptx_error(mock_json_loads, mock_generate_pptx, slide_deck_ai):
    """Test _generate_slide_deck with PowerPoint generation error."""
    mock_json_loads.return_value = {'slides': [VALID_SLIDE]}
    mock_generate_pptx.side_effect = Exception('PowerPoint error')

    with mock.patch('slidedeckai.core.tempfile.NamedTemporaryFile') as mock_temp:
        mock_temp.return_value.name = 'temp.pptx'
        result = slide_deck_ai._generate_slide_deck('{"slides": []}')
        assert result is None
        assert slide_deck_ai.last_error == 'PowerPoint error'


@mock.patch('slidedeckai.core.json5.loads')
def test_generate_slide_deck_missing_slides_sets_last_error(mock_json_loads, slide_deck_ai):
    """Test _generate_slide_deck records ValueError when slides key is missing."""
    from slidedeckai.helpers import pptx_helper as real_pptx_helper

    mock_json_loads.return_value = {'title': 'Missing slides list'}

    with (
        mock.patch(
            'slidedeckai.core.pptx_helper.generate_powerpoint_presentation',
            side_effect=real_pptx_helper.generate_powerpoint_presentation,
        ),
        mock.patch('slidedeckai.core.tempfile.NamedTemporaryFile') as mock_temp,
    ):
        mock_temp.return_value.name = 'temp.pptx'
        result = slide_deck_ai._generate_slide_deck('{"title": "Missing slides list"}')
        assert result is None
        assert slide_deck_ai.last_error is not None
        assert 'slides' in slide_deck_ai.last_error


def test_stream_llm_response_error():
    """Test _stream_llm_response error handling."""
    mock_llm = mock.Mock()
    mock_llm.stream.side_effect = Exception('LLM error')

    with pytest.raises(RuntimeError) as exc_info:
        _stream_llm_response(mock_llm, 'test prompt')
    assert 'Failed to get response from LLM' in str(exc_info.value)


@mock.patch('slidedeckai.core.llm_helper.get_provider_model')
@mock.patch('slidedeckai.core.llm_helper.get_litellm_llm')
def test_initialize_llm(mock_get_llm, mock_get_provider, slide_deck_ai):
    """Test _initialize_llm method."""
    mock_get_provider.return_value = ('openai', 'gpt-3.5-turbo')
    mock_get_llm.return_value = get_mock_llm()

    llm = slide_deck_ai._initialize_llm()
    assert llm is not None
    mock_get_provider.assert_called_once()
    mock_get_llm.assert_called_once()
    assert mock_get_llm.call_args.kwargs['supports_system_role'] is True


@mock.patch('slidedeckai.core.llm_helper.get_provider_model')
@mock.patch('slidedeckai.core.llm_helper.get_litellm_llm')
def test_initialize_llm_without_system_role(mock_get_llm, mock_get_provider, slide_deck_ai):
    """A model configured without system role support gets the fallback."""
    mock_get_provider.return_value = ('openai', 'gpt-3.5-turbo')
    entry = {**GlobalConfig.VALID_MODELS[slide_deck_ai.model], 'supports_system_role': False}

    with mock.patch.dict(GlobalConfig.VALID_MODELS, {slide_deck_ai.model: entry}):
        slide_deck_ai._initialize_llm()

    assert mock_get_llm.call_args.kwargs['supports_system_role'] is False


def test_topic_reset(slide_deck_ai):
    """Test that topic is retained after reset."""
    slide_deck_ai.reset()
    assert slide_deck_ai.topic == ''


def test_slide_deck_ai_init_azure_credentials():
    """Test that SlideDeckAI stores Azure credentials provided at init time.

    Regression test: previously, SlideDeckAI had no Azure params, so credentials
    collected in the UI sidebar were silently dropped and never reached LiteLLM.
    """
    sda = SlideDeckAI(
        model='[az]azure/open-ai',
        topic='AI',
        api_key='valid-key-12345',
        azure_endpoint_url='https://test.openai.azure.com/',
        azure_deployment_name='my-deployment',
        azure_api_version='2024-05-01-preview',
    )
    assert sda.azure_endpoint_url == 'https://test.openai.azure.com/'
    assert sda.azure_deployment_name == 'my-deployment'
    assert sda.azure_api_version == '2024-05-01-preview'


@mock.patch('slidedeckai.core.llm_helper.get_provider_model')
@mock.patch('slidedeckai.core.llm_helper.get_litellm_llm')
def test_initialize_llm_azure_passes_credentials(mock_get_llm, mock_get_provider):
    """Test that _initialize_llm() forwards Azure credentials to get_litellm_llm().

    This is the core regression test: without the fix, _initialize_llm() called
    get_litellm_llm() without azure_* params, causing a ValueError at stream time.
    """
    mock_get_provider.return_value = (GlobalConfig.PROVIDER_AZURE_OPENAI, 'azure/open-ai')
    mock_get_llm.return_value = mock.Mock()

    sda = SlideDeckAI(
        model='[az]azure/open-ai',
        topic='AI',
        api_key='valid-key-12345',
        azure_endpoint_url='https://test.openai.azure.com/',
        azure_deployment_name='my-deployment',
        azure_api_version='2024-05-01-preview',
    )
    sda._initialize_llm()

    mock_get_llm.assert_called_once_with(
        provider=GlobalConfig.PROVIDER_AZURE_OPENAI,
        model='azure/open-ai',
        max_new_tokens=mock.ANY,
        api_key='valid-key-12345',
        azure_endpoint_url='https://test.openai.azure.com/',
        azure_deployment_name='my-deployment',
        azure_api_version='2024-05-01-preview',
        supports_system_role=True,
    )


@mock.patch.dict(
    'slidedeckai.core.GlobalConfig.VALID_MODELS',
    {
        '[az]azure/open-ai': {'description': 'azure', 'max_new_tokens': 8192, 'paid': True},
    },
)
def test_set_model_updates_azure_credentials():
    """Test that set_model() updates Azure credentials when provided."""
    sda = SlideDeckAI(
        model='[az]azure/open-ai',
        topic='AI',
        api_key='old-key-12345',
        azure_endpoint_url='https://old.openai.azure.com/',
        azure_deployment_name='old-deployment',
        azure_api_version='2024-02-01',
    )

    sda.set_model(
        '[az]azure/open-ai',
        api_key='new-key-12345',
        azure_endpoint_url='https://new.openai.azure.com/',
        azure_deployment_name='new-deployment',
        azure_api_version='2024-05-01-preview',
    )

    assert sda.api_key == 'new-key-12345'
    assert sda.azure_endpoint_url == 'https://new.openai.azure.com/'
    assert sda.azure_deployment_name == 'new-deployment'
    assert sda.azure_api_version == '2024-05-01-preview'


@mock.patch.dict(
    'slidedeckai.core.GlobalConfig.VALID_MODELS',
    {
        '[az]azure/open-ai': {'description': 'azure', 'max_new_tokens': 8192, 'paid': True},
    },
)
def test_set_model_preserves_azure_credentials_when_not_provided():
    """Test that set_model() keeps existing Azure credentials when None is passed."""
    sda = SlideDeckAI(
        model='[az]azure/open-ai',
        topic='AI',
        api_key='valid-key-12345',
        azure_endpoint_url='https://test.openai.azure.com/',
        azure_deployment_name='my-deployment',
        azure_api_version='2024-05-01-preview',
    )

    # Call set_model without Azure params — existing values must be preserved
    sda.set_model('[az]azure/open-ai')

    assert sda.azure_endpoint_url == 'https://test.openai.azure.com/'
    assert sda.azure_deployment_name == 'my-deployment'
    assert sda.azure_api_version == '2024-05-01-preview'


@mock.patch('slidedeckai.core.pptx_helper.generate_powerpoint_presentation')
def test_generate_slide_deck_validates_content(mock_generate_pptx, mock_temp_file, slide_deck_ai):
    """The deck is created from the valid slides, with the optional fields filled in."""
    content = {'title': 'Test', 'slides': [{'heading': 'No content'}, VALID_SLIDE]}

    result = slide_deck_ai._generate_slide_deck(json.dumps(content))

    assert isinstance(result, Path)
    assert slide_deck_ai.last_error is None
    assert mock_generate_pptx.call_args.args[0] == {
        'title': 'Test',
        'slides': [{**VALID_SLIDE, 'key_message': '', 'img_keywords': ''}],
    }


@mock.patch('slidedeckai.core.pptx_helper.generate_powerpoint_presentation')
def test_generate_slide_deck_invalid_content(mock_generate_pptx, slide_deck_ai):
    """No deck is created if none of the slides is valid."""
    result = slide_deck_ai._generate_slide_deck('{"title": "Test", "slides": [{"heading": "A"}]}')

    assert result is None
    assert slide_deck_ai.last_error == 'Invalid slide deck: none of the slides is valid.'
    mock_generate_pptx.assert_not_called()


JSON_DECK = {
    'title': 'Test Deck',
    'slides': [{'heading': 'First', 'bullet_points': ['One', ['Nested'], 'Two']}],
}
# The validator fills in the optional fields of each slide
NORMALIZED_JSON_DECK = {
    'title': 'Test Deck',
    'slides': [{**JSON_DECK['slides'][0], 'key_message': '', 'img_keywords': ''}],
}


@pytest.mark.parametrize('as_string', [True, False])
@mock.patch('slidedeckai.core.llm_helper.get_litellm_llm')
def test_generate_from_json(mock_get_llm, mock_temp_file, as_string):
    """A deck can be created from JSON without a model, and the LLM is not called."""
    sda = SlideDeckAI()
    result = sda.generate_from_json(json.dumps(JSON_DECK) if as_string else JSON_DECK)

    assert isinstance(result, Path)
    assert json.loads(sda.last_response) == NORMALIZED_JSON_DECK
    assert [msg.role for msg in sda.chat_history.messages] == ['user', 'ai']
    assert sda.chat_history.messages[0].content == JSON_INPUT_MESSAGE
    mock_get_llm.assert_not_called()


@mock.patch('slidedeckai.core.pptx_helper.generate_powerpoint_presentation')
def test_generate_from_json_repairs_malformed_json(mock_generate_pptx, mock_temp_file):
    """Malformed JSON is repaired, if possible, as for the JSON generated by the LLM."""
    sda = SlideDeckAI()
    result = sda.generate_from_json(json.dumps(JSON_DECK)[:-1])

    assert isinstance(result, Path)
    assert mock_generate_pptx.call_args.args[0] == NORMALIZED_JSON_DECK
    assert json.loads(sda.last_response) == NORMALIZED_JSON_DECK


@mock.patch('slidedeckai.core.slide_schema.validate_slide_deck', return_value=NORMALIZED_JSON_DECK)
def test_generate_from_json_validates_once(mock_validate, mock_temp_file):
    """The content is validated only once, with the given flag."""
    SlideDeckAI().generate_from_json(JSON_DECK, skip_invalid_slides=True)

    mock_validate.assert_called_once_with(JSON_DECK, skip_invalid_slides=True)


@pytest.mark.parametrize(
    ('content', 'error'),
    [
        ('not json', 'Invalid JSON: '),
        ('{"title": ', 'slides: Field required'),
        ({'title': 'A'}, 'slides: Field required'),
    ],
)
def test_generate_from_json_invalid(content, error):
    """For invalid content, no deck is created, the error is recorded, and the state is kept."""
    sda = SlideDeckAI()

    assert sda.generate_from_json(content) is None
    assert error in sda.last_error
    assert sda.last_response is None
    assert sda.chat_history.messages == []


@mock.patch('slidedeckai.core.llm_helper.get_provider_model', return_value=('openai', 'gpt'))
@mock.patch('slidedeckai.core.llm_helper.get_litellm_llm')
def test_revise_after_generate_from_json(
    mock_get_llm, mock_get_provider, mock_temp_file, slide_deck_ai
):
    """A deck created from JSON can be revised, without the instructions of an earlier deck."""
    mock_get_llm.return_value = get_mock_llm()
    slide_deck_ai.generate()
    slide_deck_ai.generate_from_json(JSON_DECK)

    with mock.patch(
        'slidedeckai.core._stream_llm_response', return_value=get_mock_llm_response()
    ) as mock_stream:
        slide_deck_ai.revise('Add a summary')

    prompt = mock_stream.call_args.args[1]
    assert f'1. {JSON_INPUT_MESSAGE}' in prompt
    assert 'Add a summary' in prompt
    assert json.dumps(NORMALIZED_JSON_DECK) in prompt
    assert 'Test Topic' not in prompt


@mock.patch(
    'slidedeckai.core.pptx_helper.generate_powerpoint_presentation',
    side_effect=Exception('Disk full'),
)
def test_generate_from_json_failed_build_keeps_earlier_deck(mock_generate_pptx, mock_temp_file):
    """If the deck cannot be built, the earlier deck is kept, so that it can still be revised."""
    sda = SlideDeckAI()
    sda.last_response = 'earlier deck'
    sda.chat_history.add_ai_message('earlier deck')

    assert sda.generate_from_json(JSON_DECK) is None
    assert sda.last_error == 'Disk full'
    assert sda.last_response == 'earlier deck'
    assert len(sda.chat_history.messages) == 1


def test_generate_and_revise_require_model():
    """A model is required to use the LLM."""
    sda = SlideDeckAI()
    with pytest.raises(ValueError, match='model and a topic are required'):
        sda.generate()

    sda.last_response = json.dumps(JSON_DECK)
    with pytest.raises(ValueError, match='model is required'):
        sda.revise('Make it better')


@mock.patch('slidedeckai.core.llm_helper.get_litellm_llm')
def test_generate_from_json_skip_invalid_slides(mock_get_llm, mock_temp_file):
    """With the flag, the deck is created from the valid slides."""
    content = {'title': 'Test Deck', 'slides': [{'heading': 'No content'}, *JSON_DECK['slides']]}
    sda = SlideDeckAI()

    assert sda.generate_from_json(content) is None
    assert 'slide 1' in sda.last_error

    result = sda.generate_from_json(content, skip_invalid_slides=True)
    assert isinstance(result, Path)
    assert sda.last_error is None
    assert json.loads(sda.last_response) == NORMALIZED_JSON_DECK


def _circular_deck() -> dict:
    """Make a slide deck that contains itself."""
    deck = dict(JSON_DECK)
    deck['self'] = deck
    return deck


@pytest.mark.parametrize('content', [{**JSON_DECK, 'extra': {1, 2}}, _circular_deck()])
def test_generate_from_json_unserializable_dict(content):
    """A dictionary that cannot be converted to JSON is reported in last_error."""
    sda = SlideDeckAI()

    assert sda.generate_from_json(content) is None
    assert 'Invalid JSON: ' in sda.last_error
    assert sda.last_response is None
    assert sda.chat_history.messages == []
