# adapters/notebook — Markdown/notebook adapter (fifth adapter)

Renders the current engine frame as a Markdown block with an ASCII density
heatmap, metrics table, and event tail. Useful in Jupyter/Colab cells and as the
worked example in `docs/ADAPTERS.md`.

```bash
python -m adapters.notebook --config params/fluidfly-1.0.json --ticks 50
```

`MarkdownRenderer` conforms to `ports.renderer.Renderer` and is exercised by the
port conformance kit. It uses only ports and core public APIs; no core edits.
