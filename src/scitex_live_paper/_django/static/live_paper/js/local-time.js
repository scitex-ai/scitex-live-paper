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

/**
 * Show the day a line ends with ("draft abc1234 · 2026-12-24") as the reader's own day, on every
 * element that carries the moment behind it (`data-lp-at`, or the `datetime` of a tag in the list
 * of versions), and in the page's title.
 */
export function showLocalDays(scope) {
  const localDay = (text, at) => {
    const place = text.lastIndexOf(at.slice(0, 10));
    const local = localMoment(at);
    return local && place >= 0 ? text.slice(0, place) + local.day + text.slice(place + 10) : text;
  };
  const marked = [...scope.querySelectorAll("[data-lp-at], .lp-stage-versions time[datetime]")];
  for (const element of marked) {
    const line = [...element.childNodes].findLast((node) => node.nodeType === 3 && node.data.trim());
    if (line) line.data = localDay(line.data, element.dataset.lpAt ?? element.dateTime);
  }
  const version = marked.find((element) => element.matches("[data-lp-paper-version]"));
  if (version && scope.title) scope.title = localDay(scope.title, version.dataset.lpAt);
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
