// Reference value of edited parameters (openfisca_policy_app.shiny.scenario.with_reference): a wrapper
// .parametre-reforme[data-reference] gets the class "modifie" when its input differs from the reference.
(function () {
  // Number in either convention: "5 000,5", "5.000,5", "5,000.5", "0,25", "19 %". A separator followed by
  // groups of exactly 3 digits only ("5.000", "1,000,000") is a thousands separator; otherwise the last of
  // "," and "." is the decimal mark. Anything else is compared as text.
  function lire(texte) {
    var brut = String(texte == null ? "" : texte).trim();
    var compact = brut.replace(/[\s\u00a0\u202f%]/g, "");
    if (!/^[-+]?[\d.,]+$/.test(compact)) { return brut; }
    if (/^[-+]?\d{1,3}([.,]\d{3})+$/.test(compact) && !/^[-+]?0[.,]/.test(compact)) {
      compact = compact.replace(/[.,]/g, "");
    } else {
      var decimale = Math.max(compact.lastIndexOf(","), compact.lastIndexOf("."));
      if (decimale >= 0) {
        compact = compact.slice(0, decimale).replace(/[.,]/g, "") + "." + compact.slice(decimale + 1);
      }
    }
    var nombre = Number(compact);
    return isNaN(nombre) ? brut : nombre;
  }
  function differe(valeur, reference) {
    var a = lire(valeur), b = lire(reference);
    if (typeof a === "number" && typeof b === "number") {
      return Math.abs(a - b) > 1e-9 * Math.max(1, Math.abs(b));
    }
    return a !== b;
  }
  function mettreAJour(enveloppe) {
    var champ = enveloppe.querySelector("input, select, textarea");
    if (champ) { enveloppe.classList.toggle("modifie", differe(champ.value, enveloppe.dataset.reference)); }
  }
  function surEvenement(e) {
    var enveloppe = e.target && e.target.closest ? e.target.closest(".parametre-reforme") : null;
    if (enveloppe) { setTimeout(function () { mettreAJour(enveloppe); }, 0); }
  }
  document.addEventListener("input", surEvenement);
  document.addEventListener("change", surEvenement);
  // Values set by the server (reset): shiny:updateinput fires before the update, hence the deferral above.
  document.addEventListener("shiny:updateinput", surEvenement);
  if (window.jQuery) { window.jQuery(document).on("shiny:updateinput", surEvenement); }
  function toutMettreAJour() { document.querySelectorAll(".parametre-reforme").forEach(mettreAJour); }
  document.addEventListener("DOMContentLoaded", toutMettreAJour);
  if (window.jQuery) { window.jQuery(document).on("shiny:connected shiny:value", function () { setTimeout(toutMettreAJour, 0); }); }
})();
