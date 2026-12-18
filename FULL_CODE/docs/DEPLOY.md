# Deploy on Render

The app runs in Docker (`Dockerfile` at the repository root). The official H2 pack is not in the repository:
the build downloads it from the official URL (`FULL_CODE/scripts/get_pack.py`).

## Steps

1. Push the repository to GitHub.
2. On https://dashboard.render.com: **New > Blueprint**, connect GitHub, pick the repository. Render reads
   `render.yaml` and asks for three values:
   - `CARESETU_STAFF_PASSWORD`: a long password. Every staff page (paste, review, approve, sheet tools) asks
     for it; type any user name and this password. Family links (`/f/...`) do not ask for it.
   - `CARESETU_REVIEWERS`: reviewers and their PINs, `Dr. Rao=2580; Dr. Meena=7391` (PIN 4-8 digits).
     Only PIN hashes are stored on the server.
   - `ELEVENLABS_API_KEY`: optional, for the Hindi audio. Leave empty for no cloud audio.
3. **Apply**. The first build takes a few minutes. The address is `https://<name>.onrender.com`; the QR on the
   fridge sheet uses it automatically (`RENDER_EXTERNAL_URL`).

## What to know

- **No staff password set = staff pages closed** to every visitor (403). Nothing opens by accident.
- **Free plan**: the app sleeps after 15 minutes without visits (the next visit waits about a minute) and
  **forgets approvals, family links and audio on every restart or deploy**: approve again after a restart.
  To keep them: a paid plan with a disk mounted at `/srv/outputs` (commented block in `render.yaml`).
- The offline translator and the Piper voice are not on the server (too big); the Hindi sheet is the same, and
  audio comes from ElevenLabs only.
- Synthetic data only. Do not put real patient data on a public server.
