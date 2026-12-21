# notebooks/

- `00_compile.ipynb` — canonical cloud compile. Streams the core bundle to ephemeral Colab disk, verifies hashes, compiles a 20k-neuron shard, copies only the compiled artifact to Drive scratch, and deletes the raw cache before exit.
- `10_baseline.ipynb` — Phase 1 gate in Colab: installs Rust, runs `scripts/ff.py test`, and performs the twin-run byte-identical check.

Kaggle fallback uses the same notebook with `--backend kaggle` selecting `/kaggle/input` mounts. Neither notebook writes raw source tables to persistent storage.
