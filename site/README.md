# DocPress site

Run `python3 site/build.py` from the repository root with Python 3.10 or newer. The generator reads the Cli-craft manifest, site copy, example and setup guides. It writes a static bilingual GitHub Pages project into `_site/`.

For a local preview, serve that directory under the repository path.

```sh
preview=$(mktemp -d)
ln -s "$PWD/_site" "$preview/doc-compression-skill"
python3 -m http.server 8080 --bind 127.0.0.1 --directory "$preview"
```

Open [the preview](http://127.0.0.1:8080/doc-compression-skill/). English and Spanish pages each have a canonical URL. JavaScript selects the Spanish version for Spanish browsers, remembers an explicit language choice and copies the prompt. The text and navigation also work with JavaScript disabled.

The illustrations were generated for DocPress with OpenAI image generation. Fraunces and Source Sans 3 are served locally under the licenses in assets.
