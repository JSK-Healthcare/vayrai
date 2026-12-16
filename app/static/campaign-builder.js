"use strict";
(() => {
  const form = document.getElementById("campaign-builder");
  const copy = document.getElementById("campaign-copy");
  const result = document.getElementById("campaign-result");
  const fields = Array.from(form.querySelectorAll("input"));
  form.addEventListener("input", () => { result.hidden = true; });
  form.addEventListener("submit", event => {
    event.preventDefault();
    const [audience, offer, benefit, action] = fields.map(input => input.value.trim());
    copy.value = [
      "CAMPAIGN BRIEF", "Audience: " + audience, "Offer: " + offer,
      "Benefit: " + benefit, "Next step: " + action,
      "", "LINKEDIN", "For " + audience + " looking to " + benefit + ", consider " + offer + ".",
      "", action, "", "INSTAGRAM", "Ready to " + benefit + "?",
      "Discover " + offer + ".", action, "", "STORY • THREE FRAMES",
      "1. Want to " + benefit + "?", "2. Meet " + offer, "3. " + action
    ].join("\n");
    result.hidden = false;
    copy.focus();
  });
  document.getElementById("save-campaign").addEventListener("click", () => {
    const url = URL.createObjectURL(new Blob([copy.value], {type:"text/plain;charset=utf-8"}));
    const link = document.createElement("a");
    link.href = url;
    link.download = "VAYRAI-campaign.txt";
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  });
})();