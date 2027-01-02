/* 161차 견적 매칭기 공통 엔진. DOM 은 createElement/textContent 만 쓴다. */
(function () {
	'use strict';
	var form = document.getElementById('cl161-form');
	if (!form) return;
	var tool = form.getAttribute('data-tool');
	var out = document.getElementById('cl161-out');
	var msg = document.getElementById('cl161-msg');
	var fields = Array.prototype.slice.call(form.querySelectorAll('[name]'));

	function $(n) { var e = form.elements[n]; return e ? e.value.trim() : ''; }
	function num(n) { var v = parseFloat($(n).replace(/,/g, '')); return isFinite(v) && v >= 0 ? v : 0; }
	function toNum(s) { var v = parseFloat(String(s).replace(/[^0-9.\-]/g, '')); return isFinite(v) ? v : 0; }
	function won(v) { return Math.round(v).toLocaleString('ko-KR') + '원'; }
	function lines(n) {
		return $(n).split('\n').map(function (l) { return l.split(/[,\t;|]/).map(function (x) { return x.trim(); }); })
			.filter(function (r) { return r.join('') !== ''; });
	}
	function el(tag, cls, text) {
		var e = document.createElement(tag);
		if (cls) e.className = cls;
		if (text !== undefined) e.textContent = text;
		return e;
	}
	function table(rows, head) {
		var t = el('table', 'cl161-t');
		var body = document.createElement('tbody');
		if (head) rows = [head].concat(rows);
		rows.forEach(function (r, i) {
			var tr = document.createElement('tr');
			r.forEach(function (c, j) { tr.appendChild(el((head && i === 0) || (!head && j === 0) ? 'th' : 'td', '', String(c))); });
			body.appendChild(tr);
		});
		if (!head && rows[0] && rows[0][0] === '□') {
			t.style.tableLayout = 'auto';
			Array.prototype.forEach.call(body.rows, function (tr) { tr.cells[0].style.width = '28px'; });
		}
		t.appendChild(body);
		return t;
	}
	function H(t) { return el('h3', 'cl161-h', t); }
	function P(t) { return el('p', '', t); }
	function need(text) { return [P(text)]; }
	function day(s) { var d = s ? new Date(s + 'T00:00:00') : null; return d && !isNaN(d) ? d : null; }
	function fmt(d) { return d.getFullYear() + '년 ' + (d.getMonth() + 1) + '월 ' + d.getDate() + '일'; }
	function addMonths(d, m) {
		var r = new Date(d.getFullYear(), d.getMonth() + m, 1);
		r.setDate(Math.min(d.getDate(), new Date(r.getFullYear(), r.getMonth() + 1, 0).getDate()));
		return r;
	}
	function blank(v) { return v || '________'; }
	function rank(list, label) {
		list.sort(function (a, b) { return a[1] - b[1]; });
		var rows = list.map(function (x, i) { return [(i + 1) + '위', x[0], won(x[1]), x[2] || '']; });
		var nodes = [table(rows, ['순위', label, '비용', '비고'])];
		if (list.length > 1) nodes.unshift(P('가장 싼 선택은 ' + list[0][0] + '이며, 다음 순위보다 ' + won(list[1][1] - list[0][1]) + ' 적습니다.'));
		return nodes;
	}

	/* 161차 도구 */
	function top(list, label) {
		list.sort(function (a, b) { return a[1] - b[1]; });
		var nodes = [table(list.map(function (x, i) { return [(i + 1) + '위', x[0], won(x[1]), x[2] || '']; }), ['순위', label, '비용', '비고'])];
		if (list.length > 1 && Math.round(list[0][1]) === Math.round(list[1][1])) nodes.unshift(P('1위와 2위의 금액이 같습니다. 비고의 조건을 비교하세요.'));
		else if (list.length > 1) nodes.unshift(P('가장 싼 선택은 ' + list[0][0] + '이며, 다음 순위와 ' + won(list[1][1] - list[0][1]) + ' 차이입니다.'));
		return nodes;
	}
	function checks(items) { return table(items.map(function (x) { return ['□', x]; })); }
	/* 이름 뒤의 금액 칸(names 순서)을 더해 업체별 총액 순위를 만든다. */
	function sumQuotes(labels, per) {
		return lines('items').map(function (r) {
			var sum = 0, memo = [];
			labels.forEach(function (n, i) { var v = toNum(r[i + 1]); sum += v; if (v) memo.push(n + ' ' + won(v)); });
			return sum ? [r[0] || '업체', sum, (per ? per(sum) + ' · ' : '') + memo.join(' · ')] : null;
		}).filter(Boolean);
	}
	function quoteTool(title, labels, list, per) {
		var l = sumQuotes(labels, per);
		return [H(title)].concat(l.length ? top(l, '업체') : need('업체별 견적 금액을 한 줄에 하나씩 입력해 주세요.'), H('계약 전 확인'), checks(list));
	}
	var TOOLS = {
		wallpaper: function () {
			var a = num('area');
			return quoteTool($('house') + (a ? ' ' + a + '평' : '') + ' 도배·바닥 견적', ['도배', '바닥', '필름', '철거·기타'], ['평수 기준(공급·전용)과 실측 여부', '벽지·바닥재 제품명과 등급', '기존 바닥 철거와 폐기물 비용', '가구 이동·걸레받이 포함 여부', '하자 보수 기간'], a ? function (t) { return '평당 ' + won(t / a); } : null);
		},
		window: function () {
			var nodes = quoteTool('창호 교체 견적 · ' + $('glass'), ['창틀·유리', '시공', '철거·폐기', '사다리차·기타'], ['열관류율과 에너지 등급 표시', '유리 구성(복층·로이)과 가스 충전', '결로·누수 하자 보증 기간', '실측 후 추가금 조건', '관리규약의 창호 변경 제한']);
			var l = sumQuotes(['a', 'b', 'c', 'd']), bill = num('bill'), save = num('save'), mon = num('heatmonths');
			if (l.length && bill && save && mon) {
				var min = Math.min.apply(null, l.map(function (x) { return x[1]; })), y = bill * save / 100 * mon;
				nodes.push(P('내가 가정한 절감률 ' + save + '%면 연 ' + won(y) + ' 절감이고, 가장 싼 견적 기준 회수에 약 ' + (min / y).toFixed(1) + '년이 걸립니다. 절감률은 보장값이 아닙니다.'));
			}
			return nodes;
		},
		bath: function () { return quoteTool('욕실 리모델링 · ' + $('method'), ['타일', '도기·수전', '방수', '철거·폐기', '기타'], ['덧방인지 철거 후 방수인지', '방수 시공 범위와 담수 시험', '아랫집 누수 책임과 보증 기간', '환풍기·천장·문 포함 여부', '공사 중 사용할 화장실']); },
		furniture: function () { return quoteTool($('kind') + ' 맞춤 제작 견적', ['자재·도어', '제작', '설치', '철거·기타'], ['자재 등급과 친환경 표시', '손잡이·경첩·레일 사양', '실측 뒤 치수 확정 절차', '제작 착수 뒤 취소 조건', '설치 하자 보수 기간']); },
		leak: function () {
			var nodes = quoteTool($('cause') + ' 견적', ['탐지·진단', '공사', '도배·복구'], ['원인 진단 결과를 문서·사진으로 받기', '공사 전후 사진', '재발 때 보증 조건']);
			var l = sumQuotes(['a', 'b', 'c']), ded = num('deduct');
			if (l.length && ded) nodes.push(P('가장 싼 견적에서 자기부담금을 빼면 ' + won(Math.max(0, l.map(function (x) { return x[1]; }).sort(function (a, b) { return a - b; })[0] - ded)) + '입니다. 보상 대상과 금액은 보험사의 심사로 정해집니다.'));
			nodes.push(H('일상생활배상책임 청구 준비'), checks(['내 보험·가족 보험에 특약이 있는지', '보험증권의 주소와 실제 거주지 일치', '누수 원인이 내 책임 범위인지', '견적서·영수증·진단서·사진', '공사 전에 보험사에 접수']));
			return nodes;
		},
		care: function () {
			var cost = num('cost'), fac = $('type') === '시설급여', rate = fac ? 0.2 : 0.15;
			var red = { '감경 없음': 0, '40% 감경': 0.4, '60% 감경': 0.6, '의료급여 수급자(본인부담 없음)': 1 }[$('reduce')];
			if (!cost) return need('한 달 장기요양 급여비용(센터·시설 안내 금액)을 입력해 주세요.');
			var limit = num('limit'), covered = !fac && limit ? Math.min(cost, limit) : cost, over = cost - covered;
			var copay = covered * rate * (1 - red), extra = num('extra');
			var rows = [['급여 본인부담 (' + (rate * 100) + '%)', won(copay)]];
			if (over) rows.push(['월 한도 초과분(전액 본인)', won(over)]);
			if (extra) rows.push(['비급여(식비·간식 등)', won(extra)]);
			rows.push(['월 예상 부담', won(copay + over + extra)]);
			var nodes = [H($('grade') + ' · ' + $('type')), table(rows)];
			if (!fac && !limit) nodes.push(P('월 한도액을 넣지 않아 한도 초과분은 계산하지 않았습니다.'));
			var goods = lines('goods').filter(function (r) { return toNum(r[1]); }).map(function (r) { return [r[0] || '용구', won(toNum(r[1])), won(toNum(r[1]) * 0.15 * (1 - red))]; });
			if (goods.length) nodes.push(H('복지용구 예상 부담 (15%)'), table(goods, ['품목', '급여 가격', '본인부담']), P('복지용구는 연간 한도와 품목별 조건이 있어 사업소와 공단 안내를 확인하세요.'));
			return nodes;
		},
		nurse: function () {
			var d = num('days'), l = [];
			if (!d) return need('간병이 필요한 일수와 하루 비용을 입력해 주세요.');
			if (num('solo')) l.push(['개인 간병', num('solo') * d, '하루 ' + won(num('solo'))]);
			if (num('group')) l.push(['공동 간병', num('group') * d, '1인 하루 ' + won(num('group'))]);
			if (num('integ')) l.push(['간호·간병통합서비스', num('integ') * d, '추가 본인부담 하루 ' + won(num('integ'))]);
			return l.length ? [P(d + '일 기준 간병 비용 (진료비·병실료 제외)')].concat(top(l, '방식')) : need('비교할 방식의 하루 비용을 입력해 주세요.');
		},
		funeral: function () {
			var a = 0, b = 0;
			var rows = lines('items').filter(function (r) { return toNum(r[1]) || toNum(r[2]); }).map(function (r) { a += toNum(r[1]); b += toNum(r[2]); return [r[0] || '항목', won(toNum(r[1])), won(toNum(r[2]))]; });
			if (!rows.length) return need('항목별로 선불식 상조 금액과 후불(장례식장) 금액을 입력해 주세요.');
			rows.push(['합계', won(a), won(b)]);
			var nodes = [H('장례 항목별 비교'), table(rows, ['항목', '선불식 상조', '후불·장례식장']), P(a === b ? '두 방식의 합계가 같습니다.' : (a < b ? '선불식 상조' : '후불·장례식장') + ' 쪽이 ' + won(Math.abs(a - b)) + ' 적습니다.')];
			if (num('paid')) nodes.push(P('이미 낸 상조 납입금 ' + won(num('paid')) + ': 해약환급금과 선수금 보전 내역을 확인하세요.'));
			nodes.push(H('확인할 것'), checks(['상조회사의 선수금 보전기관', '추가금이 붙는 품목', '장례식장 시설·식대 포함 여부', '해약환급금 표', '가족이 계약 사실을 아는지']));
			return nodes;
		},
		aid: function () {
			var price = num('price'), ref = num('ref'), pct = $('type') === '일반 건강보험' ? 0.9 : 1, dt = num('denture');
			var nodes = [];
			if (price && ref) {
				var sup = Math.min(price, ref) * pct;
				nodes.push(H('보청기 예상 부담'), table([['구입가', won(price)], ['예상 지원액 (최저금액의 ' + (pct * 100) + '%)', won(sup)], ['본인 부담', won(price - sup)]]), P('청각장애 등록, 등록업소 구매 등 조건이 있습니다. 고시금액이 더 낮으면 지원액이 줄고, 지급 시점은 나뉠 수 있어 공단에서 확인하세요.'));
			}
			if (dt) {
				var r = toNum($('drate'));
				nodes.push(H('건강보험 틀니 예상 부담'), table([['급여 총액', won(dt)], ['본인부담 ' + r + '%', won(dt * r / 100)], ['급여 주기', '7년']]));
			}
			return nodes.length ? nodes : need('보청기 구입가 또는 틀니 급여 총액을 입력해 주세요.');
		},
		silver: function () {
			var y = num('years') || 1, rate = num('rate') / 100;
			var l = lines('items').filter(function (r) { return toNum(r[2]) || toNum(r[3]); }).map(function (r) {
				var dep = toNum(r[2]), m = toNum(r[3]), ex = toNum(r[4]), lost = dep * rate * y;
				return [r[0] || '시설', m * 12 * y + ex + lost, (r[1] || '유형 미입력') + ' · 보증금 ' + won(dep) + ' · 월 ' + won(m)];
			});
			return [H(y + '년 거주 비용 비교')].concat(l.length ? [P('월 비용과 초기 비용에 보증금의 기회비용(연 ' + (rate * 100) + '%)을 더한 값입니다. 돌려받는 보증금 원금은 더하지 않았습니다.')].concat(top(l, '시설')) : need('시설별 보증금과 월 비용을 입력해 주세요.'), H('확인할 것'), checks(['보증금 반환 보장 방법과 시점', '월 비용에 식사·관리비 포함 여부', '건강이 나빠졌을 때 퇴소·전원 조건', '시설 신고 여부와 평가 결과']));
		},
		language: function () {
			var w = num('weeks');
			var l = lines('items').filter(function (r) { return toNum(r[1]) || toNum(r[2]); }).map(function (r) {
				var living = toNum(r[3]) * w;
				return [r[0] || '프로그램', toNum(r[1]) + toNum(r[2]) + living + toNum(r[4]), '학비 ' + won(toNum(r[1])) + ' · 숙소 ' + won(toNum(r[2])) + ' · 생활비 ' + won(living)];
			});
			return [H($('country') + ' 어학연수 ' + w + '주 총예산')].concat(l.length ? top(l, '프로그램') : need('프로그램별 학비, 숙소비, 주당 생활비를 원화로 입력해 주세요.'), H('확인할 것'), checks(['비자·체류 허가 종류와 준비 기간', '환불 규정', '숙소 식사 포함 여부', '의료 보험 의무 가입 여부']));
		},
		holiday: function () {
			var sum = 0, m = num('months'), live = num('living');
			var rows = lines('items').filter(function (r) { return toNum(r[1]); }).map(function (r) { sum += toNum(r[1]); return [r[0] || '항목', won(toNum(r[1]))]; });
			if (!rows.length && !live) return need('초기 비용 항목과 월 생활비를 입력해 주세요.');
			rows.push(['초기 비용 합계', won(sum)]);
			if (live && m) rows.push(['일자리 구하기 전 생활비 (' + m + '개월)', won(live * m)], ['출국 전 준비할 자금', won(sum + live * m)]);
			return [H($('country') + ' 워킹홀리데이 초기 정착금'), table(rows), H('체크리스트'), checks(['공식 사이트에서 비자 조건·수수료·잔고 요건', '여권 유효기간', '보험 가입 증명 요구 여부', '세금 번호·은행 계좌 절차', '귀국 항공권 비용 확보'])];
		},
		insure: function () {
			var m = num('months');
			var l = lines('items').filter(function (r) { return toNum(r[1]) || toNum(r[2]); }).map(function (r) {
				return [r[0] || '상품', toNum(r[1]) * m + toNum(r[2]), '월 ' + won(toNum(r[1])) + ' · 가입비 ' + won(toNum(r[2])) + (r[3] ? ' · 자기부담 ' + r[3] : '') + (r[4] ? ' · 한도 ' + r[4] : '')];
			});
			return [H($('country') + ' ' + m + '개월 보험료 비교')].concat(m && l.length ? top(l, '상품') : need('기간과 상품별 월 보험료를 입력해 주세요.'), H('보장 확인'), checks(['학교·비자가 요구하는 최소 보장', '기존 질환·치과·임신 제외 여부', '본국 이송 보장', '현지에서 현금 없이 진료 가능한지']));
		},
		ship: function () {
			var div = num('divisor') || 6000, cbm = 0, real = 0, vol = 0;
			lines('boxes').forEach(function (r) {
				var v = toNum(r[1]) * toNum(r[2]) * toNum(r[3]), n = toNum(r[5]) || 1;
				cbm += v / 1e6 * n; real += toNum(r[4]) * n; vol += v / div * n;
			});
			if (!real && !cbm) return need('상자 크기(cm)와 무게(kg)를 입력해 주세요.');
			var chg = Math.max(real, vol), l = [];
			if (num('sea')) l.push(['해상 소량(LCL)', num('sea') * Math.max(1, cbm) + num('seafix'), 'CBM당 × ' + Math.max(1, cbm).toFixed(2) + ' + 고정비']);
			if (num('air')) l.push(['항공 소량', num('air') * chg + num('airfix'), '청구중량 ' + chg.toFixed(1) + 'kg + 고정비']);
			if (num('ems')) l.push(['우체국 EMS 등', num('ems'), '조회한 합계']);
			var nodes = [H($('dest') + ' 보내기'), table([['부피', cbm.toFixed(2) + ' CBM'], ['실제 무게', real.toFixed(1) + 'kg'], ['부피 무게(÷' + div + ')', vol.toFixed(1) + 'kg']])];
			return nodes.concat(l.length ? top(l, '운송 방식') : need('방식별 요금을 입력하면 비교합니다.'), P('통관세, 도착지 비용, 보험은 따로 확인하세요. LCL은 최소 1CBM으로 계산했습니다.'));
		},
		forward: function () {
			var real = num('weight'), vol = num('w') * num('l') * num('h'), div = num('divisor') || 6000;
			if (!real && !vol) return need('상품 무게나 상자 크기를 입력해 주세요.');
			var l = lines('items').filter(function (r) { return toNum(r[1]); }).map(function (r) {
				var useVol = /y|예|적용/i.test(r[5] || ''), kg = Math.max(1, Math.ceil(useVol ? Math.max(real, vol / div) : real));
				return [r[0] || '배대지', toNum(r[1]) + (kg - 1) * toNum(r[2]) + toNum(r[3]) + toNum(r[4]), '청구 ' + kg + 'kg' + (useVol ? ' (부피 적용)' : '') + ' · 합배송 ' + won(toNum(r[3]))];
			});
			var nodes = [H('배대지 비용 비교'), table([['실제 무게', real + 'kg'], ['부피 무게(÷' + div + ')', (vol / div).toFixed(1) + 'kg']])];
			nodes = nodes.concat(l.length ? top(l, '배대지') : need('배대지별 1kg 요금과 추가 요금을 입력해 주세요.'));
			nodes.push(P('국내로 들여오는 자가사용 물품은 물품가격 미화 150달러 이하일 때 면세 대상이 될 수 있습니다. 나라·품목별 예외는 관세청에서 확인하세요.'));
			return nodes;
		}
	};

	function render() {
		while (out.firstChild) out.removeChild(out.firstChild);
		TOOLS[tool]().forEach(function (n) { out.appendChild(n); });
	}

	/* 공유 링크: 이름·주소 같은 data-private 항목은 담지 않고, 목록은 이름을 번호로 바꾼다. */
	function anonymize(name) {
		var kind = form.elements[name].getAttribute('data-anon');
		if (!kind) return $(name);
		var people = lines('names').map(function (r) { return r[0]; });
		return lines(name).map(function (r, i) {
			if (kind === 'nlog') return r.slice(0, 4).join(',');
			if (kind === 'rows') return ['항목' + (i + 1), '', toNum(r.slice(2).join(''))].join(',');
			if (kind === 'names') return '참여자' + (i + 1);
			if (kind === 'split') return ['참여자' + (people.indexOf(r[0]) + 1), '지출' + (i + 1), toNum(r[2])].join(',');
			if (kind === 'items') return ['품목' + (i + 1), toNum(r[1]) || 1, toNum(r[2])].join(',');
			if (kind === 'log') return ['D' + (i + 1), toNum(r[1]), toNum(r[2]), (r[3] || '').indexOf('사적') >= 0 ? '사적' : '업무'].join(',');
			return r.join(',');
		}).join('\n');
	}
	function link() {
		var q = new URLSearchParams();
		fields.forEach(function (f) {
			if (f.hasAttribute('data-private') || !f.value.trim()) return;
			q.set(f.name, anonymize(f.name));
		});
		return location.origin + location.pathname + (q.toString() ? '?' + q.toString() : '');
	}
	function say(t) { msg.textContent = t; }
	function share() {
		var url = link();
		if (navigator.share) {
			navigator.share({title: document.title, url: url}).catch(function () {});
		} else if (navigator.clipboard) {
			navigator.clipboard.writeText(url).then(function () { say('링크를 복사했습니다. 카톡에 붙여 넣으세요.'); }, function () { say(url); });
		} else say(url);
	}

	var q = new URLSearchParams(location.search);
	fields.forEach(function (f) {
		if (f.hasAttribute('data-private') || !q.has(f.name)) return;
		var v = q.get(f.name).slice(0, 4000);
		if (f.tagName === 'SELECT' && !Array.prototype.some.call(f.options, function (o) { return o.value === v; })) return;
		f.value = v;
	});
	form.addEventListener('input', render);
	form.addEventListener('change', render);
	form.addEventListener('submit', function (e) { e.preventDefault(); render(); });
	document.getElementById('cl161-share').addEventListener('click', share);
	var ex = document.getElementById('cl161-example');
	if (ex) ex.addEventListener('click', function () {
		fields.forEach(function (f) { if (f.hasAttribute('data-ex')) f.value = f.getAttribute('data-ex').replace(/\\n/g, '\n'); });
		render();
		say('예시 값을 채웠습니다. 실제 가격이 아니니 내 견적으로 바꿔 주세요.');
	});
	var pr = document.getElementById('cl161-print');
	if (pr) pr.addEventListener('click', function () { window.print(); });
	render();
})();
