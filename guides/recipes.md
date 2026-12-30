# Get the recipes

The posts about Qdrant on this site use recipes in their examples. Some use a few recipes written by hand. Others search a set of 48,606 real ones. This guide loads that set into your own Qdrant, so you can try things yourself.

If you only want to type questions in a search page, use the [semantic search demo](semantic-recipes.md) instead.

## Load them into Qdrant

You need [uv](https://docs.astral.sh/uv/) and a running Qdrant. To start one with Docker (or Podman, with `podman` in place of `docker`):

```bash
docker run -d -p 127.0.0.1:6333:6333 qdrant/qdrant:v1.20.3
```

Then load the recipes:

```bash
uv run https://raw.githubusercontent.com/sachinfrayne/sachinfrayne.com/main/guides/recipes/get_recipes.py
```

This makes a collection called `all_recipes`. The first run downloads the recipes (77 MB) and their vectors (13 MB), and keeps them in `~/.cache/semantic-recipes`.

To use a Qdrant somewhere else, such as Qdrant Cloud, set `QDRANT_URL` first, and `QDRANT_API_KEY` if it needs a key.

## What each recipe has

| Field | What it is | Index |
|---|---|---|
| `title` | The name of the dish | |
| `description` | What the cook wrote about it. About 1,000 recipes have none. | |
| `minutes` | The time it takes, as a whole number | integer |
| `ingredients` | A list of names, without amounts | keyword |
| `tags` | A list, such as `vegetarian`, `thai`, or `desserts` | keyword |

The ID of each recipe is its ID on Food.com. The indexes are there so that you can filter on those fields.

Each recipe also has a vector with 384 numbers, made with the embedding model `BAAI/bge-small-en-v1.5`. To search with your own words, use the same model for your questions. The [semantic search demo](semantic-recipes.md) shows how.

## Try it

Paste these into the console at http://localhost:6333/dashboard.

Count the vegetarian recipes that take less than 30 minutes. The answer is 3,564:

```json
POST /collections/all_recipes/points/count
{
  "filter": {
    "must": [
      { "key": "tags", "match": { "value": "vegetarian" } },
      { "key": "minutes", "range": { "lt": 30 } }
    ]
  }
}
```

Find more recipes like recipe 1184, a Thai beef curry. This one needs no embedding model, because Qdrant uses the vector it already has:

```json
POST /collections/all_recipes/points/query
{
  "query": 1184,
  "limit": 5,
  "with_payload": ["title", "minutes"]
}
```

## Without Qdrant, or with another model

Get the script first:

```bash
git clone https://github.com/sachinfrayne/sachinfrayne.com
cd sachinfrayne.com/guides/recipes
```

| Command | What it does |
|---|---|
| `uv run get_recipes.py` | Loads the recipes into Qdrant |
| `uv run get_recipes.py --file recipes.jsonl` | Saves them in a file instead, one recipe per line, without vectors |
| `uv run get_recipes.py --delete` | Removes the `all_recipes` collection from Qdrant |

The file is a good start if you want to make your own vectors with another model.

## Where the recipes come from

The recipes were written by Food.com's users and belong to their owners. The script downloads them from a [public dataset on Hugging Face](https://huggingface.co/datasets/everyinfra/food-com-recipes-user-reviews), and none of their text is in this repository. The uploader marks the dataset CC BY 4.0, but did not write the recipes, so check [Food.com's terms](https://www.wbd.com/discovery-visitor-agreement/) before you use them for anything else.

The full dataset has more than 200,000 recipes. This set has the ones with at least two ratings and an average of four stars or more. The script also repairs small damage in the text, such as missing apostrophes in the titles.
