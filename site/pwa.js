// C_A OS site PWA: registo do service worker do site (scope ./) e
// botão "Instalar" honesto. A app em app/ tem o seu próprio SW/manifest
// (scope mais específico) e continua a ser quem trata conta/Shield/2FA.
// Este script nunca aprova nada nem guarda dados de conta.
(function () {
  "use strict";
  var TEXT = {
    pt: {
      install: "📲 Instalar o site como app",
      ios: "No Safari: toca em Partilhar e depois em «Adicionar ao ecrã principal».",
      installed: "✅ Site instalado como app."
    },
    en: {
      install: "📲 Install this site as an app",
      ios: "In Safari: tap Share, then \u201cAdd to Home Screen\u201d.",
      installed: "✅ Site installed as an app."
    }
  };
  function lang() {
    return /^en/i.test(document.documentElement.lang || "") ? "en" : "pt";
  }
  var button = document.getElementById("pwa-install");
  var hint = document.getElementById("pwa-install-hint");
  var deferred = null;
  var standalone =
    window.matchMedia("(display-mode: standalone)").matches ||
    window.navigator.standalone === true;
  var isIos = /iphone|ipad|ipod/i.test(window.navigator.userAgent);

  function render() {
    var t = TEXT[lang()];
    if (button) button.textContent = t.install;
    if (hint && !hint.dataset.installed) hint.textContent = t.ios;
  }
  render();
  // PT/EN selector changes <html lang>: keep the button in sync.
  if ("MutationObserver" in window) {
    new MutationObserver(render).observe(document.documentElement, {
      attributes: true, attributeFilter: ["lang"]
    });
  }

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("./sw.js").catch(function () {});
  }
  if (standalone) return;
  if (isIos && hint) { hint.hidden = false; }
  window.addEventListener("beforeinstallprompt", function (event) {
    event.preventDefault();
    deferred = event;
    if (button) button.hidden = false;
    if (hint) hint.hidden = true;
  });
  if (button) {
    button.addEventListener("click", function () {
      if (!deferred) return;
      deferred.prompt();
      deferred.userChoice.then(function () {
        deferred = null;
        button.hidden = true;
      }).catch(function () { deferred = null; });
    });
  }
  window.addEventListener("appinstalled", function () {
    deferred = null;
    if (button) button.hidden = true;
    if (hint) {
      hint.dataset.installed = "1";
      hint.textContent = TEXT[lang()].installed;
      hint.hidden = false;
    }
  });
})();
