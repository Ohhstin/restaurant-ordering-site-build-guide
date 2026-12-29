# restaurant-ordering-site-build-guide

Olmo: a one-page pickup ordering site for a fictional Italian restaurant, in plain HTML, CSS and JavaScript. Each dish is a spinning top-down plate that labels its ingredients, rolls in and out, and flies into the cart.

This is a demo. Orders are not sent anywhere and nothing is charged.

## Run it

```
python3 -m http.server 8123
```

Then open http://localhost:8123. There is no build step, so any static host can serve this folder as it is.

## What is where

- `index.html`, `style.css`, `app.js`: the site. The menu, prices, tax rate and pickup hours are at the top of `app.js`; the accent colour is `--accent` in `style.css`.
- `images/`: the dish plates, currently 3D-rendered placeholders.
- `image-prompts.md`: prompts for replacing the placeholders with AI dish photos. New photos need new ingredient positions in `app.js`.
- `tools/`: the scripts that rendered the placeholder plates.
- `tests/order-flow.js`: browser checks for the order flow, motion and layout.
- `fonts/`: Bodoni Moda and Instrument Sans, both under the SIL Open Font License.
