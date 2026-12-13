# My taste (the human's own references)

These outrank the direction library, the scoring anchors and the agent's preferences. Seeded from the owner's message on 2026-11-25. The owner's reaction to the first Photo Tells build: "looks like a baby drawing". They pointed to the ChatGPT web interface and the Kiro interface as the quality bar.

Format for each reference (the stage 2 gate needs at least 3 lines like this):
`- <url or image path> | Likes: <what> | Dislikes: <what>`

## References
- taste/mine/chatgpt-web.png (chatgpt.com) | Likes: one centred input is the whole product; consistent line icons with labels; black pill and outlined pill buttons; huge calm whitespace; a single plain heading; nothing decorative; soft shadow on the input only | Dislikes: n/a, this is the bar
- taste/mine/kiro-site.png (kiro.dev) | Likes: the real product UI shown at high fidelity as the hero, inside a large rounded tinted panel; a proper mascot that appears consistently; one accent colour (purple) on primary buttons; clear type hierarchy; the install command shown as a real control | Dislikes: n/a, this is the bar
- taste/mine/kiro-docs.png (kiro.dev/docs) | Likes: tinted page with a big rounded content container; white cards with generous padding and a circular arrow affordance; small uppercase section labels in the sidebar; consistent type and spacing | Dislikes: n/a, this is the bar

## What "good" means to me
Looks like a shipped product from a funded team: consistent icons, one spacing scale, one radius scale, real or realistic content, a clear primary action on the first screen, and a real image or interface where a picture is needed.

## What "bad" means to me
Looks hand-made or childish: flat doodle illustrations drawn by the model (the bike, the reaper), decoration instead of interface, plain page with a tiny example, actions below the fold.

## Notes for builders and evaluators
- Compare every screen side by side with these images at the same viewport (1366x625 and 390x760). If it visibly looks less finished, `design` is at most 3 whatever else is true.
- Do not hand-draw illustrations in SVG. Use a real icon set (Lucide), real photographs, or assets the humans supply.
- Concrete targets for Photo Tells are in `kiroween-2026/design-targets/` (two mockups the owner can choose between).
