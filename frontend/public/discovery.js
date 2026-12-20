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

// The demo never sends user data or creates a training/report.
for (const demo of document.querySelectorAll("[data-product-demo]")) {
  for (const button of demo.querySelectorAll("[data-demo-tab]")) {
    button.addEventListener("click", () => {
      for (const tab of demo.querySelectorAll("[data-demo-tab]"))
        tab.setAttribute("aria-pressed", String(tab === button));
      for (const panel of demo.querySelectorAll("[data-demo-panel]"))
        panel.hidden = panel.dataset.demoPanel !== button.dataset.demoTab;
    });
  }
  for (const button of demo.querySelectorAll("[data-demo-day]")) {
    button.addEventListener("click", () => {
      const day = Number(button.dataset.demoDay);
      for (const item of demo.querySelectorAll("[data-demo-day]"))
        item.setAttribute("aria-pressed", String(item === button));
      demo.querySelector("[data-demo-session]").innerHTML = [1, 3, 5].includes(
        day,
      )
        ? "<span>18:30 · 60 минут</span><strong>Индивидуальная тренировка</strong><p>Баскетбол · запись подтверждена</p>"
        : "<strong>День для восстановления</strong><p>В этом примере на выбранный день нет занятий.</p>";
    });
  }
  const report = demo.querySelector("[data-demo-report]");
  report?.addEventListener("click", () => {
    const done = report.getAttribute("aria-pressed") !== "true";
    report.setAttribute("aria-pressed", String(done));
    report.textContent = done
      ? "Отчёт отправлен · пример"
      : "Попробовать отправить отчёт";
  });
}
for (const banner of document.querySelectorAll("[data-home-contest]")) {
  const key = "sportarena:contest-banner:" + banner.dataset.homeContest;
  const button = banner.querySelector("[data-contest-toggle]");
  const setCollapsed = (collapsed) => {
    banner.querySelector("[data-contest-expanded]").hidden = collapsed;
    banner.querySelector("[data-contest-compact]").hidden = !collapsed;
    banner.classList.toggle("is-collapsed", collapsed);
    button.setAttribute("aria-expanded", String(!collapsed));
    button.textContent = collapsed ? "Развернуть" : "Свернуть";
  };
  let collapsed = false;
  try {
    collapsed = localStorage.getItem(key) === "collapsed";
  } catch {
    /* blocked storage */
  }
  setCollapsed(collapsed);
  button.addEventListener("click", () => {
    collapsed = !collapsed;
    setCollapsed(collapsed);
    try {
      if (collapsed) localStorage.setItem(key, "collapsed");
      else localStorage.removeItem(key);
    } catch {
      /* blocked storage */
    }
  });
}
