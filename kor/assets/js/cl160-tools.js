/* 160차 생활 매칭기 공통 엔진. DOM 은 createElement/textContent 만 쓴다. */
(function () {
	'use strict';
	var form = document.getElementById('cl160-form');
	if (!form) return;
	var tool = form.getAttribute('data-tool');
	var out = document.getElementById('cl160-out');
	var msg = document.getElementById('cl160-msg');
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
		var t = el('table', 'cl160-t');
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
	function H(t) { return el('h3', 'cl160-h', t); }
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

	/* 160차 도구 */
	function top(list, label, desc) {
		list.sort(function (a, b) { return desc ? b[1] - a[1] : a[1] - b[1]; });
		var nodes = [table(list.map(function (x, i) { return [(i + 1) + '위', x[0], won(x[1]), x[2] || '']; }), ['순위', label, desc ? '금액' : '비용', '비고'])];
		if (list.length > 1 && Math.round(list[0][1]) === Math.round(list[1][1])) nodes.unshift(P('1위와 2위의 금액이 같습니다. 비고의 조건을 비교하세요.'));
		else if (list.length > 1) nodes.unshift(P((desc ? '금액이 가장 큰 선택은 ' : '가장 싼 선택은 ') + list[0][0] + '이며, 다음 순위와 ' + won(Math.abs(list[1][1] - list[0][1])) + ' 차이입니다.'));
		return nodes;
	}
	function checks(items) { return table(items.map(function (x) { return ['□', x]; })); }
	function data(name, col) { return lines(name).filter(function (r) { return toNum(r[col]); }); }
	function yes(v) { return /^(y|yes|o|예|있음|가능)$/i.test(v || ''); }
	var TOOLS = {
		clean: function () {
			var area = num('area');
			var l = lines('quotes').filter(function (r) { return toNum(r[1]) + toNum(r[2]) + toNum(r[3]); }).map(function (r) {
				var t = toNum(r[1]) + toNum(r[2]) + toNum(r[3]) + toNum(r[4]);
				return [r[0] || '업체', t, (area ? '평당 ' + won(t / area) + ' · ' : '') + '추가 ' + won(toNum(r[4]))];
			});
			if (!l.length) return need('업체별 입주청소·줄눈·탄성코트 견적을 입력해 주세요.');
			return [P($('house') + (area ? ' ' + area + '평' : '') + ' 견적 비교')].concat(top(l, '업체'), H('계약 전 확인'), checks(['평수 기준이 공급면적인지 전용면적인지', '베란다·창틀·곰팡이 제거가 포함인지', '현장 추가 요금 조건', '재작업(A/S) 기한과 사진 확인 방법']));
		},
		bed: function () {
			var budget = num('budget'), tips = { '옆으로': '어깨와 골반이 눌리지 않고 허리가 일자로 보이는지 10분 이상 누워 확인하세요.', '바로(등)': '허리 아래가 뜨거나 엉덩이가 꺼지지 않는지 확인하세요.', '엎드려': '배가 깊이 가라앉지 않는 지지력을 확인하세요.' };
			var rows = [['주 수면 자세', tips[$('posture')]]];
			if ($('heat') === '많이 탄다') rows.push(['더위', '통기 구조와 커버 소재를 확인하세요. 메모리폼은 체감 온도를 직접 확인합니다.']);
			if ($('partner') === '함께 잔다') rows.push(['함께 수면', '옆에서 뒤척일 때 흔들림과 가장자리 지지력을 확인하세요.']);
			var l = data('items', 2).map(function (r) { var p = toNum(r[2]); return [r[0] || '제품', p, (r[1] || '종류 미입력') + (budget ? (p <= budget ? ' · 예산 안' : ' · 예산 초과 ' + won(p - budget)) : '')]; });
			return [table(rows)].concat(l.length ? top(l, '제품') : need('후보 제품의 이름, 종류, 가격을 입력해 주세요.'));
		},
		vacuum: function () {
			var sill = num('sill'), pet = $('pet') === '있음', drain = $('drain') === '가능';
			var l = data('items', 1).map(function (r) {
				var w = [];
				if (sill && toNum(r[4]) < sill) w.push('문턱 ' + sill + 'mm 넘기 부족');
				if (yes(r[2]) && !drain) w.push('직배수 설치 불가');
				if (pet && !yes(r[3])) w.push('열풍건조 없음: 물걸레 냄새 관리 필요');
				return [r[0] || '제품', toNum(r[1]), w.length ? w.join(', ') : '입력 조건에 맞음'];
			});
			if (!l.length) return need('후보 제품의 가격과 기능을 입력해 주세요.');
			var fit = l.filter(function (x) { return x[2] === '입력 조건에 맞음'; }), no = l.filter(function (x) { return fit.indexOf(x) < 0; });
			var res = fit.length ? [H('조건에 맞는 제품')].concat(top(fit, '제품')) : [P('입력한 조건에 모두 맞는 제품이 없습니다.')];
			if (no.length) res.push(H('조건 확인이 필요한 제품'), table(no.map(function (x) { return [x[0], won(x[1]), x[2]]; }), ['제품', '가격', '확인할 점']));
			return res.concat(H('집에서 잴 것'), checks(['문턱과 매트 높이', '가구 아래 높이', '스테이션을 둘 폭·높이', pet ? '털이 브러시에 감기는지 후기 확인' : '바닥 재질별 물걸레 가능 여부']));
		},
		kitchen: function () {
			var br = num('breaker'), w = 0, cost = 0;
			var rows = lines('items').filter(function (r) { return toNum(r[1]) || toNum(r[2]); }).map(function (r) {
				w += toNum(r[1]); cost += toNum(r[2]) + toNum(r[3]);
				return [r[0] || '기기', toNum(r[1]) + 'W', won(toNum(r[2])), won(toNum(r[3]))];
			});
			if (!rows.length) return need('기기별 소비전력, 가격, 설치비를 입력해 주세요.');
			var a = w / 220;
			var sum = [['소비전력 합계', w.toLocaleString('ko-KR') + 'W'], ['동시 사용 전류(220V)', a.toFixed(1) + 'A'], ['기기+설치 총액', won(cost)]];
			if (br) sum.push(['차단기 ' + br + 'A 대비', a > br ? '초과: 전용 회로 공사를 상담하세요' : a > br * 0.8 ? '여유가 적음: 동시 사용을 피하거나 전용 회로 확인' : '여유 있음 (' + Math.round(a / br * 100) + '%)']);
			return [table(rows, ['기기', '소비전력', '가격', '설치비']), table(sum), P('차단기 하나에 여러 콘센트가 연결될 수 있습니다. 실제 배선과 용량은 전기공사 업체가 확인해야 합니다.')];
		},
		heat: function () {
			var base = num('base'), l1 = num('lim1'), l2 = num('lim2'), p1 = num('p1'), p2 = num('p2'), p3 = num('p3'), gas = num('gas');
			if (!l1 || !l2 || !p1 || !p2 || !p3) return need('고지서의 누진 구간 상한과 단가를 입력해 주세요.');
			function bill(k) { return Math.min(k, l1) * p1 + Math.max(0, Math.min(k, l2) - l1) * p2 + Math.max(0, k - l2) * p3; }
			var l = data('items', 1).map(function (r) {
				var k = toNum(r[1]) * toNum(r[2]) * 30 / 1000;
				return [r[0] || '난방기', bill(base + k) - bill(base), '월 ' + Math.round(k) + 'kWh 추가'];
			});
			if (gas) l.push(['도시가스 보일러 (입력한 월 증가분)', gas, '지난해 같은 달 고지서 기준']);
			return l.length ? [P('평소 사용량 ' + base + 'kWh에 더해지는 월 비용 (전력량요금만, 기본요금·부가 항목 제외)')].concat(top(l, '난방 방식')) : need('난방기기의 소비전력과 하루 사용 시간을 입력해 주세요.');
		},
		wedding: function () {
			var budget = num('budget'), sum = 0;
			var rows = data('items', 1).map(function (r) { var v = toNum(r[1]); sum += v; return [r[0] || '항목', v]; });
			if (!rows.length) return need('항목별 견적을 입력하면 예산 배분표를 만듭니다.');
			var t = rows.map(function (r) { return [r[0], won(r[1]), Math.round(r[1] / sum * 100) + '%']; });
			var nodes = [H('결혼 예산표 · 허니문 ' + $('trip')), table(t, ['항목', '견적', '비중']), table([['견적 합계', won(sum)]].concat(budget ? [['총예산', won(budget)], [sum > budget ? '초과액' : '남는 금액', won(Math.abs(budget - sum))]] : []))];
			if (num('split')) nodes.push(P('둘이 나눌 때 신랑·신부 부담: ' + won(sum * num('split') / 100) + ' / ' + won(sum * (100 - num('split')) / 100)));
			return nodes;
		},
		carseat: function () {
			var m = num('months'), car = $('car');
			var l = data('items', 2).map(function (r) {
				var max = toNum(r[3]);
				return [r[0] || '제품', toNum(r[2]), (r[1] || '종류 미입력') + (max ? (m <= max ? ' · 앞으로 약 ' + (max - m) + '개월' : ' · 사용 개월 초과') : ' · 사용 범위 확인')];
			});
			var nodes = [table([['아이 개월수', m ? m + '개월' : '미입력'], ['차량', car], ['카시트 의무', '6세 미만 영유아는 유아보호용 장구 착용 대상']])];
			return nodes.concat(l.length ? top(l, '제품') : need('후보 제품의 종류, 가격, 사용 개월 상한을 입력해 주세요.'), H('구매 전 확인'), checks(['아이 키·몸무게가 제품 허용 범위인지', '내 차 좌석 고정 방식(ISOFIX·벨트) 호환', '유모차를 접어 트렁크에 넣을 수 있는지', '사고 이력이 있는 중고 카시트 피하기']));
		},
		care: function () {
			var a = num('center'), ax = num('centerx'), total = num('svc'), gov = num('gov'), bx = num('homex');
			var l = [];
			if (a) l.push(['산후조리원', a + ax, '2주 요금 + 추가 ' + won(ax)]);
			if (total) l.push(['산후도우미(가정)', Math.max(0, total - gov) + bx, '서비스가 ' + won(total) + ' − 지원금 ' + won(gov) + ' + 추가 ' + won(bx)]);
			if (a && total) l.push(['조리원 후 도우미', a + ax + Math.max(0, total - gov) + bx, '둘 다 이용']);
			return l.length ? [P($('region') ? $('region') + ' 기준 실부담 (입력값)' : '입력한 견적 기준 실부담')].concat(top(l, '방식')) : need('조리원 요금이나 도우미 서비스 가격을 입력해 주세요.');
		},
		edu: function () {
			var l = data('items', 1).map(function (r) {
				var m = toNum(r[1]), term = toNum(r[2]), dev = toNum(r[3]), pen = toNum(r[4]);
				return [r[0] || '상품', m * 12 + dev, '월 ' + won(m) + ' · 약정 ' + (term || 0) + '개월' + (term > 12 ? ' (1년 뒤 남는 약정 ' + (term - 12) + '개월)' : '') + (pen ? ' · 중도해지 예상 ' + won(pen) : '')];
			});
			return l.length ? [P($('level') + ' · 첫 1년 총비용')].concat(top(l, '상품')) : need('상품별 월 요금, 약정 개월, 기기값을 입력해 주세요.');
		},
		cert: function () {
			var l = data('items', 1).map(function (r) {
				var fee = toNum(r[1]), rate = Math.min(100, toNum(r[2])), exam = toNum(r[3]), back = toNum(r[4]);
				return [r[0] || '과정', fee * (1 - rate / 100) + exam - back, '수강료 ' + won(fee) + ' 중 지원 ' + rate + '% · 응시료 ' + won(exam) + ' · 환급 ' + won(back)];
			});
			return l.length ? [P('실제 내가 내는 금액')].concat(top(l, '과정'), H('신청 전 확인'), checks(['고용24에서 훈련과정 지원 대상인지', '내 지원 비율과 남은 계좌 한도', '출석·수료 기준과 미달 시 불이익', '환급 조건과 신청 기한'])) : need('과정별 수강료, 지원율, 응시료를 입력해 주세요.');
		},
		eye: function () {
			var l = data('items', 1).map(function (r) { return [r[0] || '후보', toNum(r[1]) + toNum(r[2]) + toNum(r[3]), '검사 ' + won(toNum(r[2])) + ' · 약·추가 ' + won(toNum(r[3])) + (r[4] ? ' · 회복 안내 ' + r[4] + '일' : '')]; });
			return [H('시력교정 견적 비교')].concat(l.length ? top(l, '견적') : need('방식별 수술비, 검사비, 추가 비용을 입력해 주세요.')).concat(H('상담에서 물어볼 것'), checks(['각막 두께·모양 검사 결과와 가능한 수술 방식', '수술 후 남는 각막 두께 설명', '야간 빛 번짐·건조증 등 부작용', '재수술 조건과 비용', '직업·운동 때문에 필요한 회복 기간']), P('수술 가능 여부는 안과 전문의의 검사로만 정해집니다. 이 결과는 비용 정리용입니다.'));
		},
		dental: function () {
			var cover = num('cover'), nc = Math.min(2, num('count'));
			var nodes = [H($('kind') + ' 견적 비교')];
			if (cover && nc) nodes.push(table([['건강보험 임플란트(65세 이상, 부분무치악)', won(cover * 0.3 * nc) + ' (급여 총액 ' + won(cover) + '의 30% × ' + nc + '개)'], ['급여 개수', '1인당 평생 2개까지']]));
			var l = data('items', 1).map(function (r) { var n = toNum(r[2]) || 1; return [r[0] || '치과', toNum(r[1]) * n + toNum(r[3]) + toNum(r[4]), won(toNum(r[1])) + ' × ' + n + ' · 뼈이식 ' + won(toNum(r[3])) + ' · 기타 ' + won(toNum(r[4]))]; });
			nodes = nodes.concat(l.length ? top(l, $('kind') + ' 비급여 견적') : need('치과별 비급여 견적을 입력해 주세요.'));
			return nodes.concat(P('대상 여부와 치료 계획은 치과 진료로 확인해야 합니다. 뼈이식 등 급여에 포함되지 않는 항목은 따로 물어보세요.'));
		},
		checkup: function () {
			var age = num('age'), sex = $('sex'), rows = [];
			if (!age) return need('나이를 입력하면 국가검진 항목을 정리합니다.');
			if (age >= 20) rows.push(['일반건강검진', '대상 연도에 실시 (공단 조회)']);
			if (age >= 40) rows.push(['위암', '40세 이상 · 2년']);
			if (age >= 50) rows.push(['대장암', '50세 이상 · 1년 (분변잠혈검사)']);
			if (sex === '여' && age >= 40) rows.push(['유방암', '40세 이상 여성 · 2년']);
			if (sex === '여' && age >= 20) rows.push(['자궁경부암', '20세 이상 여성 · 2년']);
			if (age >= 40) rows.push(['간암', '40세 이상 중 고위험군']);
			if (age >= 54 && age <= 74) rows.push(['폐암', '54~74세 중 흡연 고위험군 · 2년']);
			var nodes = [H(age + '세 ' + sex + '성 국가검진 확인표'), rows.length ? table(rows, ['항목', '대상·주기']) : P('입력한 나이에는 표에 해당하는 국가검진 항목이 없습니다.')];
			var sum = 0, ex = data('extra', 1).map(function (r) { sum += toNum(r[1]); return [r[0] || '추가 항목', won(toNum(r[1]))]; });
			if (ex.length) nodes.push(H('추가 선택 항목'), table(ex.concat([['추가 합계', won(sum)]])));
			nodes.push(P('추가 검사가 필요한지는 증상과 가족력에 따라 의료진과 정하세요.'));
			return nodes;
		},
		credit: function () {
			var amt = num('amount'), m = num('months'), a = num('ra'), b = num('rb');
			var tips = [];
			if ($('late') === '있음') tips.push('연체가 있다면 가장 먼저 상환합니다.');
			if ($('usage') === '높다') tips.push('카드 한도에 비해 사용액이 큰 상태를 줄여 봅니다.');
			if ($('cash') === '있음') tips.push('현금서비스·카드론 이용을 줄입니다.');
			if ($('nonfin') === '안 했다') tips.push('통신비·건강보험료 등 납부 내역 등록을 신용평가사에서 확인합니다.');
			if (!tips.length) tips.push('연체 없이 유지하고, 두 평가사의 점수를 각각 조회해 확인합니다.');
			var nodes = [H('점검 항목'), checks(tips)];
			function pay(r) { var i = r / 1200; return i ? amt * i / (1 - Math.pow(1 + i, -m)) : amt / m; }
			if (amt && m && (a || b)) {
				var l = [['1금융권 ' + a + '%', pay(a) * m - amt, '월 ' + won(pay(a))], ['2금융권 ' + b + '%', pay(b) * m - amt, '월 ' + won(pay(b))]];
				nodes = nodes.concat(H('총이자 비교 (원리금균등)'), top(l, '금리'));
			} else nodes.push(P('대출 금액, 기간, 두 금리를 넣으면 총이자 차이를 계산합니다.'));
			return nodes;
		},
		deposit: function () {
			var amt = num('amount'), m = num('months');
			if (!amt || !m) return need('예치 금액과 기간을 입력해 주세요.');
			var l = data('items', 1).map(function (r) {
				var rate = toNum(r[1]) / 100, comp = (r[2] || '').indexOf('복리') >= 0;
				var pre = comp ? amt * (Math.pow(1 + rate / 12, m) - 1) : amt * rate * m / 12;
				return [r[0] || '상품', pre * (1 - 0.154), '세전 ' + won(pre) + ' · ' + (comp ? '월복리' : '단리') + ' · 보호 ' + (r[3] || '확인 필요')];
			});
			if (!l.length) return need('상품별 연 금리와 이자 방식을 입력해 주세요.');
			var nodes = [P(won(amt) + ', ' + m + '개월 세후 이자 (일반과세 15.4%)')].concat(top(l, '상품', true));
			if (amt > 100000000) nodes.push(P('예금자보호 한도는 금융회사별 1인당 원금과 이자를 합해 1억원입니다. 초과분은 나눠 예치하는 방법을 검토하세요.'));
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
	document.getElementById('cl160-share').addEventListener('click', share);
	var ex = document.getElementById('cl160-example');
	if (ex) ex.addEventListener('click', function () {
		fields.forEach(function (f) { if (f.hasAttribute('data-ex')) f.value = f.getAttribute('data-ex').replace(/\\n/g, '\n'); });
		render();
		say('예시 값을 채웠습니다. 실제 가격이 아니니 내 견적으로 바꿔 주세요.');
	});
	var pr = document.getElementById('cl160-print');
	if (pr) pr.addEventListener('click', function () { window.print(); });
	render();
})();
