"""Unit tests for the validation of the slide deck content."""

import json
import logging
from pathlib import Path

import pytest

from slidedeckai.helpers.slide_schema import validate_slide_deck

EXAMPLES_DIR = Path(__file__).parent.parent.parent / 'examples'

BULLETS_SLIDE = {
    'heading': 'Bullet points',
    'bullet_points': ['First', ['Sub-point 1', 'Sub-point 2'], 'Second'],
    'key_message': 'A key message',
    'img_keywords': 'some keywords',
}
ICONS_SLIDE = {'heading': 'Icons', 'bullet_points': ['[[robot]] Automation', '[[cloud]] Scale']}
STEPS_SLIDE = {'heading': 'Steps', 'bullet_points': ['>> First step', '>> Second step']}
COLUMNS_SLIDE = {
    'heading': 'Two columns',
    'bullet_points': [
        {'heading': 'Left', 'bullet_points': ['One', 'Two']},
        {'heading': 'Right', 'bullet_points': ['Three', ['Four']]},
    ],
}
TABLE_SLIDE = {'heading': 'Table', 'table': {'headers': ['A', 'B'], 'rows': [['1', '2']]}}


def _deck(*slides) -> dict:
    """Make a slide deck with the given slides."""
    return {'title': 'Test Deck', 'slides': list(slides)}


@pytest.mark.parametrize(
    'slide', [BULLETS_SLIDE, ICONS_SLIDE, STEPS_SLIDE, COLUMNS_SLIDE, TABLE_SLIDE]
)
def test_valid_slides(slide):
    """Each kind of slide is kept as it is, with the optional fields filled in."""
    result = validate_slide_deck(_deck(slide))

    assert result == {
        'title': 'Test Deck',
        'slides': [{'key_message': '', 'img_keywords': '', **slide}],
    }


@pytest.mark.parametrize(
    'name', ['example_01_structured_output', 'example_02_structured_output', 'sample_deck']
)
def test_example_files(name):
    """The example decks are valid."""
    data = json.loads((EXAMPLES_DIR / f'{name}.json').read_text(encoding='utf-8'))

    result = validate_slide_deck(data, skip_invalid_slides=False)

    assert len(result['slides']) == len(data['slides'])


def test_minor_quirks_are_fixed():
    """Null optional fields, numbers and unknown keys do not make a slide invalid."""
    data = {
        'title': None,
        'slides': [
            {'heading': 'Numbers', 'bullet_points': ['Count', 42], 'key_message': None},
            {
                'heading': 'Table',
                'table': {'headers': ['Year', 'Value'], 'rows': [[2024, 1.5]]},
                'img_keywords': None,
                'layout': 'unknown key',
            },
        ],
    }

    result = validate_slide_deck(data)

    assert result == {
        'title': '',
        'slides': [
            {
                'heading': 'Numbers',
                'bullet_points': ['Count', '42'],
                'key_message': '',
                'img_keywords': '',
            },
            {
                'heading': 'Table',
                'table': {'headers': ['Year', 'Value'], 'rows': [['2024', '1.5']]},
                'key_message': '',
                'img_keywords': '',
            },
        ],
    }


@pytest.mark.parametrize(
    ('slide', 'error'),
    [
        ('A slide', 'valid dictionary'),
        ({'bullet_points': ['One']}, 'heading: Field required'),
        ({'heading': 'A'}, 'either "bullet_points" or a "table" must be provided'),
        ({'heading': 'A', 'bullet_points': []}, 'bullet_points: List should have at least 1'),
        ({'heading': 'A', 'bullet_points': 'One'}, 'bullet_points: Input should be a valid list'),
        (
            {'heading': 'A', 'bullet_points': ['One', ['Two', None]]},
            'bullet_points.1.1: a bullet point must be a string or a list of strings',
        ),
        (
            {'heading': 'A', 'bullet_points': COLUMNS_SLIDE['bullet_points'][:1]},
            'bullet_points: List should have at least 2',
        ),
        (
            {'heading': 'A', 'bullet_points': COLUMNS_SLIDE['bullet_points'] * 2},
            'bullet_points: List should have at most 2',
        ),
        (
            {'heading': 'A', 'bullet_points': ['One', {'heading': 'B', 'bullet_points': ['C']}]},
            'bullet_points.0: Input should be a valid dictionary',
        ),
        (
            {'heading': 'A', 'bullet_points': [{'bullet_points': ['B']}, {'heading': 'C'}]},
            'bullet_points.0.heading: Field required; bullet_points.1.bullet_points: Field',
        ),
        ({'heading': 'A', 'table': {'rows': []}}, 'table.headers: Field required'),
        (
            {'heading': 'A', 'table': {'headers': [], 'rows': []}},
            'table.headers: List should have at least 1',
        ),
        (
            {'heading': 'A', 'table': {'headers': ['B'], 'rows': [['1', '2']]}},
            'table: row 1 has 2 cells, but there are only 1 headers',
        ),
        (
            {'heading': 'A', 'table': {'headers': ['B'], 'rows': [[{'C': 'D'}]]}},
            'table.rows.0.0: Input should be a valid string',
        ),
    ],
)
def test_invalid_slide_is_skipped(slide, error, caplog):
    """An invalid slide is left out with a warning that names the slide and the problem."""
    with caplog.at_level(logging.WARNING):
        result = validate_slide_deck(_deck(BULLETS_SLIDE, slide, TABLE_SLIDE))

    assert [s['heading'] for s in result['slides']] == ['Bullet points', 'Table']
    assert 'Skipping slide 2: ' in caplog.text
    assert error in caplog.text


def test_input_is_not_changed():
    """The normalized content is a new object."""
    data = _deck(BULLETS_SLIDE, {'heading': 'Invalid'})

    validate_slide_deck(data)

    assert data == _deck(BULLETS_SLIDE, {'heading': 'Invalid'})


@pytest.mark.parametrize(
    ('data', 'error'),
    [
        (['A slide'], 'valid dictionary'),
        ({'title': 'Test'}, 'slides: Field required'),
        ({'title': 'Test', 'slides': 'A slide'}, 'slides: Input should be a valid list'),
        ({'title': 'Test', 'slides': []}, 'slides: List should have at least 1'),
        ({'title': ['Test'], 'slides': [BULLETS_SLIDE]}, 'title: Input should be a valid string'),
        (_deck({'heading': 'A'}, 'B'), 'none of the slides is valid'),
    ],
)
def test_invalid_deck(data, error):
    """An error is raised if there is no slide deck to create."""
    with pytest.raises(ValueError, match='Invalid slide deck: ') as exc_info:
        validate_slide_deck(data)

    assert error in str(exc_info.value)


def test_invalid_slide_raises_error_without_skipping(caplog):
    """Without skipping, an invalid slide raises an error that names the slide."""
    data = _deck(BULLETS_SLIDE, {'heading': 'Invalid'})

    with caplog.at_level(logging.WARNING):
        with pytest.raises(ValueError, match='Invalid slide deck: slide 2: ') as exc_info:
            validate_slide_deck(data, skip_invalid_slides=False)

    assert 'either "bullet_points" or a "table" must be provided' in str(exc_info.value)
    assert 'Skipping slide' not in caplog.text


def test_valid_deck_without_skipping():
    """Without skipping, a valid deck is normalized as usual."""
    data = _deck(BULLETS_SLIDE)

    assert validate_slide_deck(data, skip_invalid_slides=False) == validate_slide_deck(data)
