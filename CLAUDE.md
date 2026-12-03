# hosted: notes for Claude sessions

This repository hosts small personal web projects for the owner (GitHub user UntotaufUrlaub), one folder each, served by GitHub Pages from `main` at `https://untotaufurlaub.github.io/hosted/<folder>/`.

- **Read the project's own `README.md` first.** It holds the idea, every feature rule, the data model, the code map, the constraints and the decisions already made (including rejected ideas). For Crate that's [`crate/README.md`](crate/README.md).
- Projects are single static files with no build step and no server; the owner chose "no server". Don't add backends.
- **Deploy = commit and push to `main`.** The owner can't see the working copy; they check the version label in the app, so bump it with every change.
- Run the project's tests before pushing (`crate/tests/`), and update the README when behaviour changes.
- The owner uses the apps on Android in Brave. Keep UI changes phone-first (360 px wide, 44 px touch targets).
- New project: add a folder, link it in `index.html` (the start page) and in `README.md`.
