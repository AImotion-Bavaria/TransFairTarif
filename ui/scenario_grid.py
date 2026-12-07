# -*- coding: utf-8 -*-
"""
Drag-and-Drop-Raster für die Zuordnung der Dateien.

Zeilen = Tarifszenarien, Spalten = Mobilitätsangebote, Zellen = Dateien.
- Dateien als Kacheln zwischen Zellen verschieben; auf eine belegte Zelle
  gezogen, tauschen die beiden Dateien die Plätze.
- Bereich "Nicht zugeordnet" nimmt Dateien auf und gibt sie wieder ab.
- Zeilen- und Spaltennamen direkt umbenennen, Zeilen und Spalten
  hinzufügen und löschen, Szenarien per Häkchen ausschließen.

Gebaut mit st.components.v2 (Streamlit >= 1.51): HTML/JS im Browser,
der aktuelle Stand kommt als Komponenten-Zustand "layout" nach Python.
Datenformat: siehe processing/bulk_assign.py (initial_layout).
"""

import streamlit as st


CSS = """
.sg-root {
  font-family: var(--st-font, "Source Sans Pro", sans-serif);
  font-size: 14px;
  color: var(--st-text-color, #31333f);
}
.sg-wrap { overflow-x: auto; }
.sg-table { border-collapse: separate; border-spacing: 0; width: 100%; }
.sg-table th, .sg-table td {
  border-bottom: 1px solid var(--st-border-color, #e6e9ef);
  padding: 4px 6px;
  vertical-align: middle;
}
.sg-table thead th {
  background: var(--st-secondary-background-color, #f0f2f6);
  text-align: left;
  font-weight: 600;
}
.sg-head { display: flex; align-items: center; gap: 4px; }
.sg-name {
  border: 1px solid transparent;
  background: transparent;
  font: inherit;
  color: inherit;
  padding: 3px 5px;
  border-radius: 4px;
  min-width: 150px;
  width: 100%;
  box-sizing: border-box;
}
.sg-name:hover { border-color: var(--st-border-color, #d0d4dc); }
.sg-name:focus { outline: none; border-color: var(--st-primary-color, #ff4b4b); background: white; }
.sg-name.sg-dup { border-color: #c0392b; background: #fdecea; }
thead .sg-name { font-weight: 600; }
.sg-x {
  border: none; background: transparent; cursor: pointer;
  color: #9aa0aa; font-size: 15px; padding: 0 4px; line-height: 1;
}
.sg-x:hover { color: #c0392b; }
.sg-cell {
  min-width: 150px;
  height: 34px;
  border-radius: 6px;
  outline: 1px dashed transparent;
  outline-offset: -3px;
}
.sg-cell.sg-empty { outline-color: #e0a9a4; background: #fff7f6; }
.sg-over { outline: 2px dashed var(--st-primary-color, #ff4b4b) !important; background: #fff1f0 !important; }
.sg-chip {
  display: inline-block;
  max-width: 230px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  padding: 3px 9px;
  margin: 2px;
  border-radius: 12px;
  background: #e8eef9;
  border: 1px solid #c7d4ee;
  cursor: grab;
  user-select: none;
}
.sg-chip:active { cursor: grabbing; }
.sg-chip.sg-dragging { opacity: 0.4; }
.sg-status { white-space: nowrap; font-size: 13px; }
.sg-ok { color: #1e8449; }
.sg-miss { color: #c0392b; }
.sg-off { opacity: 0.45; }
.sg-btn {
  border: 1px solid var(--st-border-color, #d0d4dc);
  background: white;
  border-radius: 6px;
  padding: 3px 10px;
  cursor: pointer;
  font: inherit;
  white-space: nowrap;
}
.sg-btn:hover { border-color: var(--st-primary-color, #ff4b4b); color: var(--st-primary-color, #ff4b4b); }
.sg-bar { display: flex; gap: 8px; margin: 8px 0; }
.sg-pool {
  margin-top: 10px;
  padding: 8px;
  min-height: 44px;
  border: 2px dashed var(--st-border-color, #d0d4dc);
  border-radius: 8px;
}
.sg-pool-title { font-size: 13px; color: #6b7280; margin-bottom: 4px; }
"""


