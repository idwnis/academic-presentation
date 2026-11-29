# Rebuilding the sample images

1. `python3 evals/run.py --keep` builds the fixture deck, document and handouts. Note the work folder it prints.
2. Render the pages you want into `img/` (PyMuPDF, about 1000 px wide for slides and 700 px for pages). The names used now: `fa-1, fa-7, fa-8` (Persian deck), `en-1, en-2, en-4` (English deck, `export_slides.py deck-en/index.html`), `doc-1, doc-3` (doc-fa.pdf).
3. Screenshot each page at 2× with Chrome, for example:
   `chrome --headless=new --hide-scrollbars --force-device-scale-factor=2 --window-size=1600,920 --screenshot=../gallery.png file://$PWD/gallery.html`
   Sizes: gallery 1600×920, banner and banner-dark 1280×320, social 1280×640.
