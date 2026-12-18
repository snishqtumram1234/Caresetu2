# Deploy on Render

The app runs in Docker (`Dockerfile` at the repository root). The official H2 pack is not in the repository:
the build downloads it from the official URL (`FULL_CODE/scripts/get_pack.py`).

## Steps

1. Push the repository to GitHub.
2. Make the first admin account **on your own computer** (asks username, role `admin`, password and PIN; none
   is shown): `python FULL_CODE/scripts/add_account.py --add`, then `python FULL_CODE/scripts/add_account.py
   --export`. Copy the long value it prints.
3. On https://dashboard.render.com: **New > Blueprint**, connect GitHub, pick the repository. Render reads
   `render.yaml` and asks for two values:
   - `CARESETU_ACCOUNTS`: the value from step 2 (hashes only: no password or PIN is in it). Every staff page
     (upload, review, approve, sheet tools, accounts) then needs a sign-in with username and password.
   - `ELEVENLABS_API_KEY`: optional, for the audio (Hindi and English with eleven_multilingual_v2, Telugu with
     eleven_v3, voice George). Leave empty for no audio.
4. **Apply**. The first build takes a few minutes. The address is `https://<name>.onrender.com`; the QR on the
   fridge sheet uses it automatically (`RENDER_EXTERNAL_URL`).

## What to know

- **No account set = staff pages closed** to every visitor (403), and `/setup` (first admin) does not open on
  a server. Nothing opens by accident.
- **Adding doctors and nurses:** sign in as the admin, open "Accounts" (top right), add them, then copy the
  `CARESETU_ACCOUNTS` value shown on that page into Render → Environment (and save). Without that step the new
  accounts are lost at the next restart. Remove an account the same way: remove it, then copy the value again.
- `CARESETU_REVIEWERS` (the old PIN-only sign-in) and `CARESETU_STAFF_PASSWORD` are no longer used. They can be
  deleted in the dashboard.
- **Free plan**: the app sleeps after 15 minutes without visits (the next visit waits about a minute) and
  **forgets approvals, family links and audio on every restart or deploy**: approve again after a restart.
  To keep them: a paid plan with a disk mounted at `/srv/outputs` (commented block in `render.yaml`).
- The offline translator and the Piper voice are not on the server (too big); the Hindi sheet is the same, and
  audio comes from ElevenLabs only, made by the family-link button. The family PIN is the discharge day and
  month (see README).
- Synthetic data only. Do not put real patient data on a public server.
