(() => {
  'use strict';
  const dialog = document.querySelector('#board-dialog');
  if (!dialog) return;
  const message = document.querySelector('#board-message');
  const targetField = document.querySelector('#board-target-field');
  const target = document.querySelector('#board-target');
  const send = document.querySelector('#board-send');
  const next = document.querySelector('#board-continue');
  const feedback = document.querySelector('#board-feedback');
  let selected = null, dragged = null, busy = false, dragX = 0, scrollFrame = 0;
  function scrollWhileDragging() {
    if (!dragged) { scrollFrame = 0; return; }
    const board = dragged.closest('.kanban'), bounds = board.getBoundingClientRect();
    if (dragX > bounds.right - 55) board.scrollLeft += 9;
    else if (dragX < bounds.left + 55) board.scrollLeft -= 9;
    scrollFrame = requestAnimationFrame(scrollWhileDragging);
  }
  function clearTargets() {
    document.querySelectorAll('.drop-target,.drop-active').forEach(el => el.classList.remove('drop-target','drop-active'));
  }
  function show(card) {
    selected = card; target.value = card.dataset.state;
    targetField.hidden = false; send.hidden = false; next.hidden = true;
    message.textContent = card.querySelector('h3').textContent + '. La tarjeta conservará su etapa hasta completar la acción.';
    dialog.showModal(); target.focus();
  }
  async function requestMove(card, column) {
    if (busy) return;
    busy = true; send.disabled = true;
    feedback.hidden = false; feedback.textContent = 'Comprobando el expediente y los permisos…';
    try {
      const response = await fetch(`/kanban/${card.dataset.work}/mover/`, {
        method: 'POST', credentials: 'same-origin',
        headers: {'Content-Type':'application/json','X-CSRFToken':document.querySelector('#board-csrf input').value},
        body: JSON.stringify({token:card.dataset.token,target:Number(column)})
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.message || 'No se pudo comprobar la acción.');
      feedback.textContent = data.message;
      if (data.kind === 'completed') { window.location.reload(); return; }
      if (data.kind === 'flow') {
        selected = card; message.textContent = data.message;
        targetField.hidden = true; send.hidden = true; next.hidden = false; next.href = data.url;
        if (!dialog.open) dialog.showModal(); next.focus();
      } else if (dialog.open) dialog.close();
    } catch (error) {
      feedback.textContent = error.message + ' La tarjeta conserva su etapa. Actualiza el tablero si cambió el expediente.';
      if (dialog.open) { message.textContent = feedback.textContent; next.hidden = true; }
    } finally { busy = false; send.disabled = false; clearTargets(); }
  }
  document.addEventListener('click', event => {
    const button = event.target.closest('[data-move]');
    if (button && !busy) show(button.closest('[data-work]'));
  });
  document.addEventListener('dragstart', event => {
    const handle = event.target.closest('[data-move]');
    if (!handle || busy) { event.preventDefault(); return; }
    dragged = handle.closest('[data-work]');
    dragX = event.clientX;
    if (!scrollFrame) scrollFrame = requestAnimationFrame(scrollWhileDragging);
    event.dataTransfer.effectAllowed = 'move'; event.dataTransfer.setData('text/plain',dragged.dataset.work);
    document.querySelectorAll('[data-column]').forEach(el => el.classList.add('drop-target'));
  });
  document.addEventListener('dragover', event => {
    const column = event.target.closest('[data-column]');
    if (!dragged || !column) return;
    dragX = event.clientX;
    event.preventDefault(); event.dataTransfer.dropEffect = 'move';
    document.querySelectorAll('.drop-active').forEach(el => el.classList.remove('drop-active'));
    column.classList.add('drop-active');
  });
  document.addEventListener('drop', event => {
    const column = event.target.closest('[data-column]');
    if (!dragged || !column) return;
    event.preventDefault(); const card = dragged; dragged = null; clearTargets();
    requestMove(card,column.dataset.column);
  });
  document.addEventListener('dragend', () => { dragged = null; clearTargets(); });
  send.addEventListener('click', () => { if (selected) requestMove(selected,target.value); });
  document.querySelector('#board-cancel').addEventListener('click', () => dialog.close());
  dialog.dataset.ready = 'true';
})();
