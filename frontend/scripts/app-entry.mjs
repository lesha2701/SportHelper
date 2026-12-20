// A stable entrypoint for server-rendered pages that hand off to the existing SPA.
// Generated from this very build, never a hard-coded asset hash.
import { readFile, writeFile } from "node:fs/promises";
const manifest = JSON.parse(
  await readFile(
    new URL("../dist/.vite/manifest.json", import.meta.url),
    "utf8",
  ),
);
const entry = manifest["index.html"];
if (!entry?.isEntry || !entry.file || !entry.css?.length)
  throw new Error("Missing SPA entry or styles in Vite manifest");
const css = entry.css.map((file) => "/" + file);
const source = `(async () => {
const styles = ${JSON.stringify(css)};
await Promise.all(styles.map(href => new Promise((resolve, reject) => { const link = document.createElement('link'); link.rel = 'stylesheet'; link.href = href; link.onload = resolve; link.onerror = reject; document.head.append(link); })));
await import(${JSON.stringify("/" + entry.file)});
})().catch(() => { const root = document.getElementById('root'); if (root) { const message = document.createElement('p'); message.textContent = 'Не удалось загрузить приложение. Обновите страницу.'; const retry = document.createElement('button'); retry.textContent = 'Повторить'; retry.onclick = () => window.location.reload(); root.replaceChildren(message, retry); } });
`;
await writeFile(new URL("../dist/app-entry.js", import.meta.url), source);
