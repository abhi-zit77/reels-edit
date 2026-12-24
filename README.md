# Reels Edit

**Windows and Codex edition.** This fork includes the complete style catalog, native Windows media tools, a PowerShell launcher, and a Remotion overlay workflow alongside HyperFrames. Start with the [Windows installation and editing guide](WINDOWS.md). The Mac installation below describes the upstream workflow.

The library contains 31 editing styles for Codex on Windows and the original [Claude Code](https://claude.com/claude-code) workflow on macOS. Give Codex footage or a brief and name the look you want. It uses every style in the matching category, assigns each contribution to a specific beat and keeps one focal graphic on screen at a time.

There are styles for talking to camera, podcast clips, faceless explainers and long YouTube videos.

## Install on Windows

Clone this fork and run the installer in PowerShell using 64-bit Python 3.11 or 3.12, Node 22+, Git for Windows, FFmpeg and ffprobe.

```powershell
git clone https://github.com/abhi-zit77/reels-edit
Set-Location reels-edit
.\install.ps1
.\reels.ps1 category list camera
```

## Install on macOS

You need a Mac, [Claude Code](https://claude.com/claude-code), [Node 22 or newer](https://nodejs.org), `ffmpeg`, `uv` and the Xcode command line tools.

```bash
xcode-select --install
brew install ffmpeg node uv
```

Then:

```bash
git clone https://github.com/ryansimmpson/reels-edit
cd reels-edit
./install.sh
```

That copies the skills into `~/.claude/skills`, sets up a Python environment in `~/.cache/reels-edit`, and installs the skills for [HyperFrames](https://hyperframes.heygen.com), the renderer the styles use.

Want only one or two styles? Name them. Anything they depend on comes along.

```bash
./install.sh giant-text-behind-head podcast-clip-styles
./install.sh --list
```

To update later, run `git pull` and `./install.sh` again. This replaces the installed copies, so keep your own changes somewhere else.

## Use it

Start Claude Code and say what you want in plain words. Name the style and the file:

> Edit ~/Movies/clip.mp4 in the giant-text-behind-head style

> Make a museum-poster-reel about how coffee got to Europe

> Turn ~/Movies/podcast.mp4 from 12:30 to 13:15 into a clip with podcast-clip-styles, the warm serif look

You can also type the skill's name as a command, like `/glass-ui-graphics`.

Claude will transcribe the clip, plan the scenes from what you say, build them, show you frames and render the final file. Projects go in `~/reels`. Set `REELS_HOME` to use another folder.

**Tips for a good result**
- For on-camera styles, start with a clip that is already cut: no retakes, no long pauses. A 4K file filmed wide (16:9) gives the most room to reframe.
- Leave some space above your head when you film. Most vertical styles put words there.
- Ask for a few still frames before the full render. Changes are much faster at that stage.
- Tell Claude your accent colour and font once at the start.

## The styles

### On camera, vertical (Reels, TikTok, Shorts)

| Skill | What it looks like |
|---|---|
| `split-screen-whiteboard` | You on the bottom half, a paper whiteboard on top that draws what you say |
| `numbered-list-overlay` | A numbered list builds above your head, one example card per item |
| `gradient-backdrop-explainer` | You cut out on a dark gradient, with simple diagrams and words behind you |
| `giant-text-behind-head` | One huge headline behind your head, twice, solid and outlined |
| `stacked-word-captions` | Tight stacks of bold white words above your head, with a slow constant zoom |
| `video-on-top-reaction` | Clips play on the top half while you talk underneath |
| `dark-spotlight-text` | You in a dark room with a soft spotlight and big quiet type |
| `glass-ui-graphics` | You in front of glass phones, tiles and orbs, one colour world per sentence |
| `big-word-app-cards` | One big word at a time with floating app cards |
| `scrapbook-collage` | Paper cutouts, tape and torn edges around you |
| `glowing-keywords` | Glowing words above your head and light trails that drop cards |
| `chrome-serif-text` | Large chrome serif words over a dark, filmic frame |
| `paper-pop-out` | You on a strip of warm paper with your head breaking out of the top |
| `demo-board-shorts` | You below, a clean board above that shows the steps of what you explain |
| `long-video-to-reels` | Finds the best moments in a long video and cuts them into captioned reels |

### Podcast clips

| Skill | What it looks like |
|---|---|
| `podcast-clip-styles` | Five looks for a clip of someone talking: warm serif, amber caps, cyan glow (wide), gold script and yellow caps (vertical) |

### Faceless

| Skill | What it looks like |
|---|---|
| `dreamy-landscape-explainer` | Soft dream landscapes with glass cards and a peach headline |
| `museum-poster-reel` | Old prints and museum objects moving through poster layouts |
| `paper-cutout-explainer` | Cut paper pictures on textured paper, told by a narrator |
| `clean-grey-explainer` | Light grey, calm, simple shapes and clear type |
| `product-launch-promo` | A fast launch video for an app or product |
| `feature-news-reel` | Explains a new feature with a rebuilt version of the screen |
| `faceless-broll-reel` | Your b-roll with bold list text on top |
| `narrated-motion-graphics` | A narrated motion graphics film from one idea |
| `saas-product-demo` | A software demo with a rebuilt interface and a moving cursor |

### YouTube, wide

| Skill | What it looks like |
|---|---|
| `youtube-split-captions` | Key words split on both sides of your head, chapter cards, screens in a window |
| `youtube-hook-intro` | A fast 20 to 40 second opening built from the best lines of the video |
| `flower-collage-intro` | A collage opening with flowers, paper and film burns |
| `youtube-full-edit` | A whole video: cuts, clean sound, animated figures over your footage |
| `youtube-broll-edit` | A whole video with clean cuts and b-roll cards |
| `youtube-simple-cuts` | A whole video with clean cuts and very little else |

Two helpers install by themselves when needed: `motion-toolkit` (the motion library) and `reels-shared` (transcripts, cutouts, safe-area check, picture maker, sounds).

## Pictures made for you (optional)

The styles can make their own pictures with an image model: cutouts, backgrounds and b-roll stills in the look of the style. Put one key in a file called `~/.config/reels-edit/.env`:

```
GEMINI_API_KEY=your-key
```

Get one from [Google AI Studio](https://aistudio.google.com/apikey). An [OpenAI key](https://platform.openai.com/api-keys) works too, as `OPENAI_API_KEY`. If Claude already has an image tool connected, it can use that instead.

Pictures cost money on your account, so Claude lists what it wants to make and asks first. Without a key, the styles use your own photos, free stock or drawings.

## Make it yours

- **Colours and fonts:** tell Claude, or change them at the top of the style's CSS. The default accent is orange.
- **Music and sounds:** this Windows kit includes the original sound effects and four Sound-generated instrumental beds. Swap in tracks you have a licence for. `reels-shared/SKILL.md` explains how.
- **Film burns:** also made in code. Real burn footage looks better. Drop yours in with the same file names.
- **Your own style:** copy a skill folder, rename it, and ask Claude to change the look. `docs/style.md` in most skills holds the rules.

## Good to know

- Windows cutouts use RVM, U²-Net and EfficientSAM. The Mac implementation uses Apple Vision. See the [Windows media notes](skills/reels-shared/windows/NATIVE-MEDIA.md) for tooling, quality checks and model sources.
- A 30 second reel with smooth motion can take several minutes or more to render.
- Your footage stays on your computer while editing and rendering. Claude reads the transcript and still frames to do its work. If you use an image model, your picture prompts (and any reference picture you choose) go to that service.
- `podcast-clip-styles` and `video-on-top-reaction` work with other people's clips. Use only footage you have the right to use.
- `dreamy-landscape-explainer` can make new landscapes with [Blender](https://www.blender.org), which is free and optional.

## Remove it

Delete the folders you installed from `~/.claude/skills` (each has a file called `.installed-by-reels-edit` inside), then `~/.cache/reels-edit`.

## Licence

The skills are [MIT](LICENSE). Bundled fonts and libraries keep their own licences, listed in [NOTICE.md](NOTICE.md). Product names and logos belong to their owners and are there only to show how a tool is named on screen.
