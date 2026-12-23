# Routing cache and input limits

After `pharaohs init`, the first route saves BM25 document statistics in `.pharaohs/router-index-v1.json`. Later processes reuse the index when the input metadata digest and cache format match. Every route still assesses the current task and reads current skill risk and compatibility metadata. Use `route --no-cache` for an independent comparison. Removing the cache is safe. It contains terms derived from local skills and belongs in the ignored project directory.

The cache digest detects accidental corruption. Treat the cache and its directory as trusted project data. An actor able to replace the cache and its digest can influence rankings. Use `--no-cache` when inspecting an untrusted project.

The CLI rejects assess and route inputs longer than 131,072 characters before evaluating them. The baseline and after benchmark use fresh processes on the same catalog, a warm-up followed by 15 timed samples, and a separate memory measurement with tracemalloc. Peak memory covers Python allocations.
