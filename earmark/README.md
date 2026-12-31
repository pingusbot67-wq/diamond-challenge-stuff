# Earmark prototypes

**Website: https://earmark-headphones.netlify.app** (its files are in `site/`)

Three easy-to-build prototypes of Earmark, headphones that keep the sounds that matter.
Nothing here has been built or tested yet. Have someone qualified check a design before anyone wears or uses it.

| Prototype | Open the 3D demo and build guide | Files |
|---|---|---|
| Clip-On | https://claude.ai/artifact/WM8auS7xaKgwKzyCRXFYSv | `earmark-clip-on.step`, `earmark-clip-on-print.3mf` |
| Sound Deck | https://claude.ai/artifact/N3hWbCF5NSp7APZDnvDkNp | `earmark-sound-deck.step`, `earmark-sound-deck-templates.pdf`, `sound-deck-label-sheet.pdf` |
| Headset | https://claude.ai/artifact/D18TWw7hp3q5KLkaUm471x | `earmark-headset.step`, `earmark-headset-print.3mf` |

- `.step` is the full CAD model. It opens in Fusion, Onshape, FreeCAD and SolidWorks.
- `.3mf` opens in a 3D printer's app, ready to slice.
- Print the PDFs at 100% size.

Always use a volume-limiting cable (85 dB type), and check the loudest level with a sound meter before a child wears one.

## Sound demo

`audio-demo/index.html` is a before and after demo. Open it in any browser; it needs no internet except for its font.
`audio-demo/earmark-before-after.mp3` is a 14-second clip: the first 7 seconds are the noisy room, the rest is with Earmark on.

It uses the trained [Semantic Hearing](https://github.com/vb000/SemanticHearing) model from the University of Washington on computer-made mixes. Sound credits are at the bottom of the page.
