// Plain words for a failed reader request, instead of "dag request failed:
// 413". A paper resource over its size limit (a JSON 413 with `code:
// "too_large"`, `limit_bytes` and `size_bytes`) says so with both sizes; a
// proxy that answers 502/503/504 without JSON says the server is busy, and
// the pane offers to try again. Vanilla ES module.

import { t } from "./i18n.js";

const MESSAGES = {
  en: {
    tooLargeSized: (limit, size) =>
      `This paper's evidence data is too large to show (limit ${limit}, this file ${size}).`,
    tooLargeLimit: (limit) => `This paper's evidence data is too large to show (limit ${limit}).`,
    tooLarge: () => "This paper's evidence data is too large to show.",
    busy: () => "The server is busy. Try again in a moment.",
    failed: () => "This could not be loaded.",
    retry: () => "Try again",
  },
  ja: {
    tooLargeSized: (limit, size) =>
      `この論文の根拠データが大きすぎて表示できません（上限 ${limit}、このファイル ${size}）`,
    tooLargeLimit: (limit) => `この論文の根拠データが大きすぎて表示できません（上限 ${limit}）`,
    tooLarge: () => "この論文の根拠データが大きすぎて表示できません",
    busy: () => "サーバーが混み合っています。少し待ってから再試行してください。",
    failed: () => "読み込めませんでした。",
    retry: () => "再試行",
  },
};

/** The reader's UI language: the nearest `lang`, else the browser's. */
function language(node) {
  const lang = node?.closest?.("[lang]")?.getAttribute("lang") ||
    document.documentElement.lang || navigator.language || "en";
  return lang.toLowerCase().startsWith("ja") ? "ja" : "en";
}

function text(node) {
  return MESSAGES[language(node ?? document.getElementById("live-paper-root"))];
}

/** "Try again" in the reader's language. */
export function retryLabel(node) {
  return text(node).retry();
}

/** Bytes as MB, kB or bytes, the way a reader thinks of a file. */
export function formatBytes(bytes) {
  if (bytes >= 1024 * 1024) return `${Math.round(bytes / (1024 * 1024))} MB`;
  if (bytes >= 1024) return `${Math.round(bytes / 1024)} kB`;
  return `${bytes} bytes`;
}

/** The message for a size refusal body, or null when it is not one. */
export function tooLargeMessage(body, node) {
  if (body?.code !== "too_large") return null;
  const words = text(node);
  const limit = Number.isFinite(body.limit_bytes) ? formatBytes(body.limit_bytes) : null;
  const size = Number.isFinite(body.size_bytes) ? formatBytes(body.size_bytes) : null;
  if (limit && size) return words.tooLargeSized(limit, size);
  if (limit) return words.tooLargeLimit(limit);
  return words.tooLarge();
}

/**
 * An Error for a failed response, worded for the reader. `retry` is true when
 * trying again may help (the server or its proxy is busy). `body` is the
 * response's JSON when it has one.
 */
export async function requestError(response, node) {
  const raw = await response.text().catch(() => "");
  let body = null;
  try {
    body = raw ? JSON.parse(raw) : null;
  } catch { /* A proxy's HTML or text page. */ }
  return failure(response.status, body, node);
}

/** The worded Error for `status` and a parsed JSON `body` (or null). */
export function failure(status, body, node) {
  const words = text(node);
  const limit = tooLargeMessage(body, node);
  let message;
  let retry = false;
  if (limit) {
    message = limit;
  } else if (status === 413) {
    message = words.tooLarge();
  } else if (!body && [502, 503, 504].includes(status)) {
    message = words.busy();
    retry = true;
  } else if (typeof body?.error === "string" && body.error) {
    message = t(body.error, {}, node ?? document.getElementById("live-paper-root"));
    retry = status >= 500;
  } else {
    message = words.failed();
    retry = status >= 500 || status === 0;
  }
  const error = new Error(message);
  error.status = status;
  error.retry = retry;
  error.body = body;
  return error;
}

/**
 * Show `error` in `container` as one short line, with a "Try again" button
 * when retrying may help and `retry` is given. Returns the line.
 */
export function showRequestError(container, error, retry, className = "lp-request-error") {
  const line = document.createElement("p");
  line.className = className;
  line.setAttribute("role", "status");
  line.textContent = error?.message || text(container).failed();
  if (error?.retry && typeof retry === "function") {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "stx-button lp-request-retry";
    button.textContent = text(container).retry();
    button.addEventListener("click", retry, { once: true });
    line.append(" ", button);
  }
  container.replaceChildren(line);
  return line;
}
