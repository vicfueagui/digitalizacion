(() => {
  'use strict';
  const list = document.getElementById('report-columns');
  if (!list) return;
  const status = document.getElementById('report-status');
  const search = document.getElementById('report-search');
  const fold = value => String(value).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const defaults = list.dataset.defaults.split(' ');
  const items = () => Array.from(list.children);
  const update = () => {
    const rows = items();
    const query = fold(search ? search.value.trim() : '');
    rows.forEach((row, i) => {
      row.hidden = !!query && !fold(row.dataset.search || row.dataset.column).includes(query);
      row.querySelector('[data-report-move="up"]').disabled = !!query || i === 0;
      row.querySelector('[data-report-move="down"]').disabled = !!query || i === rows.length - 1;
    });
    status.textContent = `${rows.filter(row => row.querySelector('input').checked).length} columnas seleccionadas. Actualiza la vista previa para revisar los cambios.`;
  };
  document.querySelectorAll('[data-report-select]').forEach(button => {
    button.disabled = false;
    button.addEventListener('click', () => {
      const mode = button.dataset.reportSelect;
      if (mode === 'defaults') {
        if (search) search.value = '';
        const rows = items();
        defaults.forEach(key => list.appendChild(rows.find(row => row.dataset.column === key)));
        rows.filter(row => !defaults.includes(row.dataset.column)).forEach(row => list.appendChild(row));
      }
      items().forEach(row => { row.querySelector('input').checked = mode === 'all' || (mode === 'defaults' && defaults.includes(row.dataset.column)); });
      update();
    });
  });
  list.addEventListener('change', update);
  if (search) search.addEventListener('input', update);
  list.addEventListener('click', event => {
    const button = event.target.closest('[data-report-move]');
    if (!button || button.disabled) return;
    const row = button.closest('li');
    if (button.dataset.reportMove === 'up' && row.previousElementSibling) list.insertBefore(row, row.previousElementSibling);
    else if (button.dataset.reportMove === 'down' && row.nextElementSibling) list.insertBefore(row.nextElementSibling, row);
    update();
    row.querySelector('input').focus();
  });
  update();
})();
