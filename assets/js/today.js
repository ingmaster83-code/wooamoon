/* 우아달 — 오늘(KST) 월출·월몰·달 모양. window.MOON = {"YYYY-MM-DD":[월출,월몰(분, 없으면 null),월령×10,밝은면%,이름,이모지]} */
(function () {
  var D = window.MOON; if (!D) return;
  function p2(n) { return (n < 10 ? '0' : '') + n; }
  function hm(m) { return m == null ? '--:--' : p2(Math.floor(m / 60) % 24) + ':' + p2(m % 60); }
  var k = new Date(Date.now() + (new Date().getTimezoneOffset() + 540) * 60000);
  function key(d) { return d.getFullYear() + '-' + p2(d.getMonth() + 1) + '-' + p2(d.getDate()); }
  var W = ['일', '월', '화', '수', '목', '금', '토'];
  var t = key(k), v = D[t];
  if (!v) { var ks = Object.keys(D).sort(); t = t < ks[0] ? ks[0] : ks[ks.length - 1]; v = D[t]; }
  function set(id, s) { var e = document.getElementById(id); if (e) e.textContent = s; }
  set('t-rise', hm(v[0])); set('t-set', hm(v[1])); set('t-name', v[5] + ' ' + v[4]); set('t-age', (v[2] / 10).toFixed(1) + '일 · ' + v[3] + '%');
  set('t-date', t.replace(/^(\d+)-(\d+)-(\d+)$/, function (_, y, m, d) { return y + '년 ' + +m + '월 ' + +d + '일(' + W[new Date(+y, +m - 1, +d).getDay()] + ') 기준'; }));
  var wk = document.getElementById('week');
  if (wk) {
    var base = new Date(k.getFullYear(), k.getMonth(), k.getDate());
    for (var i = 0; i < 7; i++) {
      var d = new Date(base.getTime() + i * 86400000), x = D[key(d)];
      if (!x) continue;
      var tr = wk.insertRow(-1);
      tr.innerHTML = '<th>' + (d.getMonth() + 1) + '월 ' + d.getDate() + '일(' + W[d.getDay()] + ')</th><td>' + hm(x[0]) + '</td><td>' + hm(x[1]) + '</td><td>' + x[5] + ' ' + x[4] + '</td>';
    }
  }
})();
