// Reuse the viewer's packaged Mermaid runtime for offline documentation.
if (document.querySelector("pre.mermaid")) {
  await import("./mermaid.min.js");
  const mermaid = globalThis.mermaid;
  mermaid.initialize({
    startOnLoad: false,
    securityLevel: "strict",
    theme: "neutral",
    flowchart: { curve: "linear" },
  });
  await mermaid.run({ querySelector: "pre.mermaid" });
}
