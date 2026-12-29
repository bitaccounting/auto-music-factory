# Auto Music Factory V2 — Real Footage Edition

A cloud-only, single-owner instrumental music studio. An original rule-based synthesizer, realistic genre-matched edited footage, audio-reactive visuals, rendering worker, password-protected dashboard, and direct YouTube Data API upload pipeline. No paid music API, AI subscription, sample library, Zernio account, or local laptop software required. GitHub stores the code and runs development tests; regular media production is performed by a dedicated cloud VM.

## Important before deployment

- **No public/default password.** Dashboard is bound only to loopback and requires HTTPS. Caddy terminates TLS. Password is chosen on the VM during install, stored as a salted PBKDF2 hash, and never committed. Authenticated previews, secure HttpOnly session cookies, CSRF and origin checks, login throttling, and password reset are included.
- **On a free eligible VM only.** Oracle Cloud Infrastructure's Always Free Ampere A1 allowance currently corresponds to 2 total OCPU and 12 GB RAM (check the current allowance in your own account). Capacity can be unavailable and idle free instances can be reclaimed. Most accounts require identity/credit-card verification. Do not upgrade to paid or enable paid resources if your budget is zero. A domain/subdomain you control is also required for HTTPS. The code can run on another compatible Ubuntu VM if OCI is unavailable.
- **GitHub Actions is CI only.** GitHub-hosted runners are restricted to work associated with the software project. Continuous unrelated YouTube video production should not be run on them. The source-only public repository (or private if you choose) and development test workflow do not contain credentials and do not generate commercial channel content.
- **Publishing is paused by default; the proposed scheduled visibility is public.** Generate and listen to samples first. Automation only begins after you connect the intended YouTube channel, approve samples, choose visibility, and explicitly enable it. Public publishing requires an explicit confirmation. No uploading or publication is performed by installing this software.
- **Original generative composition, not a trained music AI.** Every note and drum event is synthesized. Variations use distinct seeds, musical keys, chord progressions, motifs, arrangements, instruments, timing and art palettes. Internal structural signatures are compared with earlier generations; this is NOT a worldwide audio fingerprint database. It cannot guarantee uniqueness, copyright claim immunity, commercial quality, or monetization.
- YouTube may reject or limit mass-produced or repetitive content. Review creativity and listener value regularly, not just technical checks. Generated music is disclosed in metadata and synthetic-media status. Confirm that your intended audience is general/not specifically children before using public auto publishing. If the channel is child-directed, modify the audience declaration first.

## What runs on the server

* 10 style profiles: hip-hop, lo-fi, deep bass, EDM, relaxing piano, sleep, ambient, meditation, jazz and cinematic.
* 44.1 kHz stereo synthesis with envelopes, stereo pads, bass/drums, varied original motifs and fades.
* Internal composition similarity gate, peak/RMS check, video stream/duration verification, persistent SQLite production history.
* Genre-matched Pixabay stock video montage with original generated soundtrack, real-image thumbnail and a subtle waveform; 1080p 24fps H.264 + AAC 320 kbps target.
* Automatic metadata; YouTube OAuth + resumable video transfer + custom thumbnail attempt.
* Single background worker starts on boot; three daily production slots (08:00, 18:00, 22:00 Pakistan time), rotating style families. A job may complete and publish later than its start time; if the server is down past a two-hour slot window, it deliberately does not catch up in a burst.
* Rendering errors get at most one retry. Ambiguous uploads pause automation for manual review, rather than risk duplicate publication.

## Browser-only setup (one time)

### 1. Create free cloud instance

1. Visit https://www.oracle.com/cloud/free/ and sign in/create an eligible account. Do not upgrade to paid. Check the home region capacity and current Always Free limits. If the Always Free shape is unavailable, wait or use another genuinely eligible VM; do not choose a billable shape inadvertently.
2. In OCI Console, open **Cloud Shell** (the terminal is in your browser). Generate a server SSH key in Cloud Shell:
   ```sh
   ssh-keygen -t ed25519 -f ~/.ssh/amf -C "auto-music-factory"
   cat ~/.ssh/amf.pub
   ```
3. In Compute → Instances, create a dedicated Always Free eligible Ubuntu 24.04 (or compatible Ubuntu 22.04) instance. Prefer VM.Standard.A1.Flex and no more than the free allowance in your account (currently 2 OCPU, 12 GB RAM total on Free Tier). Use a boot volume within the Always Free storage limit. Paste the displayed **public** SSH key, not the private key. Use a public subnet with internet access and a public IPv4. Keep track of the instance's IP.
4. In the cloud network security rules, permit inbound TCP 80 and 443 for HTTPS certificate issuance and access, and SSH 22 only from the necessary management network. Do **not** expose port 8765 or the SQLite file. OCI Ubuntu images can also apply a host firewall: if HTTPS fails, inspect existing host firewall rules and allow TCP 80/443 without opening other ports. Never disable the firewall outright.
5. In your domain registrar/DNS dashboard, add an A record like `music.yourdomain.com` pointing to the VM public IP. Use a DNS-only record during initial Caddy setup, and remove conflicting A/AAAA records.

