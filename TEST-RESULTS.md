# Verification — December 29, 2026

- PASS: 10 distinct genre audio profiles rendered to stereo 44.1 kHz WAV; basic peak and RMS gate passed for each tested 12-second excerpt.
- PASS: deterministic seed reproducibility and structural self-similarity check.
- PASS: actual 12-second H.264 720p/AAC video render and ffprobe verification.
- PASS: actual 45-second deep-bass 1920×1080 H.264/AAC render and ffprobe verification: 45.0 seconds, audio peak 0.64362, RMS 0.13495, zero clipped samples measured before encoding. Frame at 20 seconds visually inspected; artwork, title and waveform visible.
- PASS: unauthorized dashboard and media requests redirect to login; wrong password rejected; cross-origin form request and missing CSRF rejected; successful login uses Secure, HttpOnly and SameSite cookies; logout invalidates session.
- PASS: publishing paused by default; enabling without connected channel/sample is rejected; simulated schedule creates one job per slot, no duplicates.
- PASS: Python compilation and deployment bash syntax.
- NOT RUN: actual OCI provision, Caddy certificate issuance, live channel authorization, real API uploads, monetization eligibility, long-form listen-through or true copyright fingerprint comparison. Test the deployment and a private video before enabling automatic public uploads.

## V2 — real footage mode
- PASS: offline editing test created two generated movement fixtures with source audio; FFmpeg trimmed/graded/concatenated the visual shots and removed both source audio streams.
- PASS: final mixed original instrumental, subtle waveform, edited footage, thumbnail, credits, H.264/AAC, and exact 12-second duration verified at 640×360.
- PASS: protected route, CSRF, session revocation, schedule idempotency, public scheduling paused by default and real-footage configuration prerequisite.
- PASS: existing procedural preview and audio/video smoke test after V2 changes.
- NOT RUN: live Pixabay queries/downloads (a valid owner-supplied key is required), actual stock scene suitability, cloud speed, live direct YouTube authorization/publication. Real stock footage is mandatory for automated jobs and no fallback is uploaded.
