# Scintilla: physics you watch happen

Simulation Shorts (1080x1920, 30 fps, 10-20 s): one question, something moving in the first frame, the answer at the
end. No voice. The sound is made from the events of the simulation.

| File | What it is |
|---|---|
| `shorts/sNN_*.py` | one Short each: the simulation, the picture and the sound |
| `engine.py`, `light.c` | the light buffer (glow, trails), text, ffmpeg |
| `sound.py` | plucks, bells, pads and the channel's four-note motif |
| `plan.json` | title, description, pinned comment, date and time of every Short |
| `youtube.json` | the uploader's settings for this channel |
| `data/` | record of uploads (written by the uploader) |

Render here: `python -m scintilla.render s01_neutrons --out out` (needs ffmpeg, gcc, fonts-inter, numpy, pillow, opencv).
Render on GitHub: **Actions > scintilla-render**; the files go to the release `scintilla-shorts`.

## Uploads

**Actions > scintilla** uploads to the Scintilla channel with the same Google client as Timeslip Ramen and a sign-in of
its own. Commands: `check` (which channel the sign-in belongs to), `plan` (dry run), `upload`, `requeue`, `unschedule`.
It runs every night, and does nothing while `enabled` is false in `youtube.json`.

It can only act on the channel whose id is in `youtube.json` (`channel_id`): with no id, or a sign-in for another
channel, it stops before doing anything.

### Linking the channel (once)

1. Google Cloud console > Google Auth Platform > Clients > the uploader's web client. Copy the client ID. Google hides
   the old client secret, so choose **Add secret** and copy the new one. Leave the old one: Timeslip Ramen's uploader uses it.
2. <https://developers.google.com/oauthplayground> > gear icon: tick **Use your own OAuth credentials**, paste both,
   Access type **Offline**, Force prompt **Consent Screen**.
3. Step 1: type `https://www.googleapis.com/auth/youtube`, **Authorize APIs**, sign in and pick the **Scintilla** channel.
4. Step 2: **Exchange authorization code for tokens**, copy the **refresh token**. Treat it like a password.
5. This repository > Settings > Secrets and variables > Actions > New repository secret: `SCINTILLA_REFRESH_TOKEN`.
6. Actions > scintilla > Run workflow > `check`. It prints the channel's name and id; the id goes into `youtube.json`.
