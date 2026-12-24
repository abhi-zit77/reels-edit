# Making pictures with an image model

Every style can make the pictures it needs. The style's `SKILL.md` says what to make and in what look.

## Which way

**Codex on Windows.** Use the connected ImageGen tool for newly illustrated B-roll. Build each prompt with the Windows guide's shot brief, register the returned file in the edit, then inspect it in the final crop. Use the keyed clients below only when the operator chooses that service. [Windows workflow](../../../WINDOWS.md)

1. **`tools/picture.py`**, when `picture.py check` says a key is ready. It uses the person's own Gemini or OpenAI key.
2. **An image tool already connected to Claude** (an MCP server for an image service). Ask it for the same shape, size and look, save the file in
   the project, and note it in `credits.json`.
3. **No model at all.** The person's own photos, free stock they have the rights to, or a drawing in SVG. Never stop an edit for a missing key.

To set up a key, the person puts one line in `~/.config/reels-edit/.env`. They add it themselves in a text editor; do not ask for it in chat, print it, or
put it in a project file.

```
GEMINI_API_KEY=...      from https://aistudio.google.com/apikey
OPENAI_API_KEY=...      from https://platform.openai.com/api-keys
```

## Steps

1. **List the pictures from the words.** One picture for the thing named in that sentence, nothing cleverer. Most reels need 3 to 8.
2. **Use the real thing first.** A product, app, website or company gets its real screenshot or logo. Generate only what has no source: a mood, an
   object, a place that is not a named place, a texture.
3. **Write one look** for the whole video and put it in `pictures.json`. Start from the look in the style's `SKILL.md`. The same look sentence on every
   picture is what makes them a set.
4. **Show the list and ask.** `picture.py batch pictures.json` prints what it would make and sends nothing. Say how many pictures it is and that it costs
   money on their account. Run it with `--yes` only after they agree.
5. **Look at every file** at full size: hands, garbled lettering, extra parts, the wrong object, a cropped subject. Redo a bad one with a clearer prompt
   and `--force`, and say so, because each try costs too.
6. **Place it** like any other image, and check it in a snapshot.

```json
{"look": "vintage printed photograph, halftone grain, slightly faded ink", "size": "2K", "folder": "assets/img",
 "pictures": [
  {"file": "bike.webp", "prompt": "a road bike on a repair stand, side view", "cutout": true, "rim": 12},
  {"file": "shop.jpg", "prompt": "a small bicycle workshop at dusk, seen from the street", "shape": "9:16"}]}
```

## Prompts that work

- Subject, view, light, then what must stay empty: "a brass telescope, three-quarter view, soft light from the left, empty space above for text".
- Several views of one thing: make the first, then pass it with `--ref` for the others.
- The tool adds "no text, no logos, no recognisable person" by itself. Words belong in the edit, not in the picture. `--allow-text` turns that off.
- 9:16 fills a vertical frame, 16:9 a wide one, 1:1 or 4:3 a card. `--cutout` is for anything that floats.

## Rules

- Never make a real person's face, and never put a generated face next to a real person's name. The speaker is always the real footage.
- Do not pass off a generated picture as proof: no fake screenshots, results, reviews, news photos or before-and-afters.
- Never send private pictures (clients, family, screens with data) as `--ref` without asking.
- Some platforms ask for a label on realistic AI pictures. Tell the person which pictures were generated: `credits.json` has the list.
