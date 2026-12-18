/* ISHONCH core UI behaviors: accessible drawer, large text toggle, PWA registration, HTMX CSRF */
(function () {
  "use strict";

  // 1. Mobile menu toggle
  const menuBtn = document.getElementById("mobile-menu-toggle");
  const drawer = document.getElementById("mobile-drawer");
  if (menuBtn && drawer) {
    menuBtn.addEventListener("click", function () {
      const open = drawer.classList.toggle("open");
      menuBtn.setAttribute("aria-expanded", open ? "true" : "false");
    });
  }

  // 2. Quick large-text toggle (also persisted in cookie for guests)
  const textToggleBtns = document.querySelectorAll("[data-toggle-large-text]");
  textToggleBtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      const enabled = document.documentElement.classList.toggle("large-text");
      document.cookie =
        "ishonch_large_text=" + (enabled ? "1" : "0") + "; path=/; max-age=31536000; SameSite=Lax";
      btn.setAttribute("aria-pressed", enabled ? "true" : "false");
    });
  });

  // 2b. Dark / Light theme toggle (Dark by default, persisted in cookie)
  const themeToggleBtns = document.querySelectorAll("[data-toggle-theme]");
  themeToggleBtns.forEach(function (btn) {
    btn.addEventListener("click", function () {
      const isLight = document.documentElement.classList.toggle("light-theme");
      document.cookie =
        "ishonch_theme=" + (isLight ? "light" : "dark") + "; path=/; max-age=31536000; SameSite=Lax";
      btn.textContent = isLight ? "🌙" : "☀️";
    });
  });

  // 3. Ensure HTMX includes Django CSRF token on POST requests
  document.body.addEventListener("htmx:configRequest", function (event) {
    const tokenInput = document.querySelector("input[name='csrfmiddlewaretoken']");
    if (tokenInput && tokenInput.value) {
      event.detail.headers["X-CSRFToken"] = tokenInput.value;
    } else {
      const match = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/);
      if (match) {
        event.detail.headers["X-CSRFToken"] = decodeURIComponent(match[1]);
      }
    }
  });

  // 4. Register PWA Service Worker
  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () {
      navigator.serviceWorker.register("/sw.js").catch(function () {});
    });
  }
})();
