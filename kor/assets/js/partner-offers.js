/* 제휴 슬롯: url 이 비어 있으면 아무것도 붙이지 않고 체크포인트 카드만 남긴다. */
(function () {
	'use strict';
	var boxes = document.querySelectorAll('[data-partner-slot]');
	if (!boxes.length || !window.fetch) return;
	function el(tag, css, text) {
		var e = document.createElement(tag);
		if (css) e.style.cssText = css;
		if (text) e.textContent = text;
		return e;
	}
	fetch('/kor/config/partner-offers.json', {cache: 'no-cache'}).then(function (r) {
		return r.ok ? r.json() : null;
	}).then(function (cfg) {
		if (!cfg || !cfg.slots) return;
		var any = false, coupangAny = false;
		boxes.forEach(function (box) {
			var slot = cfg.slots[box.getAttribute('data-partner-slot')];
			if (!slot) return;
			var live = (slot.offers || []).filter(function (o) {
				return typeof o.url === 'string' && /^https:\/\/[^\s"<>]+$/.test(o.url);
			});
			if (!live.length) return;
			var coupang = live.some(function (o) { return o.id === 'coupang'; });
			var note = el('p', 'margin:12px 0 8px;font-size:14px;color:#7c2d12', cfg.disclosure + (coupang ? ' ' + cfg.coupangDisclosure : ''));
			note.setAttribute('data-partner-note', '1');
			var bar = el('div', 'display:grid;gap:9px');
			bar.className = 'google-anno-skip';
			live.forEach(function (o) {
				var a = el('a', 'display:block;box-sizing:border-box;min-height:52px;padding:13px 14px;border-radius:10px;background:#9a3412;color:#fff;text-decoration:none;font-weight:700', o.label + ' (제휴) →');
				a.href = o.url;
				a.rel = 'sponsored nofollow noopener';
				a.target = '_blank';
				bar.appendChild(a);
			});
			box.appendChild(note);
			box.appendChild(bar);
			any = true;
			coupangAny = coupangAny || coupang;
		});
		var h1 = document.querySelector('h1');
		if (any && h1) {
			var top = el('p', 'margin:0 0 10px;font-size:13px;color:#7c2d12', '이 글에는 제휴 링크가 있으며 운영자가 수수료를 받을 수 있습니다.' + (coupangAny ? ' (쿠팡 파트너스 활동 포함)' : ''));
			h1.insertAdjacentElement('afterend', top);
		}
	}).catch(function () {});
})();
