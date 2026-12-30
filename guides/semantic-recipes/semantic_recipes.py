# /// script
# requires-python = ">=3.10"
# dependencies = ["qdrant-client", "fastembed", "pyarrow", "numpy"]
# ///
"""Search 48,606 real recipes by meaning, in your browser. See ../semantic-recipes.md.

    uv run semantic_recipes.py                      open the search page
    uv run semantic_recipes.py "I'm nursing a cold" ask one question here in the terminal
    uv run semantic_recipes.py --post               run the searches in the blog post
    uv run semantic_recipes.py --delete             remove the recipes, and Qdrant if this script started it

It starts Qdrant with Docker or Podman, unless one is already running. To use another server, set QDRANT_URL.
"""

import ast
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
from fastembed import TextEmbedding
from pyarrow import parquet
from qdrant_client import QdrantClient, models

MODEL = "BAAI/bge-small-en-v1.5"
# This model wants an instruction in front of a question, but not in front of a recipe.
INSTRUCTION = "Represent this sentence for searching relevant passages: "
COLLECTION = "semantic_recipes"
CONTAINER, IMAGE = "semantic-recipes-qdrant", "docker.io/qdrant/qdrant:v1.20.3"
# Compare the question with every recipe. With this many it takes a few milliseconds, and nothing is missed.
# With millions, leave this out and let Qdrant use its index.
EVERY_RECIPE = models.SearchParams(exact=True)
URL = os.environ.get("QDRANT_URL", "http://localhost:6333")
FILES = Path.home() / ".cache" / "semantic-recipes"

# Recipes that people shared on Food.com, in a public dataset on Hugging Face. They are not part of this repository.
RECIPES = "https://huggingface.co/datasets/everyinfra/food-com-recipes-user-reviews/resolve/a4a0936ff5ecfa3146610c679421587280a99ca2/data/RAW_recipes.parquet"
# The vector of each recipe, made with MODEL. Making them yourself takes a while: see embed_all().
VECTORS = "https://raw.githubusercontent.com/sachinfrayne/sachinfrayne.com/main/guides/semantic-recipes/vectors.npz"

client = QdrantClient(url=URL, timeout=60, check_compatibility=False)
model = TextEmbedding(MODEL)
one_at_a_time = threading.Lock()


def is_running():
    try:
        client.get_collections()
        return True
    except Exception:
        return False


def start_qdrant():
    """Start Qdrant in a container. Returns the program that runs it, or None if Qdrant was already there."""
    if is_running():
        return None
    help_text = f"No Qdrant at {URL}. Start Docker or Podman and try again, or run: docker run -p 6333:6333 qdrant/qdrant"
    if "QDRANT_URL" in os.environ:
        sys.exit(f"No Qdrant at {URL}.")
    for program in filter(shutil.which, ("docker", "podman")):
        run = lambda *words: subprocess.run([program, *words], stderr=subprocess.PIPE, stdout=subprocess.DEVNULL).returncode == 0
        print("Starting Qdrant (the first time, this downloads it)")
        if run("start", CONTAINER) or run("run", "-d", "--name", CONTAINER, "-p", "127.0.0.1:6333:6333", IMAGE):
            for _ in range(60):
                if is_running():
                    return program
                time.sleep(0.5)
    sys.exit(help_text)


def fetch(url):
    """Use the file next to this script if it is there. Download it once if it is not."""
    name = url.split("/")[-1]
    for place in (Path(__file__).parent, FILES):
        if (place / name).exists():
            return place / name
    print(f"Downloading {name}")
    FILES.mkdir(parents=True, exist_ok=True)
    part = FILES / f"{name}.part"
    urllib.request.urlretrieve(url, part)
    return part.rename(FILES / name)


def clean(text):
    return re.sub(r"\s+", " ", text or "").replace(" ,", ",").strip()


def read_recipes(ids):
    """The rated recipes. The dataset has damaged rows, and their ids are not in the vectors file."""
    wanted, recipes = set(ids), {}
    table = parquet.read_table(fetch(RECIPES), columns=["id", "name", "description", "minutes", "ingredients", "tags"])
    for row in table.to_pylist():
        number = int(row["id"]) if str(row["id"]).isdigit() else None
        if number in wanted and number not in recipes:
            lists = {k: ast.literal_eval(row[k].replace('""', '"')) for k in ("ingredients", "tags")}
            recipes[number] = {"title": clean(row["name"]).capitalize(), "description": clean(row["description"]),
                               "minutes": int(row["minutes"]), **lists}
    return recipes


