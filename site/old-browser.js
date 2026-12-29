/* Pixlet / C_A OS - modo browser antigo (ES5, sem dependências).
   Se o browser for muito antigo ou não tiver as funções que o site
   moderno usa, manda para lite.html, que funciona sem JavaScript
   moderno. Quem quiser ficar no site normal usa ?modern=1 (fica
   guardado neste aparelho). ?lite=1 forca a versão leve. */
(function () {
  try {
    var q = window.location.search || "";
    function cookieHas(name) {
      return ("; " + document.cookie).indexOf("; " + name + "=") > -1;
    }
    if (q.indexOf("modern=1") > -1) {
      try { window.localStorage.setItem("ca-modern", "1"); } catch (e1) {}
      try { document.cookie = "ca-modern=1; path=/; max-age=31536000"; } catch (e2) {}
      return;
    }
    var path = window.location.pathname || "";
    var onLite = path.indexOf("lite.html") > -1;
    if (q.indexOf("lite=1") > -1 && !onLite) {
      window.location.replace("lite.html?from=manual");
      return;
    }
    var optedOut = cookieHas("ca-modern");
    try {
      if (window.localStorage.getItem("ca-modern") === "1") optedOut = true;
    } catch (e3) {}
    if (optedOut) return;

    var ua = navigator.userAgent || "";
    function ver(re) {
      var m = ua.match(re);
      return m ? parseInt(m[1], 10) : null;
    }
    var old = false;
    var edge = ver(/Edg\/(\d+)/);
    var chrome = ver(/Chrome\/(\d+)/);
    var firefox = ver(/Firefox\/(\d+)/);
    var safari = ver(/Version\/(\d+)[^)]*Safari/);
    if (/MSIE |Trident\//.test(ua)) old = true;               /* Internet Explorer */
    else if (edge !== null && edge < 80) old = true;          /* Edge antigo */
    else if (chrome !== null && chrome < 80) old = true;
    else if (firefox !== null && firefox < 75) old = true;
    else if (safari !== null && safari < 13) old = true;

    /* Funcoes que o site moderno precisa mesmo. */
    if (!window.Promise || !window.fetch || !document.querySelector) old = true;
    try {
      if (window.CSS && CSS.supports) {
        if (!CSS.supports("color", "var(--ca-x)")) old = true;
        if (!CSS.supports("display", "grid")) old = true;
      }
    } catch (e4) { old = true; }
    try {
      if (window.HTMLFormElement &&
          !window.HTMLFormElement.prototype.requestSubmit) old = true;
    } catch (e5) {}

    if (old && !onLite) {
      window.location.replace("lite.html?from=old-browser");
      return;
    }

    /* Browser moderno: deixa uma ligacao discreta para a versão leve. */
    function addLiteLink() {
      if (onLite || !document.body) return;
      if (document.getElementById("ca-lite-link")) return;
      var a = document.createElement("a");
      a.id = "ca-lite-link";
      a.href = "lite.html";
      a.textContent = "Versão leve";
      a.title = "Versão simples e rápida, para browsers antigos ou ligações lentas";
      a.style.cssText =
        "position:fixed;left:10px;bottom:10px;z-index:9999;background:#14213d;" +
        "color:#fff;padding:6px 12px;border-radius:999px;font:13px sans-serif;" +
        "text-decoration:none;opacity:.85";
      document.body.appendChild(a);
    }
    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", addLiteLink);
    } else {
      addLiteLink();
    }
  } catch (err) {
    /* Nunca partir a página por causa do detetor. */
  }
})();
