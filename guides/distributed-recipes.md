# Break and fix a Qdrant cluster

This guide goes with the post [Qdrant Is a Distribution Engine](https://sachinfrayne.com/blogs/qdrant-is-a-distribution-engine.html). You build a three-node cluster, load a few recipes, take a node away, and watch searches fail. Then you fix the collection and take the node away again, and this time nothing breaks.

There are two ways to follow along. Pick one:

- **On your machine**, with Docker or Podman. It's free, and you can stop nodes yourself.
- **On Qdrant Cloud**, with a three-node cluster. You don't run any servers, but you need a paid cluster, because the free tier has one node.

The requests are the same on both paths.

## What you need

**On your machine:**

- Docker with Docker Compose, or Podman with `podman compose`.
- The [docker-compose.yml](distributed-recipes/docker-compose.yml) file from this folder. It starts three Qdrant nodes that find each other and form a cluster.

**On Qdrant Cloud:**

- A Qdrant Cloud cluster with **3 nodes**. The smallest node size is enough. Billing is by the hour, so delete the cluster when you finish.
- A way to restart the cluster in steps 6 and 8: the restart option for your cluster in the Qdrant Cloud console, or the [Qdrant Cloud CLI](https://qdrant.tech/documentation/cloud-automation/cloud-cli/) (`qcloud`).
- Your cluster URL and a Database API key, for the search loop in step 6.

## How to send the requests

Each request has two parts: a line with the HTTP method and path, then the JSON body. Paste one request at a time into a console and run it:

- **On your machine:** open the Qdrant Web UI at <http://localhost:6333/dashboard> and go to **Console**.
- **On Qdrant Cloud:** open your cluster's dev tools console in the Qdrant Cloud console.

## Step 1: Start the cluster

**On your machine**, from the folder with `docker-compose.yml`:

```bash
docker compose up -d
```

With Podman, run `podman compose up -d` instead. Every `docker compose` command in this guide works the same way with `podman compose`.

**On Qdrant Cloud**, wait until the cluster shows as healthy in the console.

Then ask the cluster who is in it:

```http
GET /cluster
```

You should see three entries under `peers`, one for each node, and a `raft_info` block that names a leader. That leader is the node that coordinates changes to the cluster's layout, such as creating a collection. It is not in charge of your data.

If you see only one peer on your machine, wait a few seconds and ask again. The second and third nodes retry until the first one is ready.

## Step 2: Create a collection with one copy of everything

This collection is the broken thing. It has 6 shards spread over the 3 nodes, and only one copy of each shard (`replication_factor: 1`).

```http
PUT /collections/recipes
{
  "vectors": {
    "size": 4,
    "distance": "Cosine"
  },
  "shard_number": 6,
  "replication_factor": 1
}
```

## Step 3: Load the recipes

The vectors are tiny and written by hand, so you don't need an embedding model. Each one has four numbers: how spicy, how sweet, how quick, and how hearty the dish is, from 0 to 1. The cluster doesn't care what the numbers mean. It only decides where each point lives.

```http
PUT /collections/recipes/points?wait=true
{
  "points": [
    { "id": 1, "vector": [0.8, 0.2, 0.7, 0.4], "payload": { "title": "Green Curry with Tofu", "cuisine": "thai", "minutes": 25 } },
    { "id": 2, "vector": [0.9, 0.1, 0.9, 0.3], "payload": { "title": "Pad Kra Pao", "cuisine": "thai", "minutes": 15 } },
    { "id": 3, "vector": [0.0, 0.9, 0.3, 0.3], "payload": { "title": "Mango Sticky Rice", "cuisine": "thai", "minutes": 40 } },
    { "id": 4, "vector": [0.1, 0.2, 0.1, 0.9], "payload": { "title": "Beef Ragu", "cuisine": "italian", "minutes": 180 } },
    { "id": 5, "vector": [0.3, 0.0, 0.9, 0.3], "payload": { "title": "Pasta Aglio e Olio", "cuisine": "italian", "minutes": 15 } },
    { "id": 6, "vector": [0.0, 0.9, 0.5, 0.2], "payload": { "title": "Tiramisu", "cuisine": "italian", "minutes": 30 } },
    { "id": 7, "vector": [0.7, 0.1, 0.5, 0.7], "payload": { "title": "Chana Masala", "cuisine": "indian", "minutes": 35 } },
    { "id": 8, "vector": [0.6, 0.1, 0.1, 0.9], "payload": { "title": "Lamb Rogan Josh", "cuisine": "indian", "minutes": 120 } }
  ]
}
```

## Step 4: Search

Ask for something spicy and quick:

```http
POST /collections/recipes/points/query
{
  "query": [0.8, 0.1, 0.9, 0.3],
  "limit": 3,
  "with_payload": ["title"]
}
```

You should get Pad Kra Pao, Green Curry with Tofu, and Pasta Aglio e Olio. The node that received the request asked every shard for its best matches, merged the answers, and sent you the top three.

## Step 5: Read the shard map

```http
GET /collections/recipes/cluster
```

The answer comes from the node that received the request. `local_shards` are the shards on that node. `remote_shards` are the shards on other nodes, each with the `peer_id` of the node that holds it.

Count how often each `shard_id` appears across both lists. With `replication_factor: 1`, each one appears exactly once. Every shard lives on one node, and nowhere else.

## Step 6: Break it

**On your machine**, stop the third node:

```bash
docker compose stop qdrant-3
```

Run the search from step 4 again. It fails with an error like this one:

```text
Service internal error: 1 of 1 read operations failed:
  Service internal error: Tonic status error: code: 'The service is currently unavailable', ...
```

Some of the recipes live only on the node you stopped, and Qdrant won't hand you half an answer and call it complete. Writes fail too. Try loading recipe 1 again, and you get the same kind of error.

**On Qdrant Cloud**, you can't pull a plug, but you can restart the cluster. When every collection has one copy, Qdrant Cloud restarts all nodes at the same time. Start a search loop in a terminal, replacing the URL and key with your own:

```bash
while true; do
  curl -s -o /dev/null -w "%{http_code}\n" \
    -X POST "https://YOUR-CLUSTER-URL:6333/collections/recipes/points/query" \
    -H "api-key: YOUR_API_KEY" -H "Content-Type: application/json" \
    -d '{"query": [0.8, 0.1, 0.9, 0.3], "limit": 3}'
  sleep 1
done
```

While the loop runs, restart the cluster from the Qdrant Cloud console, or from a second terminal with the CLI:

```bash
qcloud cluster list
qcloud cluster restart <CLUSTER_ID> --wait
```

While the nodes restart, the loop prints `503` instead of `200`, for about half a minute. Press Ctrl+C to stop the loop when the restart finishes.

## Step 7: Fix it

The fix is a second copy of every shard, on a different node.

**On your machine**, start the third node again:

```bash
docker compose start qdrant-3
```

Then try the obvious fix, raising the replication factor on the existing collection:

```http
PATCH /collections/recipes
{
  "params": { "replication_factor": 2 }
}
```

Keep the `params` wrapper. If you put `replication_factor` at the top level, Qdrant still answers `true` but ignores it, and the collection info keeps saying 1.

Qdrant answers `true`, and `GET /collections/recipes` now shows `"replication_factor": 2`. But read the shard map from step 5 again. Nothing changed. Each shard still appears once. A self-hosted cluster doesn't add copies on its own. You either add each copy by hand (the [replicate_shard](https://qdrant.tech/documentation/scaling/distributed_deployment/#creating-new-shard-replicas) API, one call per shard) or recreate the collection. For six shards and eight recipes, recreating is quicker:

```http
DELETE /collections/recipes
```

```http
PUT /collections/recipes
{
  "vectors": {
    "size": 4,
    "distance": "Cosine"
  },
  "shard_number": 6,
  "replication_factor": 2
}
```

Then load the recipes again with the request from step 3.

**On Qdrant Cloud**, send the same `PATCH` request. Here it works: Qdrant Cloud notices the new replication factor and copies each shard to a second node in the background. For six small shards, that takes about a minute.

On either path, read the shard map again. Each `shard_id` now appears twice, on two different nodes.

## Step 8: Break it again

**On your machine**, stop the third node again:

```bash
docker compose stop qdrant-3
```

Run the search from step 4. It works, and you get the same three recipes. Load recipe 1 again: that works too.

Now read the shard map. The copies that lived on the stopped node are marked `Dead`. The cluster knows they missed a write. Start the node again:

```bash
docker compose start qdrant-3
```

Wait a few seconds and read the shard map once more. The dead copies are `Active` again. The node caught up on the writes it missed, without you doing anything.

**On Qdrant Cloud**, start the search loop from step 6 and restart the cluster again. This time Qdrant Cloud restarts the nodes one at a time, and the loop keeps printing `200`.

## Optional: How many nodes have to agree?

This part works on your machine only.

Searches and writes need a copy of each shard. Changes to the cluster's layout, such as creating a collection, need something else: more than half of the nodes have to agree. Qdrant uses the [Raft](https://raft.github.io/) protocol for this.

Stop one node:

```bash
docker compose stop qdrant-3
```

Create a throwaway collection:

```http
PUT /collections/scratch
{
  "vectors": {
    "size": 4,
    "distance": "Cosine"
  }
}
```

It works, because two of three nodes is a majority. It can take about 10 seconds. Now stop a second node:

```bash
docker compose stop qdrant-2
```

Create another collection, `scratch2`, with the same body. After about 10 seconds it fails:

```text
Service internal error: Waiting for consensus operation commit failed. Timeout set at: 10 seconds
```

One node out of three can't make decisions for the cluster on its own. The search from step 4 fails now too, because some shards had both of their copies on the two stopped nodes.

Bring both nodes back:

```bash
docker compose start qdrant-2 qdrant-3
```

Now list the collections:

```http
GET /collections
```

`scratch2` is there. The request timed out, but the change wasn't thrown away. It waited until enough nodes were back to agree on it, and then it went through. A timeout here means "not confirmed yet", not "no".

Remove both scratch collections:

```http
DELETE /collections/scratch
```

```http
DELETE /collections/scratch2
```

## Clean up

**On your machine:**

```bash
docker compose down
```

**On Qdrant Cloud**, delete the cluster in the Qdrant Cloud console, so it stops costing money.
