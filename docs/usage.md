# Usage

Using SlideDeck AI, you can create a PowerPoint presentation on any topic like this:

```python
from slidedeckai.core import SlideDeckAI


slide_generator = SlideDeckAI(
    model='[gg]gemini-2.5-flash-lite',
    topic='Make a slide deck on AI',
    api_key='your-google-api-key',  # Or set via environment variable
)
pptx_path = slide_generator.generate()
print(f'🤖 Generated slide deck: {pptx_path}')
```

To change the slide template, use the `template_idx` parameter with values between 0 and 3, both inclusive.

Check out the list of [supported LLMs and the two-character provider codes](https://github.com/barun-saha/slide-deck-ai/?tab=readme-ov-file#summary-of-the-llms).
SlideDeck AI uses LiteLLM. You can either provide your [API key](https://docs.litellm.ai/docs/set_keys) in the code as shown above or set as an environment variable.

You can also use SlideDeck AI from the command line interface like this:
```bash
slidedeckai generate --model '[gg]gemini-2.5-flash-lite' --topic 'Make a slide deck on AI' --api-key 'your-google-api-key'
```

List supported models (these are the only models supported by SlideDeck AI):
```bash
slidedeckai --list-models
```

## Create a slide deck from JSON

If you already have the content of the slides, you can create the slide deck directly from JSON. No LLM is used, so a model, topic, or API key is not required:

```python
from slidedeckai.core import SlideDeckAI


content = {
    'title': 'Introduction to Python',
    'slides': [
        {
            'heading': 'Why Python?',
            'bullet_points': ['Easy to read', ['Simple syntax', 'Few symbols'], 'Many libraries'],
            'key_message': 'Python is a good first language',
        },
        {
            'heading': 'Lists and tuples',
            'bullet_points': [
                {'heading': 'List', 'bullet_points': ['Can be changed']},
                {'heading': 'Tuple', 'bullet_points': ['Cannot be changed']},
            ],
        },
        {
            'heading': 'Basic data types',
            'table': {
                'headers': ['Type', 'Example'],
                'rows': [['int', '42'], ['str', 'hello']],
            },
        },
    ],
}
pptx_path = SlideDeckAI().generate_from_json(content)
```

`generate_from_json` accepts a dictionary or a JSON string. From the command line, provide the path to a JSON file:

```bash
slidedeckai generate --json-file deck.json --output-path deck.pptx
```

A complete sample, with a slide of each kind, is in [`examples/sample_deck.json`](https://github.com/barun-saha/slide-deck-ai/blob/main/examples/sample_deck.json). To try it out from a clone of the repository:

```bash
slidedeckai generate --json-file examples/sample_deck.json --output-path sample_deck.pptx
```

The JSON has a `title` and a list of `slides`. Each slide has a `heading` and one of the following:

- `bullet_points`: a non-empty list of strings. Use a nested list for sub-points.
    - If all the items begin with `>>`, and there are three to six of them, they are shown as a step-by-step process.
    - If all the items begin with an icon name, e.g., `[[book]] Read more`, they are shown with icons.
    - If there are exactly two objects, each with a `heading` and `bullet_points`, they are shown in two columns.
- `table`: an object with `headers` and `rows`. All the cells must be strings.

A slide can also have a `key_message`, which is shown as a short summary on the slide, and `img_keywords`, which are used to search for an image. Both are optional strings.

A `ValueError` is raised if the content does not follow this format. To create the deck from the valid slides instead, pass `skip_invalid_slides=True` (or `--skip-invalid-slides` in the CLI). Each invalid slide is then left out with a warning. An error is still raised if the title or the list of slides is invalid, or if no slide is valid.