### 2. Upload and deploy without laptop installs

Download the ZIP in ChatGPT. In OCI Cloud Shell, use the browser upload menu to upload the ZIP (the transfer is only once). From Cloud Shell:

```sh
# Replace VM_IP and the actual archive path. OCI Ubuntu login is ubuntu.
scp -i ~/.ssh/amf Auto-Music-Factory-V2.zip ubuntu@VM_IP:~/
ssh -i ~/.ssh/amf ubuntu@VM_IP
# Everything after this line runs on the cloud VM.
sudo apt-get update && sudo apt-get install -y unzip
unzip Auto-Music-Factory-V2.zip
cd Auto-Music-Factory-V2
sudo bash deploy/install.sh music.yourdomain.com
```

Enter a **unique password of at least 16 characters** twice when prompted. Save it privately in your password manager. Do not reuse your Google or GitHub password. The installer creates system services and HTTPS config on the dedicated machine, and starts them. It is intended for a fresh VM and must not be used on an existing production web server. Verify your domain propagates and Caddy is serving a valid certificate before using the login:

```sh
sudo systemctl status amf-dashboard amf-worker caddy --no-pager
```

Visit `https://music.yourdomain.com`. Do not bypass certificate warnings. If the page is unavailable, verify DNS and both inbound cloud/network and local firewall rules, then inspect `sudo journalctl -u caddy -n 50 --no-pager`.

### 3. Store source on GitHub (recommended, optional for deployment)

