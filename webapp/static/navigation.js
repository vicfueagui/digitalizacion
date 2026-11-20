"use strict";
// Enlaces creados por el visor: mismo contexto que los enlaces renderizados en servidor.
window.workNavigation = function(target) {
  const back = document.body.dataset.worksOrigin, scope = document.body.dataset.workScope;
  if (!back || !scope) return target;
  const url = new URL(target, location.href);
  if (url.origin !== location.origin || !url.pathname.startsWith(scope) || url.pathname.includes('/imagen/')) return target;
  url.searchParams.set('origen', back);
  return url.pathname + url.search + url.hash;
};
for (const type of ['click', 'auxclick', 'contextmenu']) {
  document.addEventListener(type, event => {
    const link = event.target.closest('a[href]');
    if (link && !link.getAttribute('href').startsWith('#')) link.href = window.workNavigation(link.href);
  }, true);
}
