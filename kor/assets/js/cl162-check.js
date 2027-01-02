(function () {
	'use strict';
	var list = document.querySelector('[data-cl162-check]');
	if (!list) return;
	var boxes = Array.prototype.slice.call(list.querySelectorAll('input[type="checkbox"]'));
	var out = document.getElementById('cl162-count'), reset = document.getElementById('cl162-reset');
	function update() {
		var n = boxes.filter(function (b) { return b.checked; }).length;
		out.textContent = boxes.length + '개 중 ' + n + '개 확인' + (n === boxes.length ? ' · 모두 확인했습니다. 아래 다음 단계로 이어가세요.' : '');
	}
	boxes.forEach(function (b) { b.addEventListener('change', update); });
	reset.addEventListener('click', function () { boxes.forEach(function (b) { b.checked = false; }); update(); });
	update();
}());