def text_of(recipe):
    """What the model read for each vector: the title, what the cook wrote about it, the tags, and the ingredients."""
    tags = ", ".join(t.replace("-", " ") for t in recipe["tags"] if t not in SORTING_TAGS)
    return f"{recipe['title']}. {recipe['description'][:400]} {tags[:350]}. Made with {', '.join(recipe['ingredients'])[:250]}."


# Tags that only sort the recipes on the site, and say nothing a person would search for.
SORTING_TAGS = {
    "preparation", "time-to-make", "course", "main-ingredient", "dietary", "occasion", "cuisine", "low-in-something",
    "equipment", "number-of-servings", "taste-mood", "presentation", "free-of-something", "high-in-something",
    "technique", "3-steps-or-less", "healthy-2", "seasonal", "condiments-etc", "oamc-freezer-make-ahead",
}


def embed_all(recipes):
    """How the vectors were made. Call it in load() instead of reading them, if you change MODEL or text_of()."""
    return np.array(list(model.embed([text_of(r) for r in recipes])))


def load():
    data = np.load(fetch(VECTORS))
    ids, vectors = data["ids"].tolist(), data["vectors"]
    if client.collection_exists(COLLECTION):
        if client.count(COLLECTION).count == len(ids):
            return
        client.delete_collection(COLLECTION)
    print(f"Loading {len(ids):,} recipes into Qdrant")
    recipes = read_recipes(ids)
    client.create_collection(
        COLLECTION, vectors_config=models.VectorParams(size=vectors.shape[1], distance=models.Distance.COSINE)
    )
    for start in range(0, len(ids), 1000):
        batch = ids[start : start + 1000]
        points = models.Batch(
            ids=batch, vectors=vectors[start : start + 1000].astype(float).tolist(), payloads=[recipes[i] for i in batch]
        )
        client.upsert(COLLECTION, points, wait=start + 1000 >= len(ids))


def search(question, limit=10):
    with one_at_a_time:
        vector = next(model.embed([INSTRUCTION + question])).tolist()
    start = time.perf_counter()
    hits = client.query_points(COLLECTION, query=vector, limit=limit, search_params=EVERY_RECIPE, with_payload=True).points
    took = round((time.perf_counter() - start) * 1000)
    recipes = [{**hit.payload, "score": round(hit.score, 2)} for hit in hits]
    for recipe in recipes:
        # The dataset lost the apostrophes in its titles, and doubled the quotes in its text.
        recipe["title"] = recipe["title"].replace(" s ", "'s ")
        recipe["description"] = recipe["description"].replace('""', '"')
    return recipes, took


def ask(question):
    recipes, took = search(question, limit=5)
    print(f"\n{question}")
    for recipe in recipes:
        print(f"  {recipe['score']:.2f}  {recipe['title']}")
    print(f"  found among {client.count(COLLECTION).count:,} recipes in {took} ms")


PAIRS = [
    ("The film was great", "I really enjoyed the movie"),
    ("Are you going to eat that apple?", "This pear is delicious"),
    ("Are you going to eat that apple?", "I bought a new Apple computer"),
]
QUESTIONS = [
    # What meaning is good at
    "a taste of that holiday in Bangkok",
    "I'm nursing a cold",
    "a feast from Marrakech",
    "dinner like in Bombay",
    # Where it stops
    "dinner without meat",
    "pasta without cheese",
    "a recipe with fenugreek",
    "a recipe with asafoetida",
    "my wifi is slow",
]


def post():
    for a, b in PAIRS:
        x, y = model.embed([a, b])
        print(f"{x @ y:.2f}  {a}  /  {b}")
    for question in QUESTIONS:
        ask(question)


