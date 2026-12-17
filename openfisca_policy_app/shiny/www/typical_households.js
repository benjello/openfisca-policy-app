// Typical households: sliding in the browser (taken from ceq-tunisie-shiny www/cas_types.js, 17/12/2026).
// The server sends (message « th_grid ») the waterfall values precomputed at each point of the grid of the side
// view. Hovering or dragging on the side view (or the slider) updates the waterfall and the vertical line without a
// round trip; on release the wage is sent back to the server (table, notes, title). A click freezes the wage.
(function () {
  let G = null;            // {wages, x, names, concepts, y, base, text, hovertext, ranges, line}
  let dragging = false, last = -1;
  const fig = id => document.querySelector('#' + id + ' .js-plotly-plot');
  const slider = () => window.jQuery && jQuery('#th_cursor').data('ionRangeSlider');

  function index(w) {
    if (!G || !(G.wages.length > 1) || !isFinite(w)) return -1;
    const step = G.wages[1] - G.wages[0];
    return Math.max(0, Math.min(G.wages.length - 1, Math.round(w / step)));
  }

  function axis(w, range) {
    if (!range) return;
    const r = w.layout.yaxis && w.layout.yaxis.range;
    if (!r || Math.abs(r[0] - range[0]) > 1e-6 || Math.abs(r[1] - range[1]) > 1e-6) {
      Plotly.relayout(w, {'yaxis.range': range.slice()});
    }
  }

  function apply(i) {
    if (!G || i < 0 || !window.Plotly) return;
    const w = fig('th_waterfall'), c = fig('th_side');
    if (w && w.data && w.data[0] && JSON.stringify(w.data[0].x) === JSON.stringify(G.x)) {
      Plotly.restyle(w, {y: [G.y[i]], base: [G.base[i]], text: [G.text[i]], hovertext: [G.hovertext[i]]}, [0]);
      axis(w, G.ranges && G.ranges[i]);
    }
    if (c && G.line) {
      const l = Object.assign({}, G.line, {x0: G.wages[i], x1: G.wages[i]});
      l.line = Object.assign({}, G.line.line, {dash: inside && !frozen ? 'dot' : 'solid'});
      Plotly.relayout(c, {shapes: [l]});
    }
  }

  function zone() {
    const c = fig('th_side');
    return c && c.querySelector('.nsewdrag');
  }

  function xOf(ev) {
    const c = fig('th_side'), z = zone();
    if (!z || !c._fullLayout) return NaN;
    return c._fullLayout.xaxis.p2d(ev.clientX - z.getBoundingClientRect().left);
  }

  function inSide(ev) {
    const z = zone();
    if (!z) return false;
    const r = z.getBoundingClientRect();         // plot area + band of the horizontal ticks
    return ev.clientX >= r.left && ev.clientX <= r.right && ev.clientY >= r.top && ev.clientY <= r.bottom + 45;
  }

  function follow(ev) {
    const i = index(xOf(ev));
    if (i < 0 || i === last) return;
    last = i;
    apply(i);
    if (dragging) { const s = slider(); if (s) s.update({from: G.wages[i]}); }
  }

  let before = null;
  function remember() {
    const w = fig('th_waterfall'), c = fig('th_side');
    if (!w || !w.data || !w.data[0]) return null;
    const t = w.data[0];
    return {x: t.x, y: t.y.slice(), base: t.base.slice(), text: t.text.slice(), hovertext: t.hovertext.slice(),
            range: w.layout.yaxis && w.layout.yaxis.range ? w.layout.yaxis.range.slice() : null,
            shapes: c && c.layout.shapes ? JSON.parse(JSON.stringify(c.layout.shapes)) : null};
  }
  function restore(m) {
    const w = fig('th_waterfall'), c = fig('th_side');
    if (!m || !window.Plotly) return;
    if (w && w.data && w.data[0] && JSON.stringify(w.data[0].x) === JSON.stringify(m.x)) {
      Plotly.restyle(w, {y: [m.y], base: [m.base], text: [m.text], hovertext: [m.hovertext]}, [0]);
      axis(w, m.range);
    }
    if (c && m.shapes) Plotly.relayout(c, {shapes: m.shapes});
  }

  let inside = false, frozen = false;
  function status() {
    const e = document.getElementById('th_status');
    if (e) e.textContent = frozen ? e.dataset.frozen : e.dataset.hover;
  }
  document.addEventListener('pointermove', ev => {
    if (!G || frozen) return;
    if (dragging || inSide(ev)) {
      if (!inside) { inside = true; before = remember(); }
      follow(ev);
    } else if (inside) { inside = false; last = -1; restore(before); before = null; status(); }
  });
  document.addEventListener('pointerdown', ev => {
    if (!G || !inSide(ev) || ev.target.closest('.modebar')) return;
    if (frozen) {
      frozen = false; inside = true; before = remember(); last = -1;
      follow(ev); status();
      return;
    }
    dragging = true; last = -1; before = null;
    follow(ev);
  }, true);
  document.addEventListener('pointerup', () => {
    if (!dragging) return;
    dragging = false;
    if (last >= 0 && window.Shiny) {
      frozen = true; inside = false;
      apply(last);
      const s = slider(); if (s) s.update({from: G.wages[last]});
      Shiny.setInputValue('th_slide', G.wages[last], {priority: 'event'});
      status();
    }
  });

  if (window.jQuery) {
    jQuery(document).on('change', '#th_cursor', function () {
      if (!dragging) apply(index(parseFloat(this.value)));
    });
  }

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
  setInterval(hook, 500);

  function register() { Shiny.addCustomMessageHandler('th_grid', m => { G = m; setTimeout(status, 0); }); }
  if (window.Shiny && Shiny.addCustomMessageHandler) register();
  else if (window.jQuery) jQuery(document).one('shiny:connected', register);
})();
