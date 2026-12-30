# Search 48,606 recipes by meaning

This guide goes with the blog post [Qdrant Is a Semantic Engine](https://sachinfrayne.com/blogs/qdrant-is-a-semantic-engine.html). One command starts Qdrant, loads the recipes, and opens a search page in your browser.

## What you need

- Docker or Podman, installed and running.
- [uv](https://docs.astral.sh/uv/), to run the script. It installs the Python packages for you.
- An internet connection for the first run.

## Run it

```bash
uv run https://raw.githubusercontent.com/sachinfrayne/sachinfrayne.com/main/guides/semantic-recipes/semantic_recipes.py
```

Your browser opens with a text box. Type what you feel like, such as "a taste of that holiday in Bangkok", and press Enter. To stop, press Ctrl+C in the terminal.

The first run downloads Qdrant, the recipes (77 MB), their vectors (13 MB), and a small embedding model. After that it starts in a few seconds. The recipes and vectors are kept in `~/.cache/semantic-recipes`.

## What it does on your computer

- If nothing answers on port 6333, it starts Qdrant in a container called `semantic-recipes-qdrant`, and stops it again when you press Ctrl+C.
- If a Qdrant is already running there, it uses that one, and adds a collection called `semantic_recipes`. If you already have a collection with that name, rename it in the script first.
- To use a Qdrant server somewhere else, set `QDRANT_URL`.
- The search page is only visible on your own computer.

## More ways to run it

Get the folder first:

```bash
git clone https://github.com/sachinfrayne/sachinfrayne.com
cd sachinfrayne.com/guides/semantic-recipes
```

| Command | What it does |
|---|---|
| `uv run semantic_recipes.py` | Opens the search page |
| `uv run semantic_recipes.py "trick or treat"` | Asks one question in the terminal |
| `uv run semantic_recipes.py --post` | Runs the comparisons and searches in the blog post |
| `uv run semantic_recipes.py --delete` | Removes the recipes, and the Qdrant container if the script started it |

## Set up your own search

- **Use one model for everything.** Questions and recipes must go through the same model, because each model has its own map. When you want a different one, the docs show [two ways to switch without downtime](https://qdrant.tech/documentation/tutorials-operations/embedding-model-migration/).
- **Follow the model's instructions.** This one wants a short sentence in front of every question, and nothing in front of the recipes. See `INSTRUCTION` in the script.
- **Split long text.** This model reads up to 512 tokens, a few hundred words, and ignores the rest.
- **Let someone else run the model.** On Qdrant Cloud, [Cloud Inference](https://qdrant.tech/documentation/inference/cloud-inference/) turns your text into vectors for you.
- **Compare with everything, or use the index.** This demo asks Qdrant for an exact search, which compares the question with every recipe. With 48,606 recipes that takes about 4 ms. With millions, use the index, and check how much it misses: here, its first ten answers matched the exact ones 81% of the time with the default settings, and 91% with `hnsw_ef` set to 256.

## The files

- [semantic_recipes.py](semantic-recipes/semantic_recipes.py): the whole demo.
- [vectors.npz](semantic-recipes/vectors.npz): the vector of each recipe, so that you don't have to wait while your laptop makes 48,606 of them. Each number is rounded to one byte to keep the file small.

The recipes were written by Food.com's users and belong to their owners. This demo downloads them from a [public dataset on Hugging Face](https://huggingface.co/datasets/everyinfra/food-com-recipes-user-reviews), and none of their text is in this repository. The uploader marks the dataset CC BY 4.0, but did not write the recipes, so check [Food.com's terms](https://www.wbd.com/discovery-visitor-agreement/) before you use them for anything else.

The demo uses the recipes with at least two ratings and an average of four stars or more.

To load the same recipes into your own Qdrant and try other things with them, see [Get the recipes](recipes.md).

The results were measured with Qdrant 1.20.3. Your scores can differ in the second decimal.

## Things to try

- Describe a moment instead of a dish: "the first frost of the year", "movie night".
- Look for the limits: ask for something "without" an ingredient, or for a rare spice.
- Change `MODEL` or `text_of()`, and make the vectors again with `embed_all()`. It takes a while on a laptop.
