import { t } from "./i18n.js";

/** Render a recorded hash without changing the original string or copied value. */
export function displayHash(value) {
  const hash = String(value ?? "");
  const digest = hash.replace(/^sha256:/i, "");
  const exact = document.createElement("code");
  exact.textContent = hash;
  if (!/^[a-f0-9]{32,}$/i.test(digest)) return exact;

  const wrapper = document.createElement("span");
  wrapper.className = "lp-hash-display";
  const button = document.createElement("button");
  button.type = "button";
  button.className = "lp-hash-display-copy";
  button.textContent = digest.slice(0, 7) + "..." + digest.slice(-6);
  button.title = hash;
  button.setAttribute("aria-label", t("Copy full hash: {hash}", { hash }));
  exact.className = "lp-hash-display-exact";
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(hash);
    } catch {
      // A restricted embed may lack the clipboard permission. Make the
      // full value selectable for manual copying.
      wrapper.classList.add("lp-hash-display-selectable");
      const range = document.createRange();
      range.selectNodeContents(exact);
      const selection = window.getSelection();
      selection?.removeAllRanges();
      selection?.addRange(range);
    }
  });
  button.addEventListener("copy", (event) => {
    if (!event.clipboardData) return;
    event.clipboardData.setData("text/plain", hash);
    event.preventDefault();
  });
  wrapper.append(button, exact);
  return wrapper;
}