JS = """
export default function (component) {
  const { data, setStateValue, parentElement } = component;

  let root = parentElement.querySelector('.sg-root');
  if (!root) {
    root = document.createElement('div');
    root.className = 'sg-root';
    parentElement.appendChild(root);
  }

  // Eigenen Stand behalten, solange Python keine neue Version schickt
  // (neue Dateien oder "Automatische Zuordnung wiederherstellen").
  if (!root.__sg || root.__sg.version !== data.version) {
    root.__sg = {
      version: data.version,
      layout: JSON.parse(JSON.stringify(data.layout)),
      drag: null,
      seq: 0
    };
  }
  const S = root.__sg;
  const L = S.layout;
  L.cells = L.cells || {};
  L.pool = L.pool || [];

  const newId = (p) => p + Date.now().toString(36) + (S.seq++);

  function commit() {
    setStateValue('layout', { version: S.version, layout: JSON.parse(JSON.stringify(L)) });
    render();
  }

  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }

  // Datei von ihrem bisherigen Platz entfernen, Platz zurückgeben
  function takeFrom(src) {
    if (src.type === 'cell') {
      const f = (L.cells[src.row] || {})[src.col];
      if (L.cells[src.row]) delete L.cells[src.row][src.col];
      return f;
    }
    const i = L.pool.indexOf(src.file);
    if (i >= 0) L.pool.splice(i, 1);
    return src.file;
  }

  function dropOnCell(rowId, colId) {
    const src = S.drag;
    if (!src) return;
    if (src.type === 'cell' && src.row === rowId && src.col === colId) return;
    L.cells[rowId] = L.cells[rowId] || {};
    const existing = L.cells[rowId][colId];
    const file = takeFrom(src);
    L.cells[rowId][colId] = file;
    // Belegte Zelle: Dateien tauschen
    if (existing && existing !== file) {
      if (src.type === 'cell') {
        L.cells[src.row] = L.cells[src.row] || {};
        L.cells[src.row][src.col] = existing;
      } else {
        L.pool.push(existing);
      }
    }
    S.drag = null;
    commit();
  }

  function dropOnPool() {
    const src = S.drag;
    if (!src || src.type === 'pool') return;
    const file = takeFrom(src);
    if (file) L.pool.push(file);
    S.drag = null;
    commit();
  }

  function makeDropZone(node, onDrop) {
    node.addEventListener('dragover', (e) => { e.preventDefault(); node.classList.add('sg-over'); });
    node.addEventListener('dragleave', () => node.classList.remove('sg-over'));
    node.addEventListener('drop', (e) => { e.preventDefault(); node.classList.remove('sg-over'); onDrop(); });
  }

  function chip(file, src) {
    const c = el('span', 'sg-chip', file);
    c.title = file;
    c.draggable = true;
    c.addEventListener('dragstart', (e) => {
      S.drag = Object.assign({ file }, src);
      e.dataTransfer.setData('text/plain', file);
      e.dataTransfer.effectAllowed = 'move';
      c.classList.add('sg-dragging');
    });
    c.addEventListener('dragend', () => c.classList.remove('sg-dragging'));
    return c;
  }

  function nameInput(value, onChange, isDup) {
    const i = el('input', 'sg-name' + (isDup ? ' sg-dup' : ''));
    i.value = value;
    i.addEventListener('change', () => onChange(i.value));
    i.addEventListener('keydown', (e) => { if (e.key === 'Enter') i.blur(); });
    return i;
  }

  function dups(list) {
    const seen = {}, d = new Set();
    list.forEach((n) => { const k = n.trim(); if (!k) return; if (seen[k]) d.add(k); seen[k] = true; });
    return d;
  }

  function render() {
    root.innerHTML = '';
    const colDup = dups(L.columns.map((c) => c.name));
    const rowDup = dups(L.rows.filter((r) => r.use !== false).map((r) => r.name));

    const wrap = el('div', 'sg-wrap');
    const table = el('table', 'sg-table');
    const thead = el('thead');
    const hr = el('tr');

    const corner = el('th', null, 'Tarifszenario');
    corner.colSpan = 2;
    hr.appendChild(corner);

    L.columns.forEach((col) => {
      const th = el('th');
      const h = el('div', 'sg-head');
      h.appendChild(nameInput(col.name, (v) => { col.name = v; commit(); }, colDup.has(col.name.trim())));
      const x = el('button', 'sg-x', '✕');
      x.title = 'Spalte löschen (Dateien kommen zu „Nicht zugeordnet“)';
      x.addEventListener('click', () => {
        L.rows.forEach((r) => {
          const f = (L.cells[r.id] || {})[col.id];
          if (f) { L.pool.push(f); delete L.cells[r.id][col.id]; }
        });
        L.columns = L.columns.filter((c) => c.id !== col.id);
        commit();
      });
      h.appendChild(x);
      th.appendChild(h);
      hr.appendChild(th);
    });

    const thAdd = el('th');
    const addCol = el('button', 'sg-btn', '+ Spalte');
    addCol.title = 'Mobilitätsangebot hinzufügen';
    addCol.addEventListener('click', () => {
      L.columns.push({ id: newId('c'), name: 'Neues Angebot' });
      commit();
    });
    thAdd.appendChild(addCol);
    hr.appendChild(thAdd);

    hr.appendChild(el('th', null, 'Status'));
    thead.appendChild(hr);
    table.appendChild(thead);

    const tbody = el('tbody');
    L.rows.forEach((row) => {
      const tr = el('tr', row.use === false ? 'sg-off' : null);

      const tdUse = el('td');
      const cb = el('input');
      cb.type = 'checkbox';
      cb.checked = row.use !== false;
      cb.title = 'Szenario übernehmen';
      cb.addEventListener('change', () => { row.use = cb.checked; commit(); });
      tdUse.appendChild(cb);
      tr.appendChild(tdUse);

      const tdName = el('td');
      const h = el('div', 'sg-head');
      h.appendChild(nameInput(row.name, (v) => { row.name = v; commit(); },
        row.use !== false && rowDup.has(row.name.trim())));
      const x = el('button', 'sg-x', '✕');
      x.title = 'Zeile löschen (Dateien kommen zu „Nicht zugeordnet“)';
      x.addEventListener('click', () => {
        Object.values(L.cells[row.id] || {}).forEach((f) => { if (f) L.pool.push(f); });
        delete L.cells[row.id];
        L.rows = L.rows.filter((r) => r.id !== row.id);
        commit();
      });
      h.appendChild(x);
      tdName.appendChild(h);
      tr.appendChild(tdName);

      const missing = [];
      L.columns.forEach((col) => {
        const f = (L.cells[row.id] || {})[col.id];
        const td = el('td', 'sg-cell' + (f ? '' : ' sg-empty'));
        if (f) td.appendChild(chip(f, { type: 'cell', row: row.id, col: col.id }));
        else missing.push(col.name);
        makeDropZone(td, () => dropOnCell(row.id, col.id));
        tr.appendChild(td);
      });

      tr.appendChild(el('td'));

      const ok = missing.length === 0 && L.columns.length > 0;
      tr.appendChild(el('td', 'sg-status ' + (ok ? 'sg-ok' : 'sg-miss'),
        row.use === false ? 'ausgeschlossen' : (ok ? '✓ vollständig' : 'fehlt: ' + missing.join(', '))));
      tbody.appendChild(tr);
    });
    table.appendChild(tbody);
    wrap.appendChild(table);
    root.appendChild(wrap);

    const bar = el('div', 'sg-bar');
    const addRow = el('button', 'sg-btn', '+ Tarifszenario');
    addRow.addEventListener('click', () => {
      const id = newId('r');
      L.rows.push({ id, name: 'Neues Szenario ' + (L.rows.length + 1), use: true });
      L.cells[id] = {};
      commit();
    });
    bar.appendChild(addRow);
    root.appendChild(bar);

    const pool = el('div', 'sg-pool');
    pool.appendChild(el('div', 'sg-pool-title',
      'Nicht zugeordnet (' + L.pool.length + '): Dateien hierher ziehen, um sie aus der Tabelle zu nehmen, oder von hier in eine Zelle ziehen.'));
    L.pool.forEach((f) => pool.appendChild(chip(f, { type: 'pool' })));
    makeDropZone(pool, dropOnPool);
    root.appendChild(pool);
  }

  render();
}
"""


_component = st.components.v2.component(
    "tft_scenario_grid",
    css=CSS,
    js=JS,
)


def scenario_grid(layout, version, key):
    """
    Zeigt das Raster und gibt den aktuellen Stand zurück.

    layout  : Startstand (siehe processing/bulk_assign.initial_layout)
    version : ändert sich, wenn der Startstand neu gesetzt werden soll
    """
    # Letzten Stand aus dem Browser als Grundlage nehmen. Wird die
    # Komponente neu aufgebaut (z. B. weil darüber ein Element dazukommt),
    # zeigt sie so den aktuellen Stand und nicht den Startstand.
    try:
        prev = st.session_state[key]["layout"]
    except (KeyError, TypeError):
        prev = None
    if isinstance(prev, dict) and prev.get("version") == version:
        layout = prev["layout"]

    result = _component(
        key=key,
        data={"layout": layout, "version": version},
        on_layout_change=lambda: None,
    )
    state = getattr(result, "layout", None)
    if isinstance(state, dict) and state.get("version") == version:
        return state["layout"]
    return layout
