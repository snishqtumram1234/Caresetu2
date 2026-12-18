# Deploy on Render

The app runs in Docker (`Dockerfile` at the repository root). The official H2 pack is not in the repository:
the build downloads it from the official URL (`FULL_CODE/scripts/get_pack.py`).

## Steps

1. Push the repository to GitHub.
2. On https://dashboard.render.com: **New > Blueprint**, connect GitHub, pick the repository. Render reads
   `render.yaml` and asks for two values:
   - `CARESETU_REVIEWERS`: the reviewer PINs, `2580; 7391` (4-8 digits each; no names). Every staff page
     (paste, review, approve, sheet tools) asks for a PIN sign-in. Only PIN hashes are stored on the server.
     An older value with names (`Dr. Rao=2580`) still works: the names are ignored.
   - `ELEVENLABS_API_KEY`: optional, for the Hindi and English audio. Leave empty for no audio.
3. **Apply**. The first build takes a few minutes. The address is `https://<name>.onrender.com`; the QR on the
   fridge sheet uses it automatically (`RENDER_EXTERNAL_URL`).

## What to know

- **No reviewer PIN set = staff pages closed** to every visitor (403). Nothing opens by accident.
- `CARESETU_STAFF_PASSWORD` is no longer used (v2.26: PIN sign-in only). It can be deleted in the dashboard.
- **Free plan**: the app sleeps after 15 minutes without visits (the next visit waits about a minute) and
  **forgets approvals, family links and audio on every restart or deploy**: approve again after a restart.
  To keep them: a paid plan with a disk mounted at `/srv/outputs` (commented block in `render.yaml`).
- The offline translator and the Piper voice are not on the server (too big); the Hindi sheet is the same, and
  audio comes from ElevenLabs only, made by the family-link button. The family PIN is the discharge day and
  month (see README).
- Synthetic data only. Do not put real patient data on a public server.
