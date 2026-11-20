(() => {
  'use strict';
  const root = document.querySelector('#reconciliation');
  if (!root) return;
  const data = JSON.parse(document.querySelector('#reconciliation-data').textContent);
  const base = `/expedientes/${data.work}/conciliar/`;
  const $ = id => document.getElementById(id);
  const csrf = root.querySelector('[name=csrfmiddlewaretoken]').value;
  const docRows = [], sourceRows = [];
  let uploadToken = null, planToken = null, busy = false;
  const actions = {keep: 'Conservar', recover: 'Recuperar', version: 'Restablecer versión', replace: 'Sustituir contenido', add: 'Incorporar', retire: 'Retirar'};
  function el(tag, text, cls) { const node = document.createElement(tag); if (text !== undefined) node.textContent = text; if (cls) node.className = cls; return node; }
  function option(value, label) { const node = el('option', label); node.value = value; return node; }
  function input(value, label) { const node = el('input'); node.value = value; node.maxLength = 150; node.className = 'form-control'; node.setAttribute('aria-label', label); return node; }
  function select(label) { const node = el('select'); node.className = 'form-select'; node.setAttribute('aria-label', label); return node; }
  function td(row, ...children) { const cell = el('td'); for (const c of children) cell.append(typeof c === 'string' ? document.createTextNode(c) : c); row.append(cell); }
  function say(message) { $('reconciliation-status').textContent = message; }
  function invalidate() { planToken = null; $('reconcile-preview').hidden = true; $('reconcile-confirm').checked = false; }
  async function request(path, payload, multipart = false) {
    const response = await fetch(base + path, {method: 'POST', credentials: 'same-origin', headers: multipart ? {'X-CSRFToken': csrf} : {'X-CSRFToken': csrf, 'Content-Type': 'application/json'}, body: multipart ? payload : JSON.stringify(payload)});
    let result; try {result = await response.json();} catch (_) {throw new Error('No se recibió una respuesta válida. Consulta el diario antes de repetir.');}
    if (!response.ok) {const error = new Error(result.error || 'No se pudo completar la operación.'); error.operation = result.operation; throw error;}
    return result;
  }
  async function run(fn) {
    if (busy) return;
    busy = true; root.setAttribute('aria-busy', 'true');
    const controls = [...root.querySelectorAll('button,input,select,textarea')];
    const disabled = controls.map(c => c.disabled); controls.forEach(c => c.disabled = true);
    try {await fn();} catch (e) {say(e.message + (e.operation ? ' Revisa el diario o recarga esta página para reanudar la operación.' : ''));}
    finally {controls.forEach((c, i) => c.disabled = disabled[i]); busy = false; root.removeAttribute('aria-busy'); $('reconcile-commit').disabled = !planToken;}
  }
  for (const doc of data.files) {
    const row = el('tr'), choice = select(`Decisión para ID ${doc.id}`), name = input(doc.name, `Nombre para ID ${doc.id}`);
    choice.append(option('skip', 'Sin cambio'));
    choice.append(doc.active ? option('retire', 'Retirar del inventario') : option('recover', 'Recuperar versión actual'));
    for (const v of doc.versions) choice.append(option('version:' + v.id, `${v.original ? 'Original · ' : ''}${v.id.slice(0, 8)} · ${v.paginas} pág. · ${v.creado} · ${v.accion}`));
    td(row, el('strong', doc.name), el('small', `ID ${doc.id} · ${doc.code || 'Pendiente de codificar'}`, 'block'));
    td(row, doc.active ? 'Activo' : 'Retirado', el('small', `${doc.pages} pág. · versión ${doc.version.slice(0, 8)}`, 'block'));
    td(row, choice); td(row, name); $('reconcile-documents').append(row);
    choice.addEventListener('change', invalidate); name.addEventListener('input', invalidate);
    docRows.push({doc, choice, name});
  }
  function renderSources(files) {
    $('reconcile-sources').replaceChildren(); sourceRows.length = 0;
    files.forEach((source, index) => {
      const row = el('tr'), choice = select(`Destino de fuente ${index + 1}`), name = input(source.name, `Nombre de fuente ${index + 1}`);
      choice.append(option('auto', 'Comparar contenido; incorporar si es nuevo'), option('skip', 'Omitir esta fuente'));
      for (const doc of data.files) choice.append(option(String(doc.id), `ID ${doc.id} · ${doc.active ? 'activo' : 'retirado'} · ${doc.name}`));
      td(row, el('strong', source.name), el('small', `${source.pages} páginas · ${source.bytes.toLocaleString('es-MX')} bytes`, 'block'));
      td(row, choice); td(row, name); $('reconcile-sources').append(row);
      choice.addEventListener('change', invalidate); name.addEventListener('input', invalidate);
      sourceRows.push({choice, name, index});
    });
  }
  for (const id of ['reconcile-files', 'reconcile-folder']) $(id).addEventListener('change', event => {
    const files = [...event.target.files];
    if (!files.length) return;
    run(async () => {
      invalidate();
      if (uploadToken) throw new Error('Cancela el lote cargado antes de elegir otro.');
      if (files.some(f => !/\.tiff?$/i.test(f.name))) throw new Error('La selección contiene archivos que no son TIFF. Selecciona solo los TIFF de referencia.');
      if (files.length > 100 || files.reduce((sum, f) => sum + f.size, 0) > 200 * 1024 * 1024) throw new Error('Selecciona hasta 100 TIFF y 200 MB por lote.');
      const form = new FormData(); files.forEach(f => form.append('files', f));
      say('Validando los TIFF de referencia…');
      const result = await request('cargar/', form, true); uploadToken = result.token; renderSources(result.files); $('reconcile-cancel-upload').hidden = false;
      say('Lote cargado. Revisa las decisiones y prepara el plan. Los originales de tu carpeta se conservan.');
    });
  });
  $('reconcile-cancel-upload').addEventListener('click', () => run(async () => {
    if (!uploadToken) return;
    const result = await request('cancelar-lote/', {token: uploadToken});
    uploadToken = null; renderSources([]); invalidate(); $('reconcile-cancel-upload').hidden = true; say(result.message);
  }));
  $('reconcile-plan').addEventListener('click', () => run(async () => {
    invalidate(); const requests = [];
    for (const {doc, choice, name} of docRows) {
      if (choice.value === 'skip') continue;
      const [kind, version] = choice.value.split(':');
      requests.push({kind, id: doc.id, version, name: name.value});
    }
    for (const {choice, name, index} of sourceRows) {
      if (choice.value === 'skip') continue;
      requests.push({kind: 'source', source: index, name: name.value, ...(choice.value !== 'auto' ? {id: Number(choice.value)} : {})});
    }
    if (!requests.length) throw new Error('Selecciona una acción o una fuente para preparar el plan.');
    say('Comprobando identidades, versiones y contenido…');
    const result = await request('plan/', {requests, upload: uploadToken, integration: data.integration}); const plan = result.plan;
    planToken = plan.ready ? result.token : null;
    $('reconcile-totals').textContent = `TIFF activos: ${plan.before.tiff} → ${plan.after.tiff}. Páginas: ${plan.before.pages} → ${plan.after.pages}. Pendientes de codificar después: ${plan.after.pending_codes}.`;
    $('reconcile-pending').replaceChildren(...plan.pending.map(p => el('li', p.message + (p.matches.length ? ' Opciones: ' + p.matches.map(m => `ID ${m.id}, versión ${m.version}`).join('; ') : ''))));
    $('reconcile-effects').replaceChildren();
    for (const entry of plan.entries) {
      const row = el('tr'); td(row, `${actions[entry.action]} · ${entry.id ?? 'ID nuevo'}`);
      td(row, entry.name, el('small', entry.code || 'Pendiente de codificar', 'block'));
      td(row, `${entry.before_version || '—'} → ${entry.version || (entry.active ? 'versión nueva' : 'conservada')}`);
      td(row, `${entry.before_pages} → ${entry.pages}${entry.active ? '' : ' (retiradas del activo)'}`); $('reconcile-effects').append(row);
    }
    $('reconcile-preview').hidden = false;
    say(plan.ready ? 'Plan listo para revisión. Los registros no seleccionados se conservan sin cambios.' : 'Faltan decisiones. El plan no se puede aplicar hasta resolverlas y preparar otra vista previa.');
    $('reconcile-preview').scrollIntoView({behavior: 'smooth', block: 'start'});
  }));
  function renderJobs(jobs) {
    $('reconcile-jobs').replaceChildren();
    if (!jobs.length) $('reconcile-jobs').append(el('p', 'No hay operaciones registradas para este ciclo.'));
    for (const j of jobs) {
      const area = el('article', undefined, 'reconcile-job'); area.append(el('strong', `Operación ${j.operation.slice(0, 8)} · ${j.state}`), el('p', j.message));
      const link = el('a', 'Descargar informe privado', 'btn btn-outline-secondary'); link.href = base + j.operation + '/informe/'; area.append(link); const refresh = el('a', 'Actualizar consulta', 'btn btn-outline-secondary'); refresh.href = location.href; area.append(refresh);
      if (j.state !== 'Completada') {
        const confirmation = el('input'); confirmation.type = 'checkbox';
        const label = el('label', undefined, 'block my-2'); label.append(confirmation, document.createTextNode(' Revisé esta operación; confirmo reanudar su comprobación.')); area.append(label);
        for (const fresh of [false, ...(j.state === 'Respaldando' ? [true] : [])]) {
          const button = el('button', fresh ? 'Reintentar en otro respaldo' : 'Reanudar operación', 'btn btn-outline-primary'); button.type = 'button';
          button.addEventListener('click', () => run(async () => {
            if (!confirmation.checked) throw new Error('Marca la confirmación de la operación que vas a reanudar.');
            say('Reanudando comprobaciones. Espera a que termine…');
            const result = await request(j.operation + '/reanudar/', {confirmed: true, new_backup: fresh}); say(result.message); renderJobs([result]); invalidate();
          })); area.append(button);
        }
      }
      $('reconcile-jobs').append(area);
    }
  }
  renderJobs(data.jobs);
  $('reconcile-apply').addEventListener('submit', event => {event.preventDefault(); run(async () => {
    if (!planToken || !$('reconcile-confirm').checked) throw new Error('Prepara y confirma un plan vigente.');
    say('Creando y verificando el respaldo antes de aplicar. Espera a que termine…');
    const result = await request('aplicar/', {token: planToken, reason: $('reconcile-reason').value, confirmed: true});
    invalidate(); uploadToken = null; renderSources([]); $('reconcile-cancel-upload').hidden = true; if (result.operation) renderJobs([result]); say(result.message + (result.cleanup_pending ? ' El resultado está verificado; queda pendiente liberar su preparación cerrada.' : ''));
  });});
})();