PAGE = """<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Search recipes by meaning</title>
<style>
  * { box-sizing: border-box }
  body { margin: 0; background: #f7f6f2; color: #1c1917; font: 16px/1.5 system-ui, sans-serif }
  main { max-width: 720px; margin: 0 auto; padding: 48px 16px 80px }
  h1 { margin: 0; font-size: 30px; letter-spacing: -.02em }
  p { margin: 4px 0 }
  .soft, summary { color: #6b6560; font-size: 14px }
  input { width: 100%; margin: 20px 0 12px; padding: 14px 16px; font: inherit; font-size: 19px; border: 1px solid #d6d0c6; border-radius: 12px }
  button { margin: 0 6px 8px 0; padding: 5px 13px; font: inherit; font-size: 14px; color: inherit; background: #fff; border: 1px solid #d6d0c6; border-radius: 999px; cursor: pointer }
  :focus-visible { outline: 2px solid #4f46e5; outline-offset: 2px }
  article { margin: 10px 0; padding: 14px 16px; background: #fff; border: 1px solid #e2ded6; border-radius: 12px }
  h2 { display: flex; justify-content: space-between; gap: 12px; margin: 0; font-size: 18px }
  h2 span { color: #6b6560; font-weight: 400; font-size: 15px }
  summary { cursor: pointer }
</style>
<main>
  <h1>What would you like to cook?</h1>
  <p class="soft">Say it in your own words. Qdrant looks for what you mean among 48,606 recipes.</p>
  <form><input aria-label="What would you like to cook?" placeholder="a taste of that holiday in Bangkok" autocomplete="off" autofocus></form>
  <p class="soft">Close in meaning</p><div id="good"></div>
  <p class="soft">Close is not always right</p><div id="stops"></div>
  <p class="soft" id="info" role="status">&nbsp;</p>
  <div id="recipes"></div>
</main>
<script>
  const examples = EXAMPLES, input = document.querySelector("input"), info = document.getElementById("info"), list = document.getElementById("recipes")
  const add = (parent, tag, text) => { const e = document.createElement(tag); e.textContent = text; parent.append(e); return e }
  let latest = 0
  for (const group in examples) for (const question of examples[group])
    add(document.getElementById(group), "button", question).onclick = () => { input.value = question; search() }
  document.querySelector("form").onsubmit = event => { event.preventDefault(); search() }
  async function search() {
    const question = input.value.trim(), mine = ++latest
    if (!question) return
    info.textContent = "Searching"
    let answer
    try { answer = await (await fetch("/search", { method: "POST", body: JSON.stringify(question) })).json() }
    catch { answer = { error: "The demo has stopped. Start it again in the terminal." } }
    if (mine !== latest) return
    list.replaceChildren()
    info.textContent = answer.error || `The nearest ${answer.recipes.length} of 48,606 recipes, found in ${answer.took} ms`
    for (const recipe of answer.recipes || []) {
      const card = add(list, "article", "")
      add(add(card, "h2", recipe.title), "span", recipe.score.toFixed(2))
      add(card, "p", recipe.description)
      const more = add(card, "details", "")
      add(more, "summary", "Ingredients")
      add(more, "p", recipe.ingredients.join(", "))
    }
  }
</script>
</html>"""


class Page(BaseHTTPRequestHandler):
    def reply(self, kind, body, status=200):
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.end_headers()
        self.wfile.write(body.encode())

    def do_GET(self):
        if self.path != "/":
            return self.reply("text/plain", "Not found", 404)
        examples = json.dumps({"good": QUESTIONS[:4], "stops": QUESTIONS[4:]})
        self.reply("text/html", PAGE.replace("EXAMPLES", examples, 1))

    def do_POST(self):
        try:
            question = json.loads(self.rfile.read(min(int(self.headers["Content-Length"]), 5000)))
            recipes, took = search(str(question))
            self.reply("application/json", json.dumps({"recipes": recipes, "took": took}))
        except Exception as error:
            self.reply("application/json", json.dumps({"error": f"That did not work: {error}"}), 500)

    def log_message(self, *_):
        pass


def open_page():
    try:
        server = ThreadingHTTPServer(("127.0.0.1", 8765), Page)
    except OSError:  # something else uses that port, so take any free one
        server = ThreadingHTTPServer(("127.0.0.1", 0), Page)
    address = f"http://localhost:{server.server_port}"
    print(f"Open {address} if your browser does not open by itself. Press Ctrl+C here to stop.", flush=True)
    webbrowser.open(address)
    server.serve_forever()


def main():
    words = " ".join(sys.argv[1:])
    started_by = start_qdrant()
    try:
        if words == "--delete":
            client.delete_collection(COLLECTION)
            if started_by:
                subprocess.run([started_by, "rm", "-f", "-v", CONTAINER], stdout=subprocess.DEVNULL)
            return print("Removed")
        load()
        if words == "--post":
            post()
        elif words:
            ask(words)
        else:
            open_page()
    except KeyboardInterrupt:
        print()
    finally:
        if started_by and words != "--delete":
            print("Stopping Qdrant. Your recipes are kept for next time.")
            subprocess.run([started_by, "stop", CONTAINER], stdout=subprocess.DEVNULL)


main()
