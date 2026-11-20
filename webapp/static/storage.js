(() => {
  'use strict';
  const root = document.getElementById('storage'); if (!root) return;
  const $ = id => document.getElementById(id), base = '/administracion/almacenamiento/';
  const csrf = root.querySelector('[name=csrfmiddlewaretoken]').value;
  let token = null, busy = false;
  const el = (tag, text) => {const n = document.createElement(tag); if (text !== undefined) n.textContent = text; return n;};
  const say = text => $('storage-status').textContent = text;
  async function request(path, values = {}) {
    const response = await fetch(base + path, {method: 'POST', credentials: 'same-origin', headers: {'X-CSRFToken': csrf, 'Content-Type': 'application/json'}, body: JSON.stringify(values)});
    let result; try {result = await response.json();} catch (_) {throw new Error('No se recibió una respuesta válida. Consulta el diario antes de repetir.');}
    if (!response.ok) throw new Error(result.error + (result.operation ? ' Recarga esta página para consultar el diario.' : ''));
    return result;
  }
  async function run(fn) {
    if (busy) return; busy = true; root.setAttribute('aria-busy', 'true');
    const controls = [...root.querySelectorAll('button,input,textarea')]; controls.forEach(n => n.disabled = true);
    try {await fn();} catch (e) {say(e.message);} finally {controls.forEach(n => n.disabled = false); busy = false; root.removeAttribute('aria-busy');}
  }
  function jobs(rows) {
    $('storage-jobs').replaceChildren();
    if (!rows.length) $('storage-jobs').append(el('p', 'No hay compactaciones registradas.'));
    rows.forEach(j => {
      const area = el('article'); area.className = 'reconcile-job';
      area.append(el('strong', `${j.operation.slice(0, 8)} · ${j.state}`), el('p', j.message));
      if (j.removed_bytes !== null) area.append(el('p', `Bytes de rutas retiradas: ${j.removed_bytes.toLocaleString('es-MX')}. Bytes del respaldo conservado: ${j.backup_bytes.toLocaleString('es-MX')}. Bytes de temporales cerrados liberados: ${(j.temporary_bytes || 0).toLocaleString('es-MX')}. Rutas protegidas conservadas: ${j.retained}.`));
      const link = el('a', 'Descargar informe privado'); link.className = 'btn btn-outline-secondary'; link.href = base + j.operation + '/informe/'; area.append(link);
      if (j.state !== 'Completada') {
        const checkbox = el('input'); checkbox.type = 'checkbox'; const label = el('label'); label.className = 'block my-2'; label.append(checkbox, document.createTextNode(' Revisé la operación y confirmo reanudarla.')); area.append(label);
        [false, ...(j.state === 'Respaldando' ? [true] : [])].forEach(fresh => {
          const button = el('button', fresh ? 'Reintentar en otro respaldo' : 'Reanudar comprobaciones'); button.type = 'button'; button.className = 'btn btn-outline-primary';
          button.addEventListener('click', () => run(async () => {
            if (!checkbox.checked) throw new Error('Confirma la operación que vas a reanudar.');
            say('Reanudando comprobaciones del diario…'); const result = await request(j.operation + '/reanudar/', {confirmed: true, new_backup: fresh}); jobs([result]); say(result.message);
          })); area.append(button);
        });
      }
      $('storage-jobs').append(area);
    });
  }
  jobs(JSON.parse($('storage-data').textContent).jobs);
  $('storage-analyze').addEventListener('click', () => run(async () => {
    token = null; $('storage-plan').hidden = true; say('Analizando referencias y verificando contenidos. Espera a que termine…');
    const result = await request('analizar/'); token = result.token;
    const labels = {referenced_paths: 'Rutas conocidas', unique_contents: 'Contenidos únicos', referenced_bytes: 'Bytes en rutas conocidas', unique_bytes: 'Bytes de contenidos únicos', removable_paths: 'Rutas antiguas que pueden retirarse', unknown_paths: 'Rutas desconocidas que se conservan', protected_paths: 'Rutas protegidas que se conservan', closed_temporaries: 'Temporales propios cerrados liberables', temporary_bytes: 'Bytes de esos temporales cerrados'};
    $('storage-metrics').replaceChildren(); for (const [key, label] of Object.entries(labels)) if (key in result.totals) $('storage-metrics').append(el('dt', label), el('dd', result.totals[key].toLocaleString('es-MX')));
    $('storage-notice').textContent = result.notice; $('storage-download').href = result.download;
    $('storage-confirm').checked = false; $('storage-plan').hidden = false; say('Análisis terminado. Revisa el mapa y las exclusiones antes de aplicar.');
  }));
  $('storage-apply').addEventListener('submit', event => {event.preventDefault(); run(async () => {
    if (!token || !$('storage-confirm').checked) throw new Error('Analiza y confirma el plan vigente.');
    say('Creando y verificando el respaldo antes de compactar…');
    const result = await request('aplicar/', {token, confirmed: true, reason: $('storage-reason').value});
    token = null; $('storage-plan').hidden = true; if (result.operation) jobs([result]); say(result.message);
  });});
})();
