// Times in the reader's own time zone. The data states them in UTC or in the
// zone of the machine that wrote them; a reader compares them with the clock
// on the wall. A date without a time names a day and stays as it is.
// Vanilla ES module.

import { readerLanguage } from "./i18n.js";

const MOMENT = /^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2})/;

const two = (n) => String(n).padStart(2, "0");

/** `{day, stamp}` ("2026-12-25", "2026-12-25 00:12") in the reader's zone, or null. */
export function localMoment(iso) {
  if (typeof iso !== "string" || !MOMENT.test(iso)) return null;
  const at = new Date(iso);
  if (Number.isNaN(at.getTime())) return null;
  const day = `${at.getFullYear()}-${two(at.getMonth() + 1)}-${two(at.getDate())}`;
  return { day, stamp: `${day} ${two(at.getHours())}:${two(at.getMinutes())}` };
}

/** *iso* as "YYYY-MM-DD HH:MM" in the reader's zone; as given when it is no moment. */
export function localStamp(iso) {
  return localMoment(iso)?.stamp ?? String(iso ?? "");
}

/** The time of day of *iso*, written the way of the reader's language. */
export function localClock(iso, node) {
  const lang = readerLanguage(node);
  // The browser's own habits (24 hours or am/pm) where it speaks that language.
  const own = globalThis.navigator?.language?.toLowerCase().startsWith(lang);
  return new Date(iso).toLocaleTimeString(own ? [] : lang, { hour: "2-digit", minute: "2-digit" });
}

/** *sentence*, which names the moment *iso* as its record does, with that moment in the reader's zone. */
export function inLocalTime(sentence, iso) {
  const local = localMoment(iso);
  if (!local) return sentence;
  const [, day, clock] = MOMENT.exec(iso);
  return sentence.replace(new RegExp(`${day}( ${clock})?`, "g"), (_found, time) => (time ? local.stamp : local.day));
}

/** Keep the times a shared part writes in UTC inside *scope* (`<time datetime>`) in the reader's zone. */
export function followTimes(scope) {
  if (!scope || scope.dataset.lpTimes) return;
  scope.dataset.lpTimes = "local";
  const rewrite = () => {
    for (const time of scope.querySelectorAll("time[datetime]")) {
      const shown = time.textContent.replace(/\d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC$/, localStamp(time.dateTime));
      if (shown !== time.textContent) time.textContent = shown;
    }
  };
  rewrite();
  new MutationObserver(rewrite).observe(scope, { childList: true, subtree: true });
}