Create a **public, source-only** empty GitHub repository named `auto-music-factory`. Extract the same ZIP in OCI Cloud Shell (not inside the server's data folder), then push source:

```sh
unzip Auto-Music-Factory-V2.zip
cd Auto-Music-Factory-V2
git init -b main
git add .
git commit -m "Initial Auto Music Factory"
git remote add origin https://github.com/YOUR-USERNAME/auto-music-factory.git
git push -u origin main
```

If prompted, use a fine-grained personal access token restricted to this repository with Contents write and Workflows write permission (workflow file is included), entering it at the password prompt. Do not paste tokens into Git URLs or files. Revoke the token after the one-time push if no longer needed. You may configure Git name/email first if required. Never commit server data, OAuth credentials or dashboard password hashes. The included CI checks short software test jobs only; do not replace them with scheduled media production. Public visibility lets others read the source and eligible public CI usage is free. It does not make scheduled content production compliant with GitHub-hosted runner terms. Never commit the data directory, media, rendered videos, credentials, upload logs, or preview links. Public source does not make the dashboard public: its password and tokens live on the server only.

### 4. Connect YouTube from the private dashboard

1. Use a Google account that owns/manages the intended music channel. At https://console.cloud.google.com/ create a project and enable **YouTube Data API v3**.
2. In Google Auth Platform / OAuth consent screen, configure your own app, contact and appropriate audience. For long-running access, a Google OAuth app left in Testing mode can issue refresh tokens that expire after seven days. Move it to the appropriate production state when eligible, complete any Google verification requirements applicable to your app, and understand that refresh tokens can still be revoked. Keep the app for your own authorized use.
3. Create an OAuth **Web application** client (not desktop) with this exact Authorized redirect URI:
   `https://music.yourdomain.com/oauth/callback`
4. Download the client JSON. On the studio's HTTPS dashboard, sign in and paste that JSON in the YouTube connection form. No credential belongs in GitHub. Click **Authorize YouTube**, grant permission, and select the intended YouTube channel. Verify the displayed title and channel ID, especially if your Google account owns multiple or brand channels.
5. The app stores credentials in owner-only files on the server, refreshes short-lived access tokens, verifies channel identity each time, and pauses automatic publishing on upload error. If OAuth fails after days/weeks, reconnect from the dashboard. Disconnecting in the dashboard removes local tokens but does not revoke the consent in Google Account; revoke there if desired.

YouTube's Nov 2026 update removed the old rule forcing unverified API uploads to private by default; check current project quota and account restrictions if that changes. The current default granular videos.insert quota is sufficient for 3 uploads/day, but YouTube channel/account posting limits, processing, rights checks, or other enforcement may differ. Custom thumbnails may require channel eligibility. A thumbnail failure does not retry or duplicate the upload.

### 5. Configure real footage (existing Pixabay key)

1. Sign in to the password-protected dashboard. In **Real-world video footage**, paste your existing free Pixabay API key. It is stored in an owner-only server file, not GitHub. If you do not have a key, get one through https://pixabay.com/api/docs/.
2. Each style automatically chooses relevant video searches and picks multiple different landscape clips. Relaxing/ambient use oceans, tropical beaches, lakes, forests and waterfalls; sleep uses moonlit coast, quiet night and rain; hip-hop/lo-fi use rainy city scenes, streets and night skylines; bass/EDM use road/race-track scenes, generic sports cars, city lights and tunnels. Jazz and cinematic have their own settings.
3. Clips are selected with a basic tag filter, capped downloads and a 24-hour query cache. They are trimmed, cropped, color-graded and edited, with soft transitions for slower moods and shorter cuts for bass. A lower-corner waveform reacts to the new audio. For longer videos, a multi-shot sequence loops; this is not a new unique visual scene every second. Original stock audio is ALWAYS discarded; only the separately synthesized music is used.
4. The system uses a recent clip-history exclusion list and credits the sources in the YouTube description. Avoid branded footage, identifiable copyrighted entertainment or racing broadcast footage. Tag filtering cannot verify every third-party right. Review sample visuals for license suitability and quality. The Pixabay Content License permits adaptations but has standalone distribution and other restrictions (https://pixabay.com/service/license-summary/). Do not upload raw stock clips as standalone content. No raw clips are committed or shared in the source repo.
5. Without a key, manual previews use procedural artwork for local smoke testing, but the scheduler refuses to generate and publish automatically. Insufficient matching or unique footage causes a failed job rather than uploading a low-quality procedural fallback. You must approve at least one sample using real footage before enabling the schedule. Live searches require a valid key, and provider limits or outages can stop generation. The free provider is not a guarantee of unrestricted use.

### 6. Quality approval and hands-free production

1. After saving the stock key, click **Create 4 genre samples** to queue 45-second hip-hop, bass, relaxing and sleep previews. Refresh the page to see status. Play them privately in the dashboard and assess sound/visual quality. Generate more full-duration previews if necessary.
2. Upload one private test to the intended channel if desired and verify in Studio. Confirm metadata, audio, thumbnail, account audience designation, and your music quality standards.
3. Set short duration (default 4 min) and long duration (default 20 min); choose private, unlisted or public uploads. Public is the proposed scheduled setting. Select public only when ready to publish unattended. Public automation starts only after the one-time explicit authorization; subsequent eligible daily jobs publish directly without manual review. Manual test uploads can be private. No Zernio is involved.
4. Click **Enable automation** and confirm sample quality. The worker then creates and uploads at the three slots daily while the cloud VM runs. It can be paused from a browser at any time; pausing blocks future scheduled uploads, but an upload already in progress cannot be recalled. No laptop needs to stay on.
5. Keep occasional checks on the channel's claims, quality, policy, server usage and storage. Successful upload deletes local rendered media to conserve disk; SQLite retains history. Ready/failed sample media can be discarded manually. Download any previews you wish to preserve first.

## Maintenance (only if needed)

On the VM via cloud shell/SSH:

```sh
sudo journalctl -u amf-worker -n 80 --no-pager
sudo journalctl -u amf-dashboard -n 40 --no-pager
sudo systemctl restart amf-worker
# Reset password/clear sessions; run in the installed application directory.
cd /opt/auto-music-factory
sudo -u musicfactory env AMF_DATA=/var/lib/auto-music-factory python3 -m musicfactory.admin music.yourdomain.com
```

Back up the source and the SQLite history periodically to a private protected location. Never upload `/var/lib/auto-music-factory` to GitHub: it holds OAuth credentials, upload information, preview media, and password hash. If VM is reclaimed, you'll need to restore/redeploy and reconnect YouTube. Never blindly retry an uncertain upload; check the channel in YouTube Studio first. In-progress jobs are recoverable on reboot, but an interrupted upload is held for review.

## Tests and limits

Local software tests are in `tests/`. They exercise all ten styles, similarity signatures, authentication, CSRF, logout, unauthorized media, schedule deduplication and an actual compressed video render. On a development machine:
```sh
PYTHONPATH=. python3 tests/security_and_schedule.py
PYTHONPATH=. python3 tests/smoke.py
PYTHONPATH=. python3 tests/all_genres.py
PYTHONPATH=. python3 tests/stock_render.py
```

Neither live OCI installation, actual YouTube OAuth, nor real uploads have been tested in the account. The first deployment, real Pixabay sample and optional private upload are necessary integration checks. The stock montage and source-audio stripping have been tested with generated offline visual fixtures, not with live Pixabay access. Music is synthesized sound, not a live instrumental performance or human-produced commercial master, and creative variety needs your ear. Audio checks measure basic quality only; no comprehensive mastering, music recognition, or rights clearance is represented. The dashboard serves one administrator, not a public multi-tenant service.

## Official references (checked December 29, 2026)

- Pixabay content license: https://pixabay.com/service/license-summary/
- Pixabay video API: https://pixabay.com/api/docs/

- GitHub Actions terms: https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features
- GitHub billing: https://docs.github.com/en/billing/concepts/product-billing/github-actions
- Oracle Always Free: https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm
- YouTube API quotas: https://developers.google.com/youtube/data/guides/quota_and_compliance_audits
- YouTube API policy change: https://developers.google.com/youtube/data/revision_history
- OAuth expiration notes: https://developers.google.com/identity/protocols/oauth2
- YouTube monetization policy: https://support.google.com/youtube/answer/1311392
