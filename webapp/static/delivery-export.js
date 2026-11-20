'use strict';
(() => {
  const root = document.querySelector('[data-export-delivery]');
  if (!root) return;
  const choose = root.querySelector('[data-export-choose]');
  const cancel = root.querySelector('[data-export-cancel]');
  const status = root.querySelector('[data-export-status]');
  const progress = root.querySelector('[data-export-progress]');
  const session = root.querySelector('[data-export-session]');
  const csrf = root.querySelector('[name=csrfmiddlewaretoken]').value;
  const base = root.dataset.base;
  let busy = false, controller;
  const say = text => { status.textContent = text; };
  const hex = buffer => Array.from(new Uint8Array(buffer), n => n.toString(16).padStart(2, '0')).join('');
  const digest = async bytes => hex(await crypto.subtle.digest('SHA-256', bytes));
  const abortCheck = signal => { if (signal.aborted) throw new DOMException('Exportación detenida.', 'AbortError'); };
  if (!window.isSecureContext || !window.showDirectoryPicker || !window.crypto?.subtle) {
    choose.disabled = true;
    say('Abre la aplicación local en Edge o Chrome para elegir una carpeta. Este navegador o dirección no permite guardar carpetas.');
    return;
  }
  async function response(request) {
    const res = await request;
    if (res.redirected || res.status === 401 || res.status === 403) {
      session.hidden = false;
      throw new Error('La sesión, el permiso o la autorización ya no son válidos. Vuelve a ingresar; no se repitió ninguna acción.');
    }
    if (!res.ok) {
      const value = await res.json().catch(() => ({}));
      throw new Error(value.error || 'La consulta falló. Conserva la copia incompleta y vuelve a intentarlo en otro destino.');
    }
    return res;
  }
  async function unused(parent, name) {
    try {
      await parent.getDirectoryHandle(name);
    } catch (error) {
      if (error.name === 'NotFoundError') return;
      if (error.name !== 'TypeMismatchError') throw error;
    }
    throw new Error('Ya existe «' + name + '» en la carpeta elegida. Elige otro destino; no se mezcló ni reemplazó su contenido.');
  }
  async function freshFile(parent, name) {
    try {
      await parent.getFileHandle(name);
    } catch (error) {
      if (error.name === 'NotFoundError') return parent.getFileHandle(name, {create: true});
      if (error.name !== 'TypeMismatchError') throw error;
    }
    throw new Error('El destino cambió durante la copia. No se sobrescribió «' + name + '».');
  }
  async function writeText(parent, name, value) {
    const handle = await freshFile(parent, name);
    const output = await handle.createWritable();
    try { await output.write(value); await output.close(); }
    catch (error) { await output.abort().catch(() => {}); throw error; }
    return handle;
  }
  // Memoria acotada a un bloque de 4 MiB: verifica red y lectura del disco.
  async function checkedStream(stream, item, chunkSize, signal, accept) {
    const reader = stream.getReader();
    let block = new Uint8Array(chunkSize), used = 0, total = 0, index = 0;
    async function flush() {
      const bytes = block.subarray(0, used);
      if (index >= item.chunks.length || await digest(bytes) !== item.chunks[index])
        throw new Error('La copia no coincide con la entrega verificada. No la distribuyas.');
      await accept(bytes);
      index++; used = 0;
    }
    try {
      while (true) {
        abortCheck(signal);
        const {done, value} = await reader.read();
        if (done) break;
        total += value.byteLength;
        if (total > item.size) throw new Error('El tamaño recibido excede el de la entrega.');
        for (let offset = 0; offset < value.length;) {
          const count = Math.min(chunkSize - used, value.length - offset);
          block.set(value.subarray(offset, offset + count), used); used += count; offset += count;
          if (used === chunkSize) await flush();
        }
      }
      if (used) await flush();
      abortCheck(signal);
      if (total !== item.size || index !== item.chunks.length) throw new Error('El TIFF quedó incompleto. No distribuyas esta carpeta.');
    } finally { await reader.cancel().catch(() => {}); reader.releaseLock(); }
  }
  function validPlan(plan) {
    const names = new Set();
    if (plan.folder !== root.dataset.folder || plan.chunk_size !== 4194304 || !Array.isArray(plan.files) || !plan.files.length)
      throw new Error('Plan de entrega no válido.');
    for (const file of plan.files) {
      const parts = file.path.split('/');
      if (parts.length !== 2 || !['FEDERAL', 'PERSONALES'].includes(parts[0]) ||
          !parts[1] || /[\\<>:"|?*\x00-\x1f]/.test(parts[1]) || /[ .]$/.test(parts[1]) ||
          !/\.tiff?$/i.test(parts[1]) || names.has(file.path.normalize('NFC').toLowerCase()) ||
          !Number.isSafeInteger(file.size) || file.size <= 0 || !Array.isArray(file.chunks) ||
          file.chunks.length !== Math.ceil(file.size / plan.chunk_size) || file.chunks.some(h => !/^[a-f0-9]{64}$/.test(h)))
        throw new Error('Inventario de exportación no válido.');
      names.add(file.path.normalize('NFC').toLowerCase());
    }
    if (plan.total_bytes !== plan.files.reduce((n, f) => n + f.size, 0)) throw new Error('Totales de entrega no válidos.');
    const url = new URL(plan.download, location.origin);
    if (url.origin !== location.origin || url.pathname !== base + 'archivo/') throw new Error('Origen de descarga no válido.');
  }
  cancel.addEventListener('click', () => { controller?.abort(); say('Deteniendo; la carpeta parcial conservará INCOMPLETA.txt.'); });
  window.addEventListener('beforeunload', event => { if (busy) { event.preventDefault(); event.returnValue = ''; } });
  choose.addEventListener('click', async () => {
    if (busy) return;
    busy = true; choose.disabled = true; session.hidden = true; root.setAttribute('aria-busy', 'true');
    controller = new AbortController(); const signal = controller.signal;
    let outputRoot = null, complete = false;
    try {
      // Primera llamada, dentro del gesto del usuario: no perder activación por un fetch.
      const parent = await window.showDirectoryPicker({id: 'entrega-digitalizacion', mode: 'readwrite'});
      abortCheck(signal);
      await unused(parent, root.dataset.folder);
      cancel.hidden = false;
      say('Verificando la entrega seleccionada antes de crear la copia…');
      const plan = await (await response(fetch(base + 'plan/', {method: 'POST', headers: {'X-CSRFToken': csrf}, signal}))).json();
      validPlan(plan);
      if (await digest(new TextEncoder().encode(plan.manifest)) !== plan.manifest_hash) throw new Error('El manifiesto no coincide con la entrega.');
      abortCheck(signal); await unused(parent, plan.folder);
      outputRoot = await parent.getDirectoryHandle(plan.folder, {create: true});
      for await (const _ of outputRoot.keys()) throw new Error('La carpeta se ocupó durante la preparación. Elige otro destino.');
      await writeText(outputRoot, 'INCOMPLETA.txt', 'Exportación en curso o interrumpida. NO DISTRIBUIR. Usa un destino nuevo si no terminó.\n');
      progress.hidden = false; progress.value = 0;
      let advanced = 0, count = 0;
      const advance = bytes => { advanced += bytes.length; progress.value = Math.min(99, Math.floor(100 * advanced / (2 * plan.total_bytes))); };
      for (const item of plan.files) {
        abortCheck(signal);
        const [category, name] = item.path.split('/');
        say('Copiando ' + (count + 1) + ' de ' + plan.files.length + ': ' + category + ' / ' + name);
        const res = await response(fetch(plan.download, {headers: {'X-Export-Ticket': item.ticket}, signal}));
        if (!res.body || !res.headers.get('Content-Type')?.startsWith('image/tiff')) throw new Error('No se recibió el TIFF esperado.');
        const group = await outputRoot.getDirectoryHandle(category, {create: true});
        const handle = await freshFile(group, name);
        const writable = await handle.createWritable();
        try {
          await checkedStream(res.body, item, plan.chunk_size, signal, async bytes => { await writable.write(bytes); advance(bytes); });
          await writable.close();
        } catch (error) { await writable.abort().catch(() => {}); throw error; }
        say('Comprobando la copia guardada: ' + (count + 1) + ' de ' + plan.files.length);
        const file = await handle.getFile();
        if (file.size !== item.size) throw new Error('El tamaño guardado no coincide.');
        await checkedStream(file.stream(), item, plan.chunk_size, signal, advance);
        count++;
      }
      abortCheck(signal);
      const manifest = await writeText(outputRoot, 'manifest.json', plan.manifest);
      if (await digest(await (await manifest.getFile()).arrayBuffer()) !== plan.manifest_hash) throw new Error('El manifiesto guardado no coincide.');
      abortCheck(signal);
      await outputRoot.removeEntry('INCOMPLETA.txt');
      complete = true; progress.value = 100; cancel.hidden = true;
      const success = 'Exportación completa y verificada: ' + parent.name + ' / ' + plan.folder + '. ' + count + ' TIFF. Puedes distribuir esta carpeta.';
      say(success);
      // El servidor registra lo informado por el navegador, sin atribuirse acceso al destino.
      try {
        await response(fetch(base + 'registro/', {method: 'POST', headers: {'X-CSRFToken': csrf, 'Content-Type': 'application/json'},
                      body: JSON.stringify({ticket: plan.receipt, completed: true}), signal}));
      } catch (_) { say(success + ' El registro en el historial no quedó confirmado; no necesitas repetir la copia.'); }
    } catch (error) {
      const detail = error.name === 'AbortError' ? 'Exportación cancelada.' : error.message || 'No fue posible exportar.';
      say(detail + (outputRoot && !complete ? ' La carpeta parcial no debe distribuirse. Conserva su marca INCOMPLETA y elige otro destino para reintentar.' : ' No se completó ninguna copia.'));
    } finally {
      busy = false; choose.disabled = false; cancel.hidden = true; root.setAttribute('aria-busy', 'false');
    }
  });
})();
