// Progressive enhancement only: all content, links and native FAQ work without JS.
(() => {
  const button = document.querySelector("button.theme");
  if (!button) return;
  const updateLabel = () =>
    button.setAttribute(
      "aria-label",
      document.documentElement.dataset.theme === "light"
        ? "Включить тёмную тему"
        : "Включить светлую тему",
    );
  updateLabel();
  button.hidden = false;
  button.addEventListener("click", () => {
    const theme =
      document.documentElement.dataset.theme === "light" ? "dark" : "light";
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem("tf-theme", theme);
    } catch {
      /* blocked storage */
    }
    updateLabel();
  });
})();
