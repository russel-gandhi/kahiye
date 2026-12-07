# Round 2 brief + rules (read from dashboard, 27 Nov 2026)

**Deadline: 30 Nov, 11:59 pm. One submission per team, final once verified.** A draft that's never submitted auto-submits at the deadline.

## The brief
- No common problem statement. Pick one of 5 themes (we're in **Healthcare access**). Extending the Round 1 idea is allowed.
- "The main task in your product is done by speaking." End users give input by voice.
- **One core flow that works end to end. Not a full product.** The full build happens at the finale.
- **Round 3 continues the same idea** you build in Round 2. Choose carefully.
- Round 1 is not scored; it only unlocked Round 2.
- Their suggested approach: judge the idea → design voice-first → build one narrow use case with a coding tool + Wispr Flow → **test with a few real users who finish the task unaided**.

## Required submissions
1. **Public GitHub repo**
   - `docker-compose.yml`; app exposed on a port (e.g. `3000:3000`), and that port must show **our app**, not a default page.
   - **Starts and shows its main screen with no secret keys and no `.env`.** Features needing a key show "key not set".
   - `.env.example` with placeholders for every variable. Never commit real keys.
   - **~300+ lines of our own code written during the hackathon.** A lightly changed starter template fails.
   - Must stay public until Round 3 ends if shortlisted.
   - Their tip: have a friend clone and `docker compose up` before submitting.
2. **YouTube demo**: public or unlisted, **≤ 3 minutes**, showing the product working. Vimeo/Drive links rejected.
3. **Pitch deck PDF** (≤ 30 pages, ≤ 10 MB). **They read the text, not the images.** Must cover:
   - Problem and solution
   - Who it's for + how many (addressable market)
   - What it depends on (voice providers, models, APIs) **and what happens if they get costly or stop working**
   - Launch plan: first users and growth
4. **Live link (optional)**: small bonus if it works; public URL, same prototype as repo, self-hosted.

## Not found
- The "How builds are evaluated" panel exists in the page code but isn't visible to us. **Ask on Discord** (https://discord.gg/ppB3sFzDBV) for the scoring rubric.
- Masterclass "From idea to prototype" (25 Nov, Rahul Mathur): missed; recording is on the dashboard.
