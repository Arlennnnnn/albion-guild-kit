/* 后台中英切换（2026-12-21）：页面照常用中文渲染，选了 EN 时在显示前把中文片段按词典换成英文。
   词典 i18n-en.js（window.ADMIN_EN = {中文片段: 英文}）；片段 = 连续的中文字和中文标点，和页面里数字、名字之类的非中文部分分开换。
   不翻：输入框里用户填的内容、可编辑区域、脚本样式、带 data-no-i18n 的元素。没收录的片段保持中文。
   切换按钮在顶栏，选择存在浏览器里（localStorage.adminLang），切换后刷新页面。 */
(function () {
  'use strict';
  var KEY = 'adminLang';
  var lang = 'zh';
  try { lang = localStorage.getItem(KEY) === 'en' ? 'en' : 'zh'; } catch (e) {}
  window.ADMIN_LANG = lang;
  var RUN = /[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef“”‘’…·—]+/g;
  var CJK = /[\u4e00-\u9fff]/;
  var PUNCT = { '，': ', ', '。': '. ', '：': ': ', '；': '; ', '、': ', ', '！': '! ', '？': '? ', '（': ' (', '）': ') ', '“': '"', '”': '"', '‘': "'", '’': "'", '…': '…', '·': ' · ', '—': ' — ', '【': '[', '】': ']', '《': '"', '》': '"', '　': ' ' };
  var dict = null, cache = {}, miss = window.ADMIN_I18N_MISS = {};      // miss：没收录的片段，排查漏译用（控制台看 ADMIN_I18N_MISS）

  // 一段中文整段查不到：从左往右取词典里能找到的最长词（最长 16 字）；整段拆不完就算查不到
  function seg(buf) {
    var out = [], i = 0;
    while (i < buf.length) {
      var hit = 0;
      for (var L = Math.min(16, buf.length - i); L >= 2; L--) if (dict[buf.substr(i, L)] !== undefined) { hit = L; break; }
      if (!hit) return null;
      out.push(dict[buf.substr(i, hit)]); i += hit;
    }
    return out.join(' ').replace(/ {2,}/g, ' ').trim();
  }
  function look(buf) {
    if (dict[buf] !== undefined) return dict[buf];
    var g = buf.length >= 3 ? seg(buf) : null;
    if (g !== null) return g;
    miss[buf] = (miss[buf] || 0) + 1;
    return null;
  }
  function piece(run) {
    // 整段查不到：按中文标点拆开逐段查，标点按表换
    if (dict[run] !== undefined) return dict[run];
    var out = '', buf = '', ok = true;
    for (var i = 0; i < run.length; i++) {
      var ch = run[i];
      if (PUNCT[ch] !== undefined || !CJK.test(ch) && !/[\uff10-\uff19\uff21-\uff3a\uff41-\uff5a]/.test(ch)) {
        if (buf) { var x = look(buf); if (x !== null) out += x; else { out += buf; ok = false; } buf = ''; }
        out += PUNCT[ch] !== undefined ? PUNCT[ch] : ch;
      } else buf += ch;
    }
    if (buf) { var y = look(buf); if (y !== null) out += y; else { out += buf; ok = false; } }
    return out;
  }
  // 语序和中文不同的固定说法：先整体换掉，再逐段查词典
  var WD = { '一': 'Mon', '二': 'Tue', '三': 'Wed', '四': 'Thu', '五': 'Fri', '六': 'Sat', '日': 'Sun', '天': 'Sun' };
  var PATTERNS = [
    [/^(\s*)(\d+)\s*队(\s*)$/, '$1Party $2$3'],
    [/第\s*(\d+)\s*场/g, 'Session $1'],
    [/(\d+)\s*队(\s*·)/g, '$1 parties$2'],
    [/第\s*(\d+)\s*队/g, 'Party $1'],
    [/第\s*(\d+)\s*名/g, '#$1'],
    [/(\d{1,2})\s*月\s*(\d{1,2})\s*日/g, '$1/$2'],
    [/(\d{4})\s*年\s*(\d{1,2})\s*月/g, '$1-$2'],
    [/(?:周|星期)([一二三四五六日天])/g, function (m, d) { return WD[d]; }]
  ];
  function tr(text) {
    if (!text || !CJK.test(text)) return text;
    if (cache[text] !== undefined) return cache[text];
    var src = text;
    for (var k = 0; k < PATTERNS.length; k++) src = src.replace(PATTERNS[k][0], PATTERNS[k][1]);
    var res = src.replace(RUN, function (run, at, whole) {
      if (!CJK.test(run) && run.length === 1 && PUNCT[run] === undefined) return run;
      if (whole.charAt(at - 1) === '/') { var m = /^[\u4e00-\u9fff]+/.exec(run); if (m) return m[0] + tr(run.slice(m[0].length)); }      // 机器人命令（/绑定 等）要照原样输入，命令词不翻
      var en = piece(run);
      if (en === run) return run;
      var before = whole.charAt(at - 1), after = whole.charAt(at + run.length);
      en = en.replace(/^\s+/, function (s) { return /[\s(\[]/.test(before) || !before ? '' : s; });
      if (before && /[A-Za-z0-9)\]%]/.test(before) && /^[A-Za-z0-9(]/.test(en)) en = ' ' + en;
      if (after && /[A-Za-z0-9(]/.test(after) && /[A-Za-z0-9)\].:,;!?]$/.test(en)) en = en + ' ';
      if (!after || /[\s)\],.]/.test(after)) en = en.replace(/\s+$/, '');
      return en;
    }).replace(/ {2,}/g, ' ');
    if (Object.keys(cache).length > 20000) cache = {};
    cache[text] = res;
    return res;
  }
  window.ADMIN_T = function (s) { return lang === 'en' && dict ? tr(String(s)) : s; };

  var SKIP = { SCRIPT: 1, STYLE: 1, TEXTAREA: 1, NOSCRIPT: 1, CODE: 1 };
  function skip(el) {
    for (var n = el; n && n.nodeType === 1; n = n.parentNode) {
      if (SKIP[n.nodeName] || n.isContentEditable || n.hasAttribute && n.hasAttribute('data-no-i18n')) return true;
    }
    return false;
  }
  var ATTRS = ['placeholder', 'title', 'aria-label', 'alt', 'data-tip'];
  function doEl(el) {
    for (var i = 0; i < ATTRS.length; i++) {
      var v = el.getAttribute(ATTRS[i]);
      if (v && CJK.test(v)) { var t = tr(v); if (t !== v) el.setAttribute(ATTRS[i], t); }
    }
    if (el.nodeName === 'INPUT' && /^(button|submit|reset)$/i.test(el.type) && CJK.test(el.value)) el.value = tr(el.value);
    if (el.nodeName === 'OPTION' && CJK.test(el.textContent)) { /* 文本节点会处理；value 保持中文给代码用 */ }
  }
  function walk(root) {
    if (!root) return;
    if (root.nodeType === 3) { doText(root); return; }
    if (root.nodeType !== 1 && root.nodeType !== 9 && root.nodeType !== 11) return;
    if (root.nodeType === 1) { if (skip(root)) return; doEl(root); }
    var w = document.createTreeWalker(root, 5 /* element + text */, null), n;
    while ((n = w.nextNode())) {
      if (n.nodeType === 1) { if (SKIP[n.nodeName] || n.isContentEditable || n.hasAttribute('data-no-i18n')) continue; doEl(n); }
      else doText(n);
    }
  }
  function doText(node) {
    var v = node.nodeValue;
    if (!v || !CJK.test(v)) return;
    var p = node.parentNode;
    if (p && p.nodeType === 1 && skip(p)) return;
    var t = tr(v);
    if (t !== v) node.nodeValue = t;
  }

  function start() {
    dict = window.ADMIN_EN || {};
    document.documentElement.lang = 'en';
    if (CJK.test(document.title)) document.title = tr(document.title);
    walk(document.body);
    new MutationObserver(function (list) {
      for (var i = 0; i < list.length; i++) {
        var m = list[i];
        if (m.type === 'characterData') doText(m.target);
        else if (m.type === 'attributes') { if (m.target.nodeType === 1 && !skip(m.target)) doEl(m.target); }
        else for (var j = 0; j < m.addedNodes.length; j++) walk(m.addedNodes[j]);
      }
      if (CJK.test(document.title)) document.title = tr(document.title);
    }).observe(document.documentElement, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATTRS.concat(['value']) });
    var A = window.alert, C = window.confirm, P = window.prompt;
    window.alert = function (s) { return A.call(window, tr(String(s == null ? '' : s))); };
    window.confirm = function (s) { return C.call(window, tr(String(s == null ? '' : s))); };
    window.prompt = function (s, d) { return P.call(window, tr(String(s == null ? '' : s)), d); };
  }

  function addToggle() {
    var bar = document.querySelector('.topactions');
    if (!bar || document.getElementById('langToggle')) return;
    var b = document.createElement('button');
    b.id = 'langToggle'; b.type = 'button'; b.setAttribute('data-no-i18n', '');
    b.title = lang === 'en' ? '切换到中文' : 'Switch to English';
    b.textContent = lang === 'en' ? '中文' : 'EN';
    b.addEventListener('click', function () {
      try { localStorage.setItem(KEY, lang === 'en' ? 'zh' : 'en'); } catch (e) {}
      location.reload();
    });
    bar.insertBefore(b, bar.firstChild);
  }

  var DICT_V = '4';      // 改了 i18n-en.js 就改这里，避免浏览器用旧词典
  function ready() {
    addToggle();
    if (lang !== 'en') return;
    if (window.ADMIN_EN) { start(); return; }
    var sc = document.createElement('script');      // 词典只在英文模式下载
    sc.src = 'i18n-en.js?v=' + DICT_V;
    sc.onload = start;
    sc.onerror = start;
    document.head.appendChild(sc);
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', ready); else ready();
})();
