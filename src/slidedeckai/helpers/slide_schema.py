"""Validate the JSON content of a slide deck before creating the slides.

The schema follows the JSON format that the LLM is asked to generate. It is used only to check
content that is already generated, not as the response format of the LLM call.
"""

import logging
from typing import Annotated, Any

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Discriminator,
    Field,
    Tag,
    ValidationError,
    model_validator,
)
from typing_extensions import TypeAliasType

logger = logging.getLogger(__name__)


def _none_to_empty(value: Any) -> Any:
    """Use an empty string for a null value."""
    return '' if value is None else value


OptionalStr = Annotated[str, BeforeValidator(_none_to_empty)]


def _bullet_point_type(value: Any) -> str | None:
    """Tell whether a bullet point is a string or a list of sub-points."""
    if isinstance(value, (str, int, float)) and not isinstance(value, bool):
        return 'str'
    if isinstance(value, list):
        return 'list'
    return None


# A bullet point is a string, or a list of sub-points at the next level
BulletPoints = TypeAliasType(
    'BulletPoints',
    list[
        Annotated[
            Annotated[str, Tag('str')] | Annotated['BulletPoints', Tag('list')],
            Discriminator(
                _bullet_point_type,
                custom_error_type='invalid_bullet_point',
                custom_error_message='a bullet point must be a string or a list of strings',
            ),
        ]
    ],
)


def _bullet_points_type(value: Any) -> str:
    """Tell whether the bullet points of a slide are two columns or a list of points."""
    if isinstance(value, list) and any(isinstance(item, dict) for item in value):
        return 'columns'
    return 'points'


class Column(BaseModel):
    """A column of a slide with the double column layout."""

    # LLMs sometimes write a number as a number, not a string
    model_config = ConfigDict(coerce_numbers_to_str=True)

    heading: str
    bullet_points: BulletPoints


class Table(BaseModel):
    """A table in a slide."""

    model_config = ConfigDict(coerce_numbers_to_str=True)

    headers: list[str] = Field(min_length=1)
    rows: list[list[str]]

    @model_validator(mode='after')
    def _check_row_lengths(self) -> 'Table':
        """Check that no row has more cells than there are headers."""
        for number, row in enumerate(self.rows, start=1):
            if len(row) > len(self.headers):
                raise ValueError(
                    f'row {number} has {len(row)} cells, but there are only'
                    f' {len(self.headers)} headers'
                )
        return self


class Slide(BaseModel):
    """A slide with bullet points, two columns, or a table.

    Unknown keys are ignored.
    """

    model_config = ConfigDict(coerce_numbers_to_str=True)

    heading: str
    bullet_points: (
        Annotated[
            Annotated[BulletPoints, Field(min_length=1), Tag('points')]
            | Annotated[list[Column], Field(min_length=2, max_length=2), Tag('columns')],
            Discriminator(_bullet_points_type),
        ]
        | None
    ) = None
    table: Table | None = None
    key_message: OptionalStr = ''
    img_keywords: OptionalStr = ''

    @model_validator(mode='after')
    def _check_content(self) -> 'Slide':
        """Check that the slide has some content."""
        if self.bullet_points is None and self.table is None:
            raise ValueError('either "bullet_points" or a "table" must be provided')
        return self


class SlideDeck(BaseModel):
    """The slide deck, with slides that are validated one by one."""

    title: OptionalStr = ''
    slides: list[Any] = Field(min_length=1)


# Pydantic adds the tag of a union type to the location of an error, which is not useful here
_UNION_TAGS = ('str', 'list', 'points', 'columns', 'function-after[_check_content()]')


def _format_error(error: ValidationError) -> str:
    """Write the errors of a validation in one line.

    Args:
        error: The error raised by Pydantic.

    Returns:
        The location and the message of each error.
    """
    messages = []
    for item in error.errors(include_url=False):
        location = '.'.join(str(part) for part in item['loc'] if part not in _UNION_TAGS)
        message = item['msg'].removeprefix('Value error, ')
        messages.append(f'{location}: {message}' if location else message)
    return '; '.join(dict.fromkeys(messages))


def validate_slide_deck(data: Any, skip_invalid_slides: bool = True) -> dict:
    """Validate and normalize the content of a slide deck.

    By default, an invalid slide is left out with a warning, so that one bad slide does not stop
    the deck from being created. Missing or null `key_message` and `img_keywords` become empty
    strings, and unknown keys are dropped.

    Args:
        data: The parsed JSON content.
        skip_invalid_slides: Whether to leave out invalid slides, with a warning, instead of
            raising an error.

    Returns:
        The normalized content, with only the valid slides.

    Raises:
        ValueError: If the content is not a slide deck, or none of the slides is valid. Without
            `skip_invalid_slides`, also if any slide is invalid.
    """
    try:
        deck = SlideDeck.model_validate(data)
    except ValidationError as e:
        raise ValueError(f'Invalid slide deck: {_format_error(e)}') from e

    slides = []
    for number, slide in enumerate(deck.slides, start=1):
        try:
            slides.append(Slide.model_validate(slide).model_dump(exclude_none=True))
        except ValidationError as e:
            if not skip_invalid_slides:
                raise ValueError(f'Invalid slide deck: slide {number}: {_format_error(e)}') from e
            logger.warning('Skipping slide %d: %s', number, _format_error(e))

    if not slides:
        raise ValueError('Invalid slide deck: none of the slides is valid.')

    return {'title': deck.title, 'slides': slides}
