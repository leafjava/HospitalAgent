/* 南孔医晓 YiXiao — 共享动效（零依赖）
 * - [data-ink]      标题逐字“落墨”
 * - [data-reveal]   进入视口时淡入；[data-stagger] 的子元素依次出现
 * - [data-count]    数字滚动到目标值
 * - YX.tween / YX.restart / YX.clean / YX.ecg 供页面脚本调用
 * 遵守 prefers-reduced-motion：用户要求减少动效时，所有内容直接显示。
 */
(function () {
  const reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const YX = (window.YX = window.YX || {});
  YX.reduce = reduce;
  if (!reduce) document.documentElement.classList.add('yx-motion');

  // 去掉后端文本里的 emoji，保持纸墨风格统一
  YX.clean = function (s) {
    return String(s == null ? '' : s)
      .replace(/[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{2190}-\u{21FF}\u{FE0F}\u{200D}\u{20E3}]/gu, '')
      .replace(/^[\s·:：]+/, '')
      .trim();
  };

  // 重新触发一次 CSS 动画
  YX.restart = function (el, cls) {
    if (!el) return;
    el.classList.remove(cls);
    void el.offsetWidth;
    el.classList.add(cls);
  };

  // 数字补间
  YX.tween = function (el, to, opts) {
    if (!el) return;
    opts = opts || {};
    const dec = opts.dec || 0;
    const fmt = opts.fmt || (v => v.toLocaleString('zh-CN', { minimumFractionDigits: dec, maximumFractionDigits: dec }));
    const from = typeof el._yxv === 'number' ? el._yxv : (opts.from != null ? opts.from : 0);
    el._yxv = to;
    if (reduce || from === to) { el.textContent = fmt(to); return; }
    const dur = opts.dur || 900;
    const t0 = performance.now();
    cancelAnimationFrame(el._yxraf);
    const step = now => {
      const p = Math.min(1, (now - t0) / dur);
      const e = 1 - Math.pow(1 - p, 3);
      el.textContent = fmt(from + (to - from) * e);
      if (p < 1) el._yxraf = requestAnimationFrame(step);
    };
    el._yxraf = requestAnimationFrame(step);
  };

  // 标题逐字落墨
  YX.ink = function (el) {
    if (reduce || el._yxInked) return;
    el._yxInked = true;
    const base = parseInt(el.dataset.inkDelay || '0', 10);
    const gap = parseInt(el.dataset.inkGap || '70', 10);
    let i = 0;
    const walk = node => {
      Array.from(node.childNodes).forEach(ch => {
        if (ch.nodeType === 3) {
          const frag = document.createDocumentFragment();
          Array.from(ch.textContent).forEach(c => {
            if (/\s/.test(c)) { frag.appendChild(document.createTextNode(c)); return; }
            const s = document.createElement('span');
            s.className = 'ink-ch';
            s.style.animationDelay = (base + i * gap) + 'ms';
            s.textContent = c;
            frag.appendChild(s);
            i++;
          });
          ch.replaceWith(frag);
        } else if (ch.nodeType === 1 && ch.tagName !== 'BR') {
          walk(ch);
        }
      });
    };
    walk(el);
  };

  function countUp(el) {
    const raw = el.dataset.count;
    const to = parseFloat(raw);
    const dec = (raw.split('.')[1] || '').length;
    el._yxv = 0;
    YX.tween(el, to, { dec, dur: 1400, fmt: v => v.toFixed(dec) });
  }

  // 滚动心电图：hrFn() 返回当前心率，alertFn() 返回是否告警
  YX.ecg = function (svg, hrFn, alertFn) {
    if (!svg) return;
    const path = svg.querySelector('path');
    const W = 300, H = 60, mid = 34, N = 150;
    const pts = new Array(N).fill(mid);
    let phase = 0, last = performance.now();
    const beat = t => {               // t ∈ [0,1) 一个心动周期
      if (t < 0.08) return mid - 4 * Math.sin(t / 0.08 * Math.PI);          // P 波
      if (t < 0.14) return mid;
      if (t < 0.17) return mid + 6 * ((t - 0.14) / 0.03);                   // Q
      if (t < 0.20) return mid + 6 - 34 * ((t - 0.17) / 0.03);              // R 上升
      if (t < 0.23) return mid - 28 + 38 * ((t - 0.20) / 0.03);             // R 下降到 S
      if (t < 0.26) return mid + 10 - 10 * ((t - 0.23) / 0.03);
      if (t < 0.42) return mid;
      if (t < 0.56) return mid - 7 * Math.sin((t - 0.42) / 0.14 * Math.PI); // T 波
      return mid;
    };
    const tick = now => {
      const dt = Math.min(64, now - last); last = now;
      const hr = Math.max(30, hrFn() || 72);
      const per = 60000 / hr;
      const steps = reduce ? 0 : Math.max(1, Math.round(dt / 16));
      for (let k = 0; k < steps; k++) {
        phase = (phase + 16 / per) % 1;
        pts.shift();
        pts.push(beat(phase) + (Math.random() - .5) * 0.8);
      }
      let d = '';
      for (let k = 0; k < N; k++) d += (k ? 'L' : 'M') + (k * W / (N - 1)).toFixed(1) + ' ' + pts[k].toFixed(1);
      path.setAttribute('d', d);
      svg.classList.toggle('alert', !!alertFn());
      requestAnimationFrame(tick);
    };
    if (reduce) { for (let k = 0; k < N; k++) pts[k] = beat((k / 40) % 1); }
    requestAnimationFrame(tick);
  };

  function init() {
    document.querySelectorAll('[data-ink]').forEach(YX.ink);
    document.querySelectorAll('[data-stagger]').forEach(box => {
      Array.from(box.children).forEach((c, i) => c.style.setProperty('--si', i));
    });
    const targets = document.querySelectorAll('[data-reveal], [data-count]');
    if (reduce || !('IntersectionObserver' in window)) {
      targets.forEach(el => el.classList.add('is-in'));
      return;
    }
    const io = new IntersectionObserver(entries => {
      entries.forEach(en => {
        if (!en.isIntersecting) return;
        const el = en.target;
        el.classList.add('is-in');
        if (el.dataset.count != null && !el._yxCounted) { el._yxCounted = true; countUp(el); }
        io.unobserve(el);
      });
    }, { threshold: 0.18, rootMargin: '0px 0px -6% 0px' });
    targets.forEach(el => io.observe(el));
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
