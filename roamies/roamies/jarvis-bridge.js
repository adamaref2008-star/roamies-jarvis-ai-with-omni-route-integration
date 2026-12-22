// jarvis-bridge.js — JARVIS / Ultron as the brain of the Roamies overlay.
//
// In the Roamies app a Node "sidecar" turns a model's draw call into resolved 'draw' events. Here JARVIS does the
// thinking and finding (core/screenview gives the exact rectangles), and this file does the last, purely mechanical
// step the sidecar did: part ids, corner radii, quiz answers and flowchart layers. Then it hands the event to the
// unchanged host.js exactly as the sidecar would.
//
// shapeRadius and flowLayers are copied from Roamies (showcase/tauri/sidecar/draw.mjs, AGPL-3.0, see
// ../LICENSE-AGPL-3.0.txt); the rest is new.
(() => {
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  function shapeRadius(w, h, role = '', r) {
    if (r != null && Number.isFinite(r)) return Math.max(0, r);
    const short = Math.min(w, h), long = Math.max(w, h), ro = String(role).toLowerCase();
    if (/check|radio|switch|toggle/.test(ro) && long <= 40) return short / 2;
    if (/field|text ?area|combo|search|table|list|group|image|web|scroll|window|area|cell|row|outline/.test(ro)) return clamp(short * 0.12, 4, 12);
    if (short <= 56) return short / 2;
    if (long <= 120 && long < short * 1.4) return short / 2;
    return clamp(short * 0.12, 8, 18);
  }
  function flowLayers(nodes, links) {
    const ids = nodes.map((n) => n.id), out = new Map(ids.map((id) => [id, []]));
    const edges = links.map((l, k) => ({ k, a: l.from, b: l.to })).filter((e) => e.a !== e.b && out.has(e.a) && out.has(e.b));
    for (const e of edges) out.get(e.a).push(e);
    const state = new Map(), back = new Set();
    const visit = (id) => {
      state.set(id, 1);
      for (const e of out.get(id)) { const st = state.get(e.b); if (st === 1) back.add(e.k); else if (!st) visit(e.b); }
      state.set(id, 2);
    };
    const fed = new Set(edges.map((e) => e.b));
    for (const id of [...ids.filter((x) => !fed.has(x)), ...ids]) if (!state.get(id)) visit(id);
    const dag = edges.map((e) => (back.has(e.k) ? { k: e.k, a: e.b, b: e.a } : e));
    const rank = new Map(ids.map((id) => [id, 0]));
    for (let pass = 0; pass < ids.length; pass++) {
      let moved = false;
      for (const e of dag) if (rank.get(e.b) < rank.get(e.a) + 1) { rank.set(e.b, rank.get(e.a) + 1); moved = true; }
      if (!moved) break;
    }
    const into = new Set(dag.map((e) => e.b));
    for (const id of ids) { if (into.has(id)) continue; const kids = dag.filter((e) => e.a === id).map((e) => rank.get(e.b)); if (kids.length) rank.set(id, Math.min(...kids) - 1); }
    const depth = Math.max(...rank.values()) + 1, layers = Array.from({ length: depth }, () => []), via = {}, segs = [];
    for (const id of ids) layers[rank.get(id)].push(id);
    for (const e of dag) {
      const chain = [e.a];
      for (let r = rank.get(e.a) + 1; r < rank.get(e.b); r++) { const d = `~${e.k}.${r}`; layers[r].push(d); chain.push(d); }
      chain.push(e.b);
      if (chain.length > 2) via[e.k] = chain.slice(1, -1);
      for (let j = 1; j < chain.length; j++) segs.push([chain[j - 1], chain[j]]);
    }
    const pos = new Map();
    const index = () => layers.forEach((l) => l.forEach((id, j) => pos.set(id, j)));
    index();
    for (let sweep = 0; sweep < 4; sweep++) {
      const down = sweep % 2 === 0;
      for (let r = down ? 1 : depth - 2; down ? r < depth : r >= 0; r += down ? 1 : -1) {
        const near = new Set(layers[r + (down ? -1 : 1)]);
        const mid = (id) => { const ns = segs.filter(([a, b]) => (down ? b === id && near.has(a) : a === id && near.has(b))).map(([a, b]) => pos.get(down ? a : b)); return ns.length ? ns.reduce((x, y) => x + y, 0) / ns.length : pos.get(id); };
        const want = new Map(layers[r].map((id) => [id, mid(id)]));
        layers[r].sort((a, b) => want.get(a) - want.get(b) || pos.get(a) - pos.get(b));
        index();
      }
    }
    return { layers, via, back: [...back] };
  }

  const same = (s) => String(s).trim().replace(/\s+/g, ' ').toLowerCase();
  const SILENT = new Set(['emote', 'sfx', 'copy', 'open', 'handoff', 'type']);
  let part = 0, seq = 0;

  // spec: { beats: [{ say, wait, marks: [{ kind, at: { rect: [x, y, w, h] (global CSS px), role, name }, …card fields }] }], deep }
  window.__jarvisDraw = (spec) => {
    try {
      const beats = (spec.beats || []).map((b, i) => {
        const marks = (b.marks || []).map((m) => {
          const o = { ...m };
          if (o.at && Array.isArray(o.at.rect)) {
            const [, , w, h] = o.at.rect;
            o.at = { rect: o.at.rect.map((v) => Math.round(v)), r: shapeRadius(w, h, o.at.role || '', m.r), role: o.at.role || '', name: o.at.name || '' };
          }
          if (o.kind === 'flow' && o.nodes && o.links) o.lay = flowLayers(o.nodes, o.links);
          if (o.kind === 'quiz' && o.questions) o.questions = o.questions.map((q) => ({ ...q, right: (q.options || []).map(same).indexOf(same(q.answer)) }));
          if (!SILENT.has(o.kind)) o.part = `j${++part}`;
          return o;
        });
        const say = String(b.say || '');
        return { say, caption: say, voiced: false, wait: b.wait || null, n: (spec.seg || 0) + i + 1, marks,
                 ...(b.read && !spec.fast ? { read: b.read } : {}) };
      });
      // Pen speed for this drawing: quick drawings fly, thorough lessons take their time.
      window.Roamie.inkSpeed = spec.fast ? 3.5 : spec.slow ? 0.9 : 1.3;
      const id = spec.id || `jarvis-${++seq}`, seg = spec.seg || 0;
      window.__roamieHost({ kind: 'agent', e: { type: 'draw', id, seg, beats, edits: [], last: spec.last !== false, win: spec.win || null, busy: [], ...(spec.deep ? { deep: true } : {}) } });
      return id;
    } catch (e) { console.error('jarvisDraw', e); return ''; }
  };
  window.__jarvisClear = () => { try { window.__roamieHost({ kind: 'agent', e: { type: 'ink_clear', all: true } }); } catch (e) { /* */ } };
})();
