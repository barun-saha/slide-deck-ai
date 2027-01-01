"""Core functionality of SlideDeck AI."""

import json
import logging
import os
import pathlib
import tempfile
from typing import Any

import json5
from dotenv import load_dotenv

from . import global_config as gcfg
from .global_config import GlobalConfig
from .helpers import file_manager as filem
from .helpers import llm_helper, pptx_helper, slide_schema, text_helper
from .helpers.chat_helper import ChatMessageHistory

load_dotenv()

RUN_IN_OFFLINE_MODE = os.getenv('RUN_IN_OFFLINE_MODE', 'False').lower() == 'true'
VALID_MODEL_NAMES = list(GlobalConfig.VALID_MODELS.keys())
VALID_TEMPLATE_NAMES = list(GlobalConfig.PPTX_TEMPLATE_FILES.keys())

logger = logging.getLogger(__name__)

# The first user message in the chat history of a deck created from JSON
JSON_INPUT_MESSAGE = 'Create a slide deck from the given JSON content.'


def _process_llm_chunk(chunk: Any) -> str:
    """Helper function to process LLM response chunks consistently.

    Args:
        chunk: The chunk received from the LLM stream.

    Returns:
        The processed text from the chunk.
    """
    if isinstance(chunk, str):
        return chunk

    content = getattr(chunk, 'content', None)
    return content if content is not None else str(chunk)


def _stream_llm_response(
    llm: Any, prompt: str, progress_callback=None, system_prompt: str | None = None
) -> str:
    """Helper function to stream LLM responses with consistent handling.

    Args:
        llm: The LLM instance to use for generating responses.
        prompt: The user prompt to send to the LLM.
        progress_callback: A callback function to report progress.
        system_prompt: Optional system prompt to send before the user prompt.

    Returns:
        The complete response from the LLM.

    Raises:
        RuntimeError: If there's an error getting response from LLM.
    """
    response = ''
    try:
        for chunk in llm.stream(prompt, system_prompt=system_prompt):
            chunk_text = _process_llm_chunk(chunk)
            response += chunk_text
            if progress_callback:
                progress_callback(len(response))
        return response
    except Exception as e:
        logger.error('Error streaming LLM response: %s', str(e))
        raise RuntimeError(f'Failed to get response from LLM: {str(e)}') from e


