# /// script
# requires-python = ">=3.10"
# dependencies = ["qdrant-client", "pyarrow", "numpy"]
# ///
"""Load 48,606 real recipes into your own Qdrant, or save them in a file. See ../recipes.md.

    uv run get_recipes.py                        load them into Qdrant
    uv run get_recipes.py --file recipes.jsonl   save them in a file instead, one recipe per line
    uv run get_recipes.py --delete               remove them from Qdrant

It uses the Qdrant at http://localhost:6333. For another one, set QDRANT_URL, and QDRANT_API_KEY if it needs a key.
"""

import ast
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

import numpy as np
from pyarrow import parquet
from qdrant_client import QdrantClient, models

COLLECTION = "all_recipes"
URL = os.environ.get("QDRANT_URL", "http://localhost:6333")
FILES = Path.home() / ".cache" / "semantic-recipes"  # the semantic search demo uses the same downloads

# Recipes that people shared on Food.com, in a public dataset on Hugging Face. They are not part of this repository.
RECIPES = "https://huggingface.co/datasets/everyinfra/food-com-recipes-user-reviews/resolve/a4a0936ff5ecfa3146610c679421587280a99ca2/data/RAW_recipes.parquet"
# Which recipes to use, and the vector of each one, made with BAAI/bge-small-en-v1.5.
VECTORS = "https://raw.githubusercontent.com/sachinfrayne/sachinfrayne.com/main/guides/semantic-recipes/vectors.npz"


def fetch(url):
    """Download a file once, and use it again after that."""
    name = url.split("/")[-1]
    for place in (Path(__file__).parent.parent / "semantic-recipes", FILES):
        if (place / name).exists():
            return place / name
    print(f"Downloading {name}")
    FILES.mkdir(parents=True, exist_ok=True)
    part = FILES / f"{name}.part"
    urllib.request.urlretrieve(url, part)
    return part.rename(FILES / name)


def clean(text):
    return re.sub(r"\s+", " ", text or "").replace(" ,", ",").replace('""', '"').strip()


def read_recipes(ids):
    """The recipes with these ids. The dataset also has damaged rows, and their ids are not in the list."""
    wanted, recipes = set(ids), {}
    table = parquet.read_table(fetch(RECIPES), columns=["id", "name", "description", "minutes", "ingredients", "tags"])
    for row in table.to_pylist():
        number = int(row["id"]) if str(row["id"]).isdigit() else None
        if number in wanted and number not in recipes:
            recipes[number] = {
                "title": clean(row["name"]).capitalize().replace(" s ", "'s "),  # the dataset lost its apostrophes
                "description": clean(row["description"]),
                "minutes": int(row["minutes"]),
                **{key: ast.literal_eval(row[key].replace('""', '"')) for key in ("ingredients", "tags")},
            }
    return recipes


def save(path, ids):
    recipes = read_recipes(ids)
    with open(path, "x", encoding="utf-8") as file:  # "x" stops if the file already exists
        for number in ids:
            file.write(json.dumps({"id": number, **recipes[number]}, ensure_ascii=False) + "\n")
    print(f"Saved {len(ids):,} recipes in {path}")


def load(client, ids, vectors):
    if client.collection_exists(COLLECTION):
        count = client.count(COLLECTION).count
        if count == len(ids):
            return print(f"All {count:,} recipes are already in {COLLECTION}")
        sys.exit(f"There is already a collection called {COLLECTION}, with {count:,} points. If you don't need it, remove it with --delete, then try again.")
    recipes = read_recipes(ids)
    print(f"Loading {len(ids):,} recipes into {COLLECTION}")
    client.create_collection(
        COLLECTION, vectors_config=models.VectorParams(size=vectors.shape[1], distance=models.Distance.COSINE)
    )
    # The indexes come before the recipes, so that filters are fast from the start.
    client.create_payload_index(COLLECTION, "minutes", models.PayloadSchemaType.INTEGER)
    client.create_payload_index(COLLECTION, "tags", models.PayloadSchemaType.KEYWORD)
    client.create_payload_index(COLLECTION, "ingredients", models.PayloadSchemaType.KEYWORD)
    for start in range(0, len(ids), 1000):
        batch = ids[start : start + 1000]
        points = models.Batch(
            ids=batch, vectors=vectors[start : start + 1000].astype(float).tolist(), payloads=[recipes[i] for i in batch]
        )
        client.upsert(COLLECTION, points, wait=True)
    print(f"Done. {COLLECTION} has {client.count(COLLECTION).count:,} recipes")


def main():
    words = sys.argv[1:]
    if words and words != ["--delete"] and not (len(words) == 2 and words[0] == "--file"):
        sys.exit(__doc__)
    if words[:1] == ["--file"]:
        if Path(words[1]).exists():
            sys.exit(f"{words[1]} already exists")
        return save(words[1], np.load(fetch(VECTORS))["ids"].tolist())
    client = QdrantClient(url=URL, api_key=os.environ.get("QDRANT_API_KEY"), timeout=60, check_compatibility=False)
    try:
        client.get_collections()
    except Exception as error:
        sys.exit(f"Could not use the Qdrant at {URL}: {str(error).strip() or type(error).__name__}")
    if words:
        client.delete_collection(COLLECTION)
        return print(f"Removed {COLLECTION}")
    data = np.load(fetch(VECTORS))
    load(client, data["ids"].tolist(), data["vectors"])


main()
