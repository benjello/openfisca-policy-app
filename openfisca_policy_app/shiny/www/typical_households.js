// Typical households: sliding in the browser (taken from ceq-tunisie-shiny www/cas_types.js, 17/12/2026).
// The server sends (message « th_grid ») the waterfall values precomputed at each point of the grid of the side
// view. Hovering or dragging on the side view or the rates figure (or the slider) updates the waterfall and the
// vertical lines of both figures without a round trip; on release the wage is sent back to the server (table,
// notes, title). A click freezes the wage.
// Alignment (18/12/2026, from ceq-tunisie-shiny 469f724 and 6d67d30): the slider, the line of the side view and
// the line of the rates figure designate the same grid point; the track of the slider is set on the wage axis of
// the figures (align) and the slider follows the hover (preview, not sent to the server).
(function () {
  let G = null;            // {wages, x, names, concepts, y, base, text, hovertext, ranges, line, rates_x}
  let dragging = false, last = -1;
  const FIGURES = ['th_side', 'th_rates'];
  const fig = id => document.querySelector('#' + id + ' .js-plotly-plot');
  const slider = () => window.jQuery && jQuery('#th_cursor').data('ionRangeSlider');
  // usable rates figure (drawn, with a visible abscissa)
  const ratesOn = r => r && r._fullLayout && r._fullLayout.xaxis && r._fullLayout.xaxis.visible !== false &&
    r.data && r.data.length > 0;

  function index(w) {
    if (!G || !(G.wages.length > 1) || !isFinite(w)) return -1;
    const step = G.wages[1] - G.wages[0];
    return Math.max(0, Math.min(G.wages.length - 1, Math.round(w / step)));
  }
  function nearest(v, xs) {                 // rates against the starting income: nearest point
    if (!isFinite(v) || !xs || !xs.length) return -1;
    let k = 0;
    for (let j = 1; j < xs.length; j++) if (Math.abs(xs[j] - v) < Math.abs(xs[k] - v)) k = j;
    return k;
  }

  function axis(w, range) {
    if (!range) return;
    const r = w.layout.yaxis && w.layout.yaxis.range;
    if (!r || Math.abs(r[0] - range[0]) > 1e-6 || Math.abs(r[1] - range[1]) > 1e-6) {
      Plotly.relayout(w, {'yaxis.range': range.slice()});
    }
  }

  function vline(x, dash) {
    const l = Object.assign({}, G.line, {x0: x, x1: x});
    l.line = Object.assign({}, G.line.line, {dash: dash});
    return l;
  }

  function apply(i) {
    if (!G || i < 0 || !window.Plotly) return;
    const w = fig('th_waterfall'), c = fig('th_side'), r = fig('th_rates');
    if (w && w.data && w.data[0] && JSON.stringify(w.data[0].x) === JSON.stringify(G.x)) {
      Plotly.restyle(w, {y: [G.y[i]], base: [G.base[i]], text: [G.text[i]], hovertext: [G.hovertext[i]]}, [0]);
      axis(w, G.ranges && G.ranges[i]);
    }
    if (!G.line) return;
    const dash = inside && !frozen ? 'dot' : 'solid';           // dotted: preview
    if (c) Plotly.relayout(c, {shapes: [vline(G.wages[i], dash)]});
    if (ratesOn(r)) Plotly.relayout(r, {shapes: [vline((G.rates_x || G.wages)[i], dash)]});
  }

  // Figure (side view or rates) under the pointer: plot area and band of the horizontal ticks.
  function figureUnder(ev) {
    for (const id of FIGURES) {
      const f = fig(id);
      if (id === 'th_rates' && !ratesOn(f)) continue;
      const z = f && f.querySelector('.nsewdrag');
      if (!z) continue;
      const r = z.getBoundingClientRect();
      if (ev.clientX >= r.left && ev.clientX <= r.right && ev.clientY >= r.top && ev.clientY <= r.bottom + 45) return id;
    }
    return null;
  }
  // Grid point under the pointer in figure ``id`` (while dragging: the figure where the drag started).
  function indexIn(ev, id) {
    const f = fig(id), z = f && f.querySelector('.nsewdrag');
    if (!z || !f._fullLayout) return -1;
    const x = f._fullLayout.xaxis.p2d(ev.clientX - z.getBoundingClientRect().left);
    if (id === 'th_rates' && G.rates_x && G.rates_x !== G.wages) return nearest(x, G.rates_x);
    return index(x);
  }

  // The slider follows the hover too, without sending anything to the server during the preview (``preview``: the
  // input change is cancelled, see « shiny:inputchanged »); ``programmed``: value set here (ignored by « change »).
  let preview = false, programmed = null, source = null;
  function setSlider(v) {
    const s = slider();
    if (!s || !isFinite(v)) return;
    programmed = Math.round(v);
    s.update({from: v});
  }
  function follow(ev, id) {
    const i = indexIn(ev, id);
    if (i < 0 || i === last) return;
    last = i;
    apply(i);
    preview = !dragging;
    setSlider(G.wages[i]);
  }
  if (window.jQuery) {
    jQuery(document).on('shiny:inputchanged', ev => { if (ev.name === 'th_cursor' && preview) ev.preventDefault(); });
  }

  // State shown before the preview (the wage of the case may be off the grid), restored when leaving without click.
  let before = null;
  function remember() {
    const w = fig('th_waterfall'), c = fig('th_side'), r = fig('th_rates');
    if (!w || !w.data || !w.data[0]) return null;
    const t = w.data[0], s = slider();
    const copy = f => (f && f.layout && f.layout.shapes ? JSON.parse(JSON.stringify(f.layout.shapes)) : null);
    return {cursor: s ? s.result.from : null, x: t.x, y: t.y.slice(), base: t.base.slice(), text: t.text.slice(),
            hovertext: t.hovertext.slice(),
            range: w.layout.yaxis && w.layout.yaxis.range ? w.layout.yaxis.range.slice() : null,
            shapes: copy(c), ratesShapes: ratesOn(r) ? copy(r) : null};
  }
  function restore(m) {
    const w = fig('th_waterfall'), c = fig('th_side'), r = fig('th_rates');
    if (!m || !window.Plotly) return;
    if (w && w.data && w.data[0] && JSON.stringify(w.data[0].x) === JSON.stringify(m.x)) {
      Plotly.restyle(w, {y: [m.y], base: [m.base], text: [m.text], hovertext: [m.hovertext]}, [0]);
      axis(w, m.range);
    }
    if (c && m.shapes) Plotly.relayout(c, {shapes: m.shapes});
    if (ratesOn(r) && m.ratesShapes) Plotly.relayout(r, {shapes: m.ratesShapes});
    preview = false;                                 // value already known by the server (not sent again)
    if (m.cursor !== null) setSlider(m.cursor);
  }

  let inside = false, frozen = false;
  function status() {
    const e = document.getElementById('th_status');
    if (e) e.textContent = frozen ? e.dataset.frozen : e.dataset.hover;
  }
  document.addEventListener('pointermove', ev => {
    if (!G || frozen) return;
    const id = dragging ? source : figureUnder(ev);
    if (id) {
      if (!inside) { inside = true; before = remember(); }
      follow(ev, id);
    } else if (inside) { inside = false; last = -1; restore(before); before = null; preview = false; status(); }
  });
  document.addEventListener('pointerdown', ev => {
    const id = G && figureUnder(ev);
    if (!id || ev.target.closest('.modebar')) return;
    if (frozen) {                                    // release: the hover resumes from this position
      frozen = false; inside = true; before = remember(); last = -1;
      follow(ev, id); status();
      return;
    }
    dragging = true; preview = false; source = id; last = -1; before = null;
    follow(ev, id);
  }, true);
  document.addEventListener('pointerup', () => {
    if (!dragging) return;
    dragging = false; source = null;
    if (last >= 0 && window.Shiny) {
      frozen = true; inside = false; preview = false;
      apply(last);                                   // solid lines: wage kept
      setSlider(G.wages[last]);
      Shiny.setInputValue('th_slide', G.wages[last], {priority: 'event'});
      status();
    }
  });

  // slider: both lines and the waterfall follow at once (the server follows, with its delay)
  if (window.jQuery) {
    jQuery(document).on('change', '#th_cursor', function () {
      const v = parseFloat(this.value);
      if (programmed !== null && Math.round(v) === programmed) { programmed = null; return; }   // set by the script
      if (!dragging) apply(index(v));
    });
  }

  // Track of the slider set on the plot area of the side view (the rates figure is aligned on it): the centre of
  // the handle runs along the wage axis, from its start to its end (ion.rangeSlider follows the width by itself).
  let margins = null;
  function align() {
    const c = fig('th_side'), box = document.querySelector('.th-cursor');
    const z = c && c.querySelector('.nsewdrag');
    const handle = box && box.querySelector('.irs-handle');
    if (!z || !handle || !handle.offsetWidth) return;
    const a = z.getBoundingClientRect(), b = box.getBoundingClientRect();
    if (!(a.width > 0) || !(b.width > 0)) return;
    const h = handle.offsetWidth / 2;
    const left = Math.round(a.left - b.left - h), right = Math.round(b.right - a.right - h);
    if (margins && margins[0] === left && margins[1] === right) return;
    margins = [left, right];
    box.style.setProperty('--th-cursor-left', left + 'px');
    box.style.setProperty('--th-cursor-right', right + 'px');
  }
  window.addEventListener('resize', () => setTimeout(align, 50));

  // Incomes: remove / restore (pills, legend of the side view) and cross highlight.
  function hiddenNow() {
    return Array.from(document.querySelectorAll('#th_pills_list .th-pill.masked')).map(b => b.dataset.name);
  }
  function toggleIncome(name) {
    const m = new Set(hiddenNow());
    if (m.has(name)) m.delete(name); else m.add(name);
    if (window.Shiny) Shiny.setInputValue('th_hidden', Array.from(m));
  }
  document.addEventListener('click', ev => {
    const b = ev.target.closest && ev.target.closest('#th_pills_list .th-pill');
    if (b && !b.disabled) toggleIncome(b.dataset.name);
  });

  let sideOpacities = null;
  function highlight(name) {
    const w = fig('th_waterfall'), c = fig('th_side');
    if (!window.Plotly) return;
    if (c && c.data) {
      if (!sideOpacities) sideOpacities = c.data.map(t => (t.opacity === undefined ? 1 : t.opacity));
      if (c.data.some(t => t.name === name)) Plotly.restyle(c, {opacity: c.data.map(t => (t.name === name ? 1 : 0.15))});
    }
    if (w && w.data && w.data[0] && G && G.names && w.data[0].x.length === G.names.length) {
      Plotly.restyle(w, {'marker.opacity': [G.names.map(x => (x === name ? 1 : 0.3))]}, [0]);
    }
  }
  function clear() {
    const w = fig('th_waterfall'), c = fig('th_side');
    if (!window.Plotly) return;
    if (c && c.data && sideOpacities && sideOpacities.length === c.data.length) Plotly.restyle(c, {opacity: sideOpacities});
    sideOpacities = null;
    if (w && w.data && w.data[0]) Plotly.restyle(w, {'marker.opacity': 1}, [0]);
  }
  document.addEventListener('mouseover', ev => {
    const b = ev.target.closest && ev.target.closest('#th_pills_list .th-pill');
    if (b) highlight(b.dataset.name);
  });
  document.addEventListener('mouseout', ev => {
    const b = ev.target.closest && ev.target.closest('#th_pills_list .th-pill');
    if (b && !b.contains(ev.relatedTarget)) clear();
  });

  // Plotly hooks (the server recreates the figures: hook again when needed).
  function hook() {
    const w = fig('th_waterfall'), c = fig('th_side');
    if (w && w.on && !w._thHooked) {
      w._thHooked = true;
      w.on('plotly_hover', d => { const p = d.points && d.points[0]; if (p && G && G.names) highlight(G.names[p.pointNumber]); });
      w.on('plotly_unhover', clear);
    }
    if (c && c.on && !c._thHooked) {
      c._thHooked = true;
      c.on('plotly_legendclick', d => {
        const name = d.data[d.curveNumber].name;
        if (G && G.concepts && G.concepts.indexOf(name) >= 0) { toggleIncome(name); return false; }
        return true;
      });
      c.on('plotly_legenddoubleclick', () => false);
    }
  }
  setInterval(() => { hook(); align(); }, 500);

  function register() { Shiny.addCustomMessageHandler('th_grid', m => { G = m; setTimeout(status, 0); }); }
  if (window.Shiny && Shiny.addCustomMessageHandler) register();
  else if (window.jQuery) jQuery(document).one('shiny:connected', register);
})();
