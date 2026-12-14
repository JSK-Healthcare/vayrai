/* Sound remains off until the visitor uses the native controls. */
(function () {
  const video = document.getElementById("vayrai-intro-video");
  if (!video || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  video.muted = true;
  video.play().catch(function () { /* Native controls remain available. */ });
})();
