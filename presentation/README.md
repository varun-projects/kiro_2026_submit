# Presentation

| File | Contents |
|---|---|
| `slides.tex` | Beamer slides, 22 frames, 16:9 |
| `narrative.md` | What to say on each slide, background, live demo script, likely questions, sources |
| `make_figures.py` | Builds `figures/*.png` from the project's data and scoring code (PIL + PyMuPDF) |
| `figures/` | Hexagon maps, routing and rank-shift charts, PDF brief previews |

Build:

```
python make_figures.py     # from this folder; needs local_app/data/sample (created by local_app/app.py on first start)
pdflatex slides.tex        # run twice
```

`slides.tex` uses only standard packages (beamer, tikz, graphicx, booktabs, lmodern). It has not been compiled here.
