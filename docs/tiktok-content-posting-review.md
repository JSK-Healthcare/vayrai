# TikTok Content Posting API review — recording checklist
Status: engineering implementation and isolated tests only; no live demonstration or review submission is certified by this document.

## Scope and controls
- Login Kit / user.info.basic: demonstrate account verification in JSK Healthcare's authorised sandbox workspace.
- video.publish: show the separate consent grant, account identity, preview, caption, privacy selector (Only me in sandbox), interaction/disclosure controls and explicit approval. Send only an original, rights-cleared test video with user authorisation, then check actual PUBLISH_COMPLETE and the private TikTok profile.
- video.upload: demonstrate the independent grant and the draft-only screen, MP4 preview, rights/consent, upload status and actual SEND_TO_USER_INBOX. Open the inbox notice and show editing available without publishing. Do not represent a draft as a direct post.
- Redact or avoid showing access tokens, login codes, cookies, customer portal links or private account identifiers. Use a clean browser recording with app origin visible.
- Existing production Login Kit unchanged; draft upload is sandbox-only until separately enabled under a reviewed release and approved permission.
- Do not claim the review is approved merely because the app includes scopes or a mocked test passes.

## Pre-recording checklist
1. Confirm code release revision, health and sandbox identity verification. Add both posting permissions in the sandbox, and authorise the matching JSK account. Production draft scopes alone do not authorise sandbox testing.
2. Verify that test video is an original 3–60 second MP4 under 16 MiB; obtain rights and explicit consent for each actual transfer.
3. Record the two real TikTok flows and successful statuses; do not fabricate an inbox or published result.
4. Check video duration/size against the portal's 50 MB MP4/MOV limit. Retain previous Login Kit evidence or record all three scopes in one new demonstration.
5. Update review description to accurately state the independent grants and current sandbox restrictions; attach the verified recording. Obtain approval before submission. Public posting remains disabled until TikTok review/audit and separate production controls.

## Isolated verification
Run: python tests/test_tiktok_draft_upload.py -v
Run: python -m py_compile app/main.py app/tiktok_post.py
Run: node --check app/static/tiktok-draft-review.js
These tests use mocked network calls; a real TikTok authorisation and demo remain mandatory.