class SlideDeckAI:
    """The main class for generating slide decks."""

    def __init__(
        self,
        model: str | None = None,
        topic: str | None = None,
        api_key: str = None,
        pdf_path_or_stream=None,
        pdf_page_range=None,
        template_idx: int = 0,
        azure_endpoint_url: str = '',
        azure_deployment_name: str = '',
        azure_api_version: str = '',
    ):
        """Initialize the SlideDeckAI object.

        Args:
            model: The name of the LLM model to use. Not required to create a deck from JSON.
            topic: The topic of the slide deck. Not required to create a deck from JSON.
            api_key: The API key for the LLM provider.
            pdf_path_or_stream: The path to a PDF file or a file-like object.
            pdf_page_range: A tuple representing the page range to use from the PDF file.
            template_idx: The index of the PowerPoint template to use.
            azure_endpoint_url: Azure OpenAI endpoint URL (required when using Azure provider).
            azure_deployment_name: Azure OpenAI deployment name (required when using Azure provider).
            azure_api_version: Azure OpenAI API version (required when using Azure provider).

        Raises:
            ValueError: If the model name is not in VALID_MODELS.
        """
        if model is not None and model not in GlobalConfig.VALID_MODELS:
            raise ValueError(
                f'Invalid model name: {model}. Must be one of: {", ".join(VALID_MODEL_NAMES)}.'
            )

        self.model: str | None = model
        self.topic: str | None = topic
        self.api_key: str = api_key
        self.pdf_path_or_stream = pdf_path_or_stream
        self.pdf_page_range = pdf_page_range
        # Validate template_idx is within valid range
        num_templates = len(GlobalConfig.PPTX_TEMPLATE_FILES)
        self.template_idx: int = template_idx if 0 <= template_idx < num_templates else 0
        self.azure_endpoint_url: str = azure_endpoint_url
        self.azure_deployment_name: str = azure_deployment_name
        self.azure_api_version: str = azure_api_version
        self.chat_history = ChatMessageHistory()
        self.last_response = None
        self.last_error: str | None = None
        # The validated content of the last slide deck that was created
        self._last_deck: dict | None = None
        logger.info('Using model: %s', model)

    def _initialize_llm(self):
        """Initialize and return an LLM instance with the current configuration.

        Returns:
            Configured LLM instance.
        """
        provider, llm_name = llm_helper.get_provider_model(
            self.model, use_ollama=RUN_IN_OFFLINE_MODE
        )

        return llm_helper.get_litellm_llm(
            provider=provider,
            model=llm_name,
            max_new_tokens=gcfg.get_max_output_tokens(self.model),
            api_key=self.api_key,
            azure_endpoint_url=self.azure_endpoint_url,
            azure_deployment_name=self.azure_deployment_name,
            azure_api_version=self.azure_api_version,
            supports_system_role=gcfg.supports_system_role(self.model),
        )

    def _get_prompt_templates(self, is_refinement: bool) -> tuple[str, str]:
        """Return the system prompt and the user prompt template.

        Args:
            is_refinement: Whether this is the initial or refinement prompt.

        Returns:
            The system prompt, used as is, and the user prompt template, to be filled in
            with `str.format()`.
        """
        if is_refinement:
            system_file = GlobalConfig.REFINEMENT_SYSTEM_PROMPT
            user_file = GlobalConfig.REFINEMENT_USER_PROMPT
        else:
            system_file = GlobalConfig.INITIAL_SYSTEM_PROMPT
            user_file = GlobalConfig.INITIAL_USER_PROMPT

        with open(system_file, encoding='utf-8') as in_file:
            system_prompt = in_file.read()
        with open(user_file, encoding='utf-8') as in_file:
            user_template = in_file.read()
        return system_prompt, user_template

    def generate(self, progress_callback=None):
        """Generate the initial slide deck.

        Args:
            progress_callback: Optional callback function to report progress.

        Returns:
            The path to the generated .pptx file.

        Raises:
            ValueError: If the model or the topic is not set.
        """
        if self.model is None or self.topic is None:
            raise ValueError('A model and a topic are required to generate a slide deck.')

        additional_info = ''
        if self.pdf_path_or_stream:
            additional_info = filem.get_pdf_contents(self.pdf_path_or_stream, self.pdf_page_range)

        self.chat_history.add_user_message(self.topic)
        system_prompt, user_template = self._get_prompt_templates(is_refinement=False)
        user_prompt = user_template.format(question=self.topic, additional_info=additional_info)

        llm = self._initialize_llm()
        response = _stream_llm_response(llm, user_prompt, progress_callback, system_prompt)

        self.last_response = text_helper.get_clean_json(response)
        self.chat_history.add_ai_message(self.last_response)

        return self._generate_slide_deck(self.last_response)

    def generate_from_json(
        self, content: str | dict, skip_invalid_slides: bool = False
    ) -> pathlib.Path | None:
        """Generate a slide deck from JSON content, without using an LLM.

        The content goes through the same steps as the JSON generated by the LLM: malformed
        JSON is repaired if possible, and the result is validated against the slide deck
        schema. The deck can be changed later using `revise()`, if a model is set.

        Args:
            content: The slide deck content, as a JSON string or a dictionary. It must have the
                same structure as the JSON generated by the LLM. See
                `examples/sample_deck.json` in the repository for a sample.
            skip_invalid_slides: Whether to leave out invalid slides, with a warning, instead of
                failing.

        Returns:
            The path to the generated .pptx file, or None in case of error. The error is then
            in `last_error`, and the earlier deck, if any, is kept.
        """
        if isinstance(content, str):
            json_str = content
        else:
            try:
                json_str = json.dumps(content, ensure_ascii=False)
            except (TypeError, ValueError, RecursionError) as e:
                logger.error('Error converting the content to JSON: %s', e)
                self.last_error = f'Invalid JSON: {e}'
                return None

        path = self._generate_slide_deck(json_str, skip_invalid_slides=skip_invalid_slides)
        if path is None:
            # Keep the earlier deck, if any, so that it can still be revised
            return None

        # Start afresh, so that a later revision does not see the instructions of another deck.
        # As in generate(), the history begins with a user message.
        self.chat_history = ChatMessageHistory()
        self.chat_history.add_user_message(JSON_INPUT_MESSAGE)
        # Store the deck as it was created, without the skipped slides and any JSON errors, so
        # that revise() starts from it
        self.last_response = json.dumps(self._last_deck, ensure_ascii=False)
        self.chat_history.add_ai_message(self.last_response)

        return path

    def revise(self, instructions: str, template_idx: int | None = None, progress_callback=None):
        """Revise the slide deck with new instructions.

        Args:
            instructions: The instructions for revising the slide deck.
            template_idx: Optional index of the PowerPoint template to use for the revised deck.
            progress_callback: Optional callback function to report progress.

        Returns:
            The path to the revised .pptx file.

        Raises:
            ValueError: If no slide deck exists, no model is set, or chat history is full.
        """
        if not self.last_response:
            raise ValueError('You must generate a slide deck before you can revise it.')

        if self.model is None:
            raise ValueError('A model is required to revise a slide deck.')

        if len(self.chat_history.messages) >= 16:
            raise ValueError('Chat history is full. Please reset to continue.')

        self.chat_history.add_user_message(instructions)

        if template_idx is not None:
            self.set_template(template_idx)

        system_prompt, user_template = self._get_prompt_templates(is_refinement=True)

        list_of_msgs = [
            f'{idx + 1}. {msg.content}'
            for idx, msg in enumerate(self.chat_history.messages)
            if msg.role == 'user'
        ]

        additional_info = ''
        if self.pdf_path_or_stream:
            additional_info = filem.get_pdf_contents(self.pdf_path_or_stream, self.pdf_page_range)

        user_prompt = user_template.format(
            instructions='\n'.join(list_of_msgs),
            previous_content=self.last_response,
            additional_info=additional_info,
        )

        llm = self._initialize_llm()
        response = _stream_llm_response(llm, user_prompt, progress_callback, system_prompt)

        self.last_response = text_helper.get_clean_json(response)
        self.chat_history.add_ai_message(self.last_response)

        return self._generate_slide_deck(self.last_response)

    def _generate_slide_deck(
        self, json_str: str, skip_invalid_slides: bool = True
    ) -> pathlib.Path | None:
        """Create a slide deck and return the file path.

        Malformed JSON is repaired if possible, and the content is validated against the slide
        deck schema before the slides are created.

        Args:
            json_str: The content in JSON format.
            skip_invalid_slides: Whether to leave out invalid slides, with a warning, instead of
                failing.

        Returns:
            The path to the .pptx file or None in case of error. The error is then in
            `last_error`.
        """
        self.last_error = None
        try:
            parsed_data = json5.loads(json_str)
        except (ValueError, RecursionError) as e:
            logger.error('Error parsing JSON: %s', e)
            try:
                parsed_data = json5.loads(text_helper.fix_malformed_json(json_str))
            except (ValueError, RecursionError) as e2:
                logger.error('Error parsing fixed JSON: %s', e2)
                self.last_error = f'Invalid JSON: {e2}'
                return None

        try:
            parsed_data = slide_schema.validate_slide_deck(
                parsed_data, skip_invalid_slides=skip_invalid_slides
            )
        except ValueError as e:
            logger.error('Could not create the slide deck: %s', e)
            self.last_error = str(e)
            return None

        temp = tempfile.NamedTemporaryFile(delete=False, suffix='.pptx')
        path = pathlib.Path(temp.name)
        temp.close()

        try:
            pptx_helper.generate_powerpoint_presentation(
                parsed_data,
                slides_template=VALID_TEMPLATE_NAMES[self.template_idx],
                output_file_path=path,
            )
        except Exception as ex:
            logger.error('Failed to generate PowerPoint presentation: %s', str(ex))
            self.last_error = str(ex)
            return None

        self._last_deck = parsed_data
        return path

    def set_model(
        self,
        model_name: str,
        api_key: str | None = None,
        azure_endpoint_url: str | None = None,
        azure_deployment_name: str | None = None,
        azure_api_version: str | None = None,
    ):
        """Set the LLM model (and optionally API key / Azure credentials) to use.

        Args:
            model_name: The name of the model to use.
            api_key: The API key for the LLM provider.
            azure_endpoint_url: Azure OpenAI endpoint URL.
            azure_deployment_name: Azure OpenAI deployment name.
            azure_api_version: Azure OpenAI API version.

        Raises:
            ValueError: If the model name is not in VALID_MODELS.
        """
        if model_name not in GlobalConfig.VALID_MODELS:
            raise ValueError(
                f'Invalid model name: {model_name}. Must be one of: {", ".join(VALID_MODEL_NAMES)}.'
            )
        self.model = model_name
        if api_key is not None:
            self.api_key = api_key
        if azure_endpoint_url is not None:
            self.azure_endpoint_url = azure_endpoint_url
        if azure_deployment_name is not None:
            self.azure_deployment_name = azure_deployment_name
        if azure_api_version is not None:
            self.azure_api_version = azure_api_version
        logger.debug('Model set to: %s', model_name)

    def set_template(self, idx):
        """Set the PowerPoint template to use.

        Args:
            idx: The index of the template to use.
        """
        num_templates = len(GlobalConfig.PPTX_TEMPLATE_FILES)
        self.template_idx = idx if 0 <= idx < num_templates else 0

    def reset(self):
        """Reset the chat history and internal state."""
        self.chat_history = ChatMessageHistory()
        self.last_response = None
        self.last_error = None
        self.template_idx = 0
        self.topic = ''
