# VAYRAI YouTube verification

Project vayrai-production (1037686240945). Use the existing web client and its registered callback at https://www.vayrai.com/portal/social/youtube/callback. Check that the client in the running app belongs to this project. Review [Data Access](https://console.cloud.google.com/auth/scopes?project=vayrai-production) and [Branding](https://console.cloud.google.com/auth/branding?project=vayrai-production). Retain unrelated approved scopes needed by other workflows and demonstrate every scope under review.

## Scope justifications for the working release

- youtube.readonly lets a workspace user check their own channel ID and title without granting publishing access. The verification lasts 24 hours and uses no refresh token.
- youtube.force-ssl is requested separately for a user who chooses publishing. We confirm the connected channel, retrieve recent video threads and titles, upload approved videos with the selected visibility and post approved replies to selected comments. Upload-only permission cannot send replies. The application has no deletion workflow. Offline access lets the worker execute an approved item at the selected time and check comments when enabled. The account holder can pause, cancel or disconnect. The app does not pass YouTube API data to external AI models or expose these actions through MCP.

## Controlled pilot

Use YOUTUBE_STUDIO_MODE=pilot for the authorised JSK workspace only. Default delivery is off. Set YOUTUBE_STUDIO_SEND=true only for the approved delivery test. Every item still requires separate review and approval. Pause in the workspace before disabling delivery. Check the queue and delivery receipts before re-enabling. Check YouTube directly for unconfirmed items to avoid duplicates. Disconnect requests revocation of the Google grant and removes the local publishing records. Use a dedicated test channel because revocation can affect other Google permissions.

## Replacement video

1. Record the live VAYRAI homepage and signed-in workspace. Keep sign-in links, credentials, OAuth codes and other customers out of frame. Use an English Google test account and non-sensitive test content.
2. Open Social accounts. Show the channel verification path, the complete English Google consent flow and resulting channel identity. Show the separate publishing flow, the updated privacy notice and offline permission. Show the full consent screen and every requested permission.
3. Open the connected workspace again. Show the channel name and ID, a rights-cleared MP4 under 32 MiB, title, description, audience, disclosure and visibility. Select private for the test. Preview and approve the exact video, show the UTC queue and the returned YouTube receipt. Confirm visibility in YouTube Studio.
4. On a separate controlled video with comments enabled, show a test comment and the video title, draft the exact authorised reply, approve it, and show its receipt and resulting thread. Replies may be visible to others. Do not use a customer thread.
5. Show monitoring controls, pause, cancellation and revocation on the test account. Include the public [privacy notice](https://www.vayrai.com/privacy#youtube). Show any other requested Google scopes in this project using their actual workflows.
6. Verify the video plays without requesting access. In the [Verification Centre](https://console.cloud.google.com/auth/verification?project=vayrai-production), check the scope list and policy URL, attach the accessible demonstration link and submit. Retain the confirmation. Reply directly in Google's existing email thread with the link and the confirmed changes only after submission.

Use [Google's demonstration guidance](https://support.google.com/cloud/answer/13804565?hl=en) and [privacy guidance](https://support.google.com/cloud/answer/13806988?hl=en).
