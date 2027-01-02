/* 순수 내부 2홉 진단·계산 라우터 (외부 링크 0건, DOM createElement/textContent 전용, 광고 84px+ 이격 보장) */
(function () {
	'use strict';
	var boxes = document.querySelectorAll('[data-partner-slot]');
	if (!boxes.length || !window.fetch) return;
	function el(tag, css, text) {
		var e = document.createElement(tag);
		if (css) e.style.cssText = css;
		if (text !== undefined && text !== null) e.textContent = text;
		return e;
	}
	fetch('/kor/config/partner-offers.json', { cache: 'no-cache' }).then(function (r) {
		return r.ok ? r.json() : null;
	}).then(function (cfg) {
		if (!cfg || !cfg.slots) return;
		var curPath = location.pathname.replace(/index\.html$/, '');
		boxes.forEach(function (box) {
			var key = box.getAttribute('data-partner-slot');
			var slot = cfg.slots[key] || cfg.slots.biz;
			if (!slot || !slot.links) return;
			var items = slot.links.filter(function (it) {
				return typeof it.url === 'string' && it.url.indexOf('/kor/') === 0 && it.url.replace(/index\.html$/, '') !== curPath;
			}).slice(0, 3);
			if (!items.length) return;
			while (box.firstChild) box.removeChild(box.firstChild);
			box.style.cssText = 'clear:both;margin:84px 0 28px;padding:14px;border:1px solid #cbd5e1;border-radius:12px;background:#f8fafc';
			var h2 = el('h2', 'margin:0 0 6px;font-size:18px;line-height:1.4;color:#0f172a', slot.title || cfg.heading || '다음 단계 연관 진단·계산 바로가기');
			var sub = el('p', 'margin:0 0 10px;font-size:14px;line-height:1.5;color:#475569', cfg.subtext || '이어지는 관련 진단·계산 도구로 이동해 한 번에 점검하세요.');
			var bar = el('div', 'display:grid;gap:9px;margin-top:8px');
			bar.className = 'google-anno-skip';
			items.forEach(function (it) {
				var a = el('a', 'display:block;box-sizing:border-box;width:100%;min-height:52px;padding:13px 14px;border-radius:10px;background:#123b60;color:#fff;text-decoration:none;font:700 15.5px/1.45 system-ui,-apple-system,sans-serif;text-align:left', it.label + ' →');
				a.href = it.url;
				bar.appendChild(a);
			});
			box.appendChild(h2);
			box.appendChild(sub);
			box.appendChild(bar);
		});
	}).catch(function () {});
})();
