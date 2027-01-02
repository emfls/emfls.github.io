/* 159차 매칭기·서식 공통 엔진. DOM 은 createElement/textContent 만 쓴다. */
(function () {
	'use strict';
	var form = document.getElementById('w159-form');
	if (!form) return;
	var tool = form.getAttribute('data-tool');
	var out = document.getElementById('w159-out');
	var msg = document.getElementById('w159-msg');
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
		var t = el('table', 'w159-t');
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
	function H(t) { return el('h3', 'w159-h', t); }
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

	/* 159차 도구 */
	function opt(s) { return s || '________'; }
	function top(list, label, desc) {
		list.sort(function (a, b) { return desc ? b[1] - a[1] : a[1] - b[1]; });
		var nodes = [table(list.map(function (x, i) { return [(i + 1) + '위', x[0], won(x[1]), x[2] || '']; }), ['순위', label, desc ? '금액' : '비용', '비고'])];
		if (list.length > 1 && Math.round(list[0][1]) === Math.round(list[1][1])) nodes.unshift(P('1위와 2위의 금액이 같습니다. 비고의 조건을 비교하세요.'));
		else if (list.length > 1) nodes.unshift(P((desc ? '가장 유리한 선택은 ' : '가장 싼 선택은 ') + list[0][0] + '이며, 다음 순위와 ' + won(Math.abs(list[1][1] - list[0][1])) + ' 차이입니다.'));
		return nodes;
	}
	var TOOLS = {
		japan: function () {
			var legs = lines('legs').filter(function (r) { return toNum(r[1]); });
			if (!legs.length) return need('이동 구간의 1회 요금(엔)과 이용 횟수를 입력해 주세요.');
			var single = 0, n = Math.max(1, num('people')), rate = num('rate') / 100;
			var rows = legs.map(function (r) { var c = toNum(r[2]) || 1, s = toNum(r[1]) * c; single += s; return [r[0] || '구간', toNum(r[1]) + '엔', c + '회', s + '엔']; });
			var list = [['구간별 개별 결제(IC카드·승차권)', single, '패스 없음']];
			lines('passes').forEach(function (r) { if (toNum(r[1])) list.push([r[0] || '패스', toNum(r[1]) + toNum(r[2]), '패스 ' + toNum(r[1]) + '엔 + 미포함 ' + toNum(r[2]) + '엔']); });
			list.sort(function (a, b) { return a[1] - b[1]; });
			var nodes = [H($('city') + ' 이동 계획'), table(rows, ['구간', '1회', '횟수', '합계']),
				table(list.map(function (x) { return [x[0], x[1] + '엔', rate ? won(x[1] * n * rate) : '환율 입력', x[2]]; }), ['방식', '1인', n + '명 원화', '구성'])];
			nodes.unshift(P(list[0][2] === '패스 없음' ? '입력한 일정에서는 패스 없이 개별 결제가 가장 쌉니다.' : list[0][0] + '이 개별 결제보다 1인 ' + (single - list[0][1]) + '엔 적습니다.'));
			return nodes;
		},
		air: function () {
			var n = Math.max(1, num('people'));
			var l = lines('fares').filter(function (r) { return toNum(r[1]); }).map(function (r) {
				var per = toNum(r[1]) + toNum(r[2]) + toNum(r[3]);
				return [r[0] || '항공권', per * n, '1인 ' + won(per) + ' · 취소 때 수수료 ' + (r[4] ? won(toNum(r[4]) * n) : '미입력')];
			});
			return l.length ? [P(n + '명 왕복 총액')].concat(top(l, '항공권')) : need('항공권별 운임, 수하물, 좌석 요금을 입력해 주세요.');
		},
		parking: function () {
			var d = num('days'), n = Math.max(1, num('people')), l = [];
			if (!d) return need('여행 일수와 교통수단 요금을 입력해 주세요.');
			if (num('park')) l.push(['공항 장기주차', Math.max(0, num('park') * d - num('disc')) + num('drive'), d + '일 주차 + 왕복 연료·통행료']);
			if (num('valet')) l.push(['발렛 + 주차', num('valet') + num('park') * d - num('disc') + num('drive'), '대행료 포함']);
			if (num('bus')) l.push(['공항리무진', num('bus') * 2 * n, n + '명 왕복']);
			if (num('rail')) l.push(['공항철도·지하철', num('rail') * 2 * n, n + '명 왕복']);
			if (num('van')) l.push(['콜밴·점보택시', num('van') * 2, '편도 × 2']);
			return l.length ? top(l, '이동 방법') : need('비교할 교통수단의 요금을 하나 이상 입력해 주세요.');
		},
		duty: function () {
			var g = num('usd'), L = num('liter'), lv = num('liquorusd'), c = num('cig'), pf = num('perfume');
			var rows = [['일반 물품 (기본 800달러)', g > 800 ? '초과 ' + (g - 800).toFixed(0) + '달러: 신고 대상' : '한도 안 (' + g + '달러)'],
				['술 (2L 이하·400달러 이하)', L > 2 || lv > 400 ? '초과: 신고 대상' : '한도 안'],
				['담배 (궐련 200개비)', c > 200 ? '초과: 신고 대상' : '한도 안'],
				['향수 (100mL)', pf > 100 ? '초과: 신고 대상' : '한도 안']];
			var nodes = [table(rows), P('19세 미만은 술·담배 면세가 없습니다. 초과분을 자진신고하면 관세의 30%(20만원 한도)를 경감받을 수 있고, 신고하지 않으면 가산세 40%가 붙을 수 있습니다.')];
			var l = lines('shops').filter(function (r) { return toNum(r[1]); }).map(function (r) { return [r[0] || '판매처', Math.max(0, toNum(r[1]) - toNum(r[2])), '쿠폰·적립 ' + won(toNum(r[2]))]; });
			if (l.length) nodes = nodes.concat(H('같은 상품 판매처 비교'), top(l, '판매처'));
			return nodes;
		},
		tcard: function () {
			var pay = num('pay'), cash = num('cash'), k = num('atm');
			if (!pay && !cash) return need('현지 결제액과 현금 인출액을 입력해 주세요.');
			var l = lines('cards').map(function (r) {
				var cost = pay * (toNum(r[1]) + toNum(r[2])) / 100 + cash * toNum(r[2]) / 100 + toNum(r[3]) * k;
				return [r[0] || '카드', cost, '결제 ' + toNum(r[1]) + '% · 환전 ' + toNum(r[2]) + '% · ATM ' + won(toNum(r[3]))];
			});
			return l.length ? [P($('country') + ' 여행 예상 수수료 (현지 ATM 운영사 수수료는 별도일 수 있음)')].concat(top(l, '카드')) : need('카드별 수수료 조건을 입력해 주세요.');
		},
		charge: function () {
			var k = num('kwh');
			var l = lines('plans').filter(function (r) { return toNum(r[2]); }).map(function (r) {
				var cost = toNum(r[1]) + Math.max(0, k - toNum(r[3])) * toNum(r[2]);
				return [r[0] || '요금제', cost, '월 ' + won(toNum(r[1])) + ' + ' + toNum(r[2]) + '원/kWh' + (toNum(r[3]) ? ' · 포함 ' + toNum(r[3]) + 'kWh' : '')];
			});
			return k && l.length ? [P('월 ' + k + 'kWh 기준')].concat(top(l, '요금 조합')) : need('월 충전량과 요금 조건을 입력해 주세요.');
		},
		tire: function () {
			var yr = num('annual'), now = num('now'), due = num('due');
			var l = lines('shops').filter(function (r) { return toNum(r[1]); }).map(function (r) {
				return [r[0] || '구매처', toNum(r[1]) + toNum(r[2]) + toNum(r[3]), '타이어 ' + won(toNum(r[1])) + ' · 장착 ' + won(toNum(r[2])) + ' · 기타 ' + won(toNum(r[3]))];
			});
			var rows = [['규격', opt($('spec'))], ['종류', $('kind')]];
			if (due > now && yr) rows.push(['내 기준 교체까지', (due - now).toLocaleString('ko-KR') + 'km, 약 ' + Math.round((due - now) / yr * 12) + '개월']);
			else if (due && now >= due) rows.push(['내 기준 교체까지', '도래: 점검을 먼저 받으세요']);
			var nodes = [table(rows)];
			return l.length ? nodes.concat(top(l, '구매·장착')) : nodes.concat(need('구매처별 타이어 4본 가격과 장착비를 입력해 주세요.'));
		},
		dashcam: function () {
			var wh = num('wh'), w = num('watt'), h = num('hours'), eff = (num('eff') || 80) / 100;
			if (!w) return need('블랙박스 소비전력과 보조배터리 용량을 입력해 주세요.');
			var rows = [];
			if (wh) rows.push(['주차녹화 가능 시간', (wh * eff / w).toFixed(1) + '시간 (완충 기준)']);
			if (h) rows.push(['하루 ' + h + '시간에 필요한 용량', Math.ceil(w * h / eff) + 'Wh 이상'], ['하루 다시 채울 전력', Math.round(w * h / eff) + 'Wh']);
			if (num('gb') && num('gbh')) rows.push(['메모리 덮어쓰기 주기', (num('gb') / num('gbh')).toFixed(1) + '시간 분량']);
			return rows.length ? [table(rows), P('저온에서는 실제 용량이 줄고, 충전은 주행 시간과 배선 방식에 따라 달라집니다.')] : need('배터리 용량이나 하루 주차 시간을 입력해 주세요.');
		},
		hipass: function () {
			var f = num('fuel'), t = num('toll');
			var l = lines('cards').map(function (r) {
				var d = f * toNum(r[1]) / 100; if (toNum(r[2])) d = Math.min(d, toNum(r[2]));
				var net = d + t * toNum(r[3]) / 100 - toNum(r[4]) / 12;
				return [r[0] || '카드', net, '연회비 ' + won(toNum(r[4])) + ' · 전월 실적 확인'];
			});
			if (!l.length || (!f && !t)) return need('월 주유·충전비, 통행료와 카드 조건을 입력해 주세요.');
			var nodes = [P('월 순혜택(할인액 − 연회비 12분의 1)')].concat(top(l, '카드', true));
			var save = t * num('hpdisc') / 100;
			if (num('device')) nodes.push(P(save > 0 ? '하이패스 단말기값 ' + won(num('device')) + '은 월 통행료 할인 ' + won(save) + ' 기준 약 ' + Math.ceil(num('device') / save) + '개월에 회수됩니다.' : '통행료 할인율이 없으면 단말기값은 할인으로 회수되지 않습니다.'));
			return nodes;
		},
		sellcar: function () {
			var loan = num('loan');
			var l = lines('offers').filter(function (r) { return toNum(r[1]); }).map(function (r) {
				return [r[0] || '방식', toNum(r[1]) - toNum(r[2]) - toNum(r[3]) - loan, '제시가 ' + won(toNum(r[1])) + ' · 수수료 ' + won(toNum(r[2])) + ' · 기타 ' + won(toNum(r[3]))];
			});
			if (!l.length) return need('판매 방식별 제시가와 비용을 입력해 주세요.');
			return [P('예상 실수령액' + (loan ? ' (남은 할부·대출 ' + won(loan) + ' 상환 후)' : ''))].concat(top(l, '판매 방식', true), H('서류 체크리스트'),
				table(['자동차등록증', '자동차양도증명서(매매)', '양도인 인감증명서 또는 본인서명사실확인서(용도 확인)', '저당·압류·과태료·미납 통행료 확인', '매수인의 이전등록 확인(매수한 날부터 15일 이내)', '보험 해지는 이전등록 확인 뒤'].map(function (x) { return ['□', x]; })));
		},
		proxy: function () {
			var k = $('kind'), task = $('task');
			if (!task) return need('위임할 일을 입력하면 위임장이 만들어집니다.');
			var d = day($('date'));
			return [H(k), table([['위임인', opt($('from'))], ['위임인 생년월일·연락처', opt($('frominfo'))], ['대리인', opt($('to'))], ['대리인 생년월일·연락처', opt($('toinfo'))], ['위임인과의 관계', opt($('rel'))], ['제출처', opt($('place'))], ['위임 내용', task], ['유효기간', opt($('until'))]]),
				P('위임인은 위 대리인에게 위 업무의 처리를 위임합니다. 위임 범위를 넘는 일은 위임하지 않습니다.'),
				P('작성일 ' + (d ? fmt(d) : '______________') + '   위임인 ______________ (서명 또는 인)'),
				H('방문 전 확인'), table(['제출처가 정한 위임장 양식이 있는지', '위임인 신분증(사본) 필요 여부', '대리인 신분증 원본', '인감증명서·본인서명사실확인서 요구 여부', '가족관계증명서 등 관계 서류'].map(function (x) { return ['□', x]; }))];
		},
		demand: function () {
			var amt = num('amount'), d = day($('due')), s = day($('send')), days = num('grace') || 7, rate = num('rate');
			if (!amt || !d || !s) return need('미수금, 원래 지급일, 발송 예정일을 입력해 주세요.');
			var late = Math.max(0, Math.round((s - d) / 864e5)), intr = amt * rate / 100 * late / 365;
			var limit = new Date(s.getFullYear(), s.getMonth(), s.getDate() + days);
			var rows = [['원금', won(amt)], ['원래 지급일', fmt(d)], ['발송일 기준 지연', late + '일']];
			if (rate) rows.push(['약정 지연손해금 (연 ' + rate + '%)', won(intr)], ['합계', won(amt + intr)]);
			return [H('지급요청서(독촉장)'), table([['수신', opt($('to'))], ['발신', opt($('from'))], ['거래 내용', opt($('basis'))], ['입금 계좌', opt($('account'))]]), table(rows),
				P('귀하께서 지급해야 할 위 대금이 지급되지 않았습니다. ' + fmt(limit) + '까지 ' + won(amt + intr) + '을 위 계좌로 지급해 주시기 바랍니다. 기한까지 지급이나 협의가 없으면 법원에 지급명령 신청 등 법적 절차를 검토하겠습니다.'),
				P('작성일 ______________   발신인 ______________ (서명)'),
				H('준비 타임라인'), table([['요청서 발송', fmt(s)], ['지급 기한', fmt(limit)], ['기한 경과', '증빙 정리 후 지급명령 신청 검토'], ['지급명령 송달 후', '채무자는 2주 이내 이의신청 가능'], ['시효 확인', '상품대금 등은 3년 단기시효 대상일 수 있음']])];
		},
		biz: function () {
			var doc = $('doc'), rows = lines('items');
			if (!rows.length) return need('항목을 한 줄에 하나씩 입력해 주세요.');
			var head = doc === '회의록' ? ['안건·결정', '담당', '기한'] : doc === '업무 인수인계서' ? ['업무·자료', '인수자', '상태·비고'] : ['지출 내용', '증빙', '금액(원)'];
			var sum = 0;
			var body = rows.map(function (r) { var c = r.slice(0, 3); while (c.length < 3) c.push(''); if (doc === '지출결의서') { var v = toNum(r.slice(2).join('')); sum += v; c[2] = won(v); } return c; });
			var nodes = [H(doc), table([['제목', opt($('title'))], ['일자', opt($('date'))], ['작성자', opt($('writer'))], [doc === '회의록' ? '참석자' : '관련자', opt($('members'))]]), table(body, head)];
			if (doc === '지출결의서') nodes.push(table([['지출 합계', won(sum)]]));
			nodes.push(P('작성 ______________   검토 ______________   승인 ______________'));
			return nodes;
		},
		noise: function () {
			var k = $('kind'), rows = lines('log');
			if (!rows.length) return need('날짜, 시각, 유형, 지속 시간(분), 내용을 한 줄씩 입력해 주세요.');
			var night = 0, mins = 0;
			rows.forEach(function (r) { var h = parseInt(r[1], 10); if (h >= 22 || h < 6) night++; mins += toNum(r[3]); });
			var nodes = [H(k + ' 피해 기록 보고서'), table([['제출처', opt($('place'))], ['동·호수', opt($('unit'))], ['작성자', opt($('writer'))]]),
				table(rows.map(function (r) { return [r[0] || '', r[1] || '', r[2] || '', r[3] || '', r.slice(4).join(', ')]; }), ['날짜', '시각', '유형', '분', '내용']),
				table([['기록 건수', rows.length + '건'], ['야간(22~06시)', night + '건'], ['지속 시간 합계', mins + '분']])];
			if (k === '층간소음') nodes.push(P('참고 기준 dB(A): 직접충격 1분 등가 주간 39·야간 34, 최고 주간 57·야간 52 / 공기전달 5분 등가 주간 45·야간 40. 기록일지는 측정 결과가 아닙니다.'));
			else nodes.push(P('누수는 날짜별 사진, 젖은 범위, 수리·점검 결과를 함께 첨부하세요.'));
			nodes.push(P('요청 사항: ' + opt($('ask'))), P('작성일 ______________   작성자 ______________ (서명)'));
			return nodes;
		},
		billing: function () {
			var total = num('total'), a = num('dep'), b = num('mid'), mode = $('mode');
			if (!total) return need('계약 금액(공급가액)을 입력해 주세요.');
			if (a + b > 100) return need('착수금과 중도금 비율의 합이 100%를 넘습니다.');
			function net(s) {
				if (mode === '부가세 10%') return s * 1.1;
				var r = mode.indexOf('3.3') >= 0 ? 0.03 : 0.02, t = Math.floor(s * r / 10) * 10;
				return s - t - Math.floor(t * 0.1 / 10) * 10;
			}
			var parts = [['착수금', a, $('d1')], ['중도금', b, $('d2')], ['잔금', 100 - a - b, $('d3')]];
			var step = $('step'), cur;
			var rows = parts.map(function (p) {
				var s = total * p[1] / 100, v = net(s);
				if (p[0] === step) cur = [s, v];
				return [p[0] + ' ' + p[1] + '%', won(s), won(v), p[2] || '미정'];
			});
			return [H('대금 청구서 · ' + step), table([['프로젝트', opt($('title'))], ['청구인', opt($('from'))], ['청구처', opt($('to'))], ['입금 계좌', opt($('account'))]]),
				table([['이번 청구 공급가액', won(cur[0])], [mode === '부가세 10%' ? '청구 금액(부가세 포함)' : '예상 실수령액(원천징수 후)', won(cur[1])]]),
				H('착수금·중도금·잔금 정산표'), table(rows, ['구분', '공급가액', mode === '부가세 10%' ? '부가세 포함' : '실수령', '예정일']),
				P('청구일 ______________   청구인 ______________ (서명)')];
		}
	};

	if (!TOOLS[tool]) return;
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
	document.getElementById('w159-share').addEventListener('click', share);
	var ex = document.getElementById('w159-example');
	if (ex) ex.addEventListener('click', function () {
		fields.forEach(function (f) { if (f.hasAttribute('data-ex')) f.value = f.getAttribute('data-ex').replace(/\\n/g, '\n'); });
		render();
		say('예시 값을 채웠습니다. 실제 가격이 아니니 내 견적으로 바꿔 주세요.');
	});
	var pr = document.getElementById('w159-print');
	if (pr) pr.addEventListener('click', function () { window.print(); });
	render();
})();

/* Wave 159: B2B 즉시 A4 PDF 서식 6종 + 고전환 제휴·CPA 구매·개통 매칭기 6종 공통 순수 DOM 엔진 (innerHTML 0건) */
(function () {
	'use strict';
	var form = document.getElementById('w159-form');
	if (!form) return;
	var tool = form.getAttribute('data-tool');
	var out = document.getElementById('w159-out');
	var msg = document.getElementById('w159-msg');
	var topSummary = document.getElementById('w159-top-summary');
	var fields = Array.prototype.slice.call(form.querySelectorAll('[name]'));

	function $(n) {
		var e = form.elements[n];
		if (!e) return '';
		if (e.type === 'checkbox') return e.checked ? '1' : '0';
		return String(e.value || '').trim();
	}
	function num(n) {
		var v = parseFloat($(n).replace(/,/g, ''));
		return isFinite(v) && v >= 0 ? v : 0;
	}
	function snum(n) {
		var v = parseFloat($(n).replace(/,/g, ''));
		return isFinite(v) ? v : 0;
	}
	function toNum(s) {
		var v = parseFloat(String(s || '').replace(/[^0-9.\-]/g, ''));
		return isFinite(v) ? v : 0;
	}
	function won(v) {
		return Math.round(v).toLocaleString('ko-KR') + '원';
	}
	function fxFmt(v, cur) {
		var d = (cur === 'JPY' || cur === 'VND') ? 0 : 2;
		return Number(v || 0).toLocaleString('ko-KR', { minimumFractionDigits: d, maximumFractionDigits: d }) + ' ' + cur;
	}
	function pct(v, d) {
		return Number(v || 0).toFixed(d === undefined ? 1 : d) + '%';
	}
	function blank(v, fallback) {
		return v ? v : (fallback || '________________');
	}
	function lines(n) {
		return $(n).split('\n').map(function (l) {
			return l.split(/[,\t;|]/).map(function (x) { return x.trim(); });
		}).filter(function (r) { return r.join('') !== ''; });
	}
	function day(s) {
		var d = s ? new Date(s + 'T00:00:00') : null;
		return d && !isNaN(d.getTime()) ? d : null;
	}
	function fmtDate(d) {
		if (!d) return '____년 __월 __일';
		return d.getFullYear() + '년 ' + (d.getMonth() + 1) + '월 ' + d.getDate() + '일';
	}
	function addMonths(d, m) {
		var r = new Date(d.getFullYear(), d.getMonth() + m, 1);
		var maxD = new Date(r.getFullYear(), r.getMonth() + 1, 0).getDate();
		r.setDate(Math.min(d.getDate(), maxD));
		return r;
	}
	function addDays(d, days) {
		return new Date(d.getTime() + days * 86400000);
	}
	function diffDays(d1, d2) {
		return Math.max(0, Math.round((d2.getTime() - d1.getTime()) / 86400000));
	}
	function el(tag, cls, text) {
		var e = document.createElement(tag);
		if (cls) e.className = cls;
		if (text !== undefined && text !== null) e.textContent = String(text);
		return e;
	}
	function makeTable(rows, head, cls) {
		var t = el('table', cls || 'doc-table');
		if (head) {
			var thead = document.createElement('thead');
			var trh = document.createElement('tr');
			head.forEach(function (h) { trh.appendChild(el('th', '', h)); });
			thead.appendChild(trh);
			t.appendChild(thead);
		}
		var tbody = document.createElement('tbody');
		rows.forEach(function (r) {
			var tr = document.createElement('tr');
			r.forEach(function (c, idx) {
				tr.appendChild(el(!head && idx === 0 ? 'th' : 'td', '', c));
			});
			tbody.appendChild(tr);
		});
		t.appendChild(tbody);
		return t;
	}
	function docHeader(title, subtitle) {
		var box = el('div', 'doc-head');
		box.appendChild(el('div', 'doc-title', title));
		if (subtitle) box.appendChild(el('div', 'doc-sub', subtitle));
		return box;
	}
	function clauseList(items) {
		var ol = el('ol', 'doc-clauses');
		items.forEach(function (it) { ol.appendChild(el('li', '', it)); });
		return ol;
	}
	function checkGrid(items) {
		return makeTable(items.map(function (x) { return ['□ 확인', x[0], x[1]]; }), ['점검', '항목', '확인 기준']);
	}
	function signBox(leftRole, leftName, rightRole, rightName, dateStr) {
		var wrap = el('div', 'doc-sign');
		wrap.appendChild(el('p', 'doc-date', '작성·확인일: ' + (dateStr || '2027년 __월 __일')));
		wrap.appendChild(makeTable([
			[leftRole, blank(leftName) + '   (서명 또는 인)'],
			[rightRole, blank(rightName) + '   (서명 또는 인)']
		]));
		return wrap;
	}
	function updateTopSummary(pairs) {
		if (!topSummary || !pairs || !pairs.length) return;
		var tds = topSummary.querySelectorAll('td[data-sum]');
		pairs.forEach(function (val, idx) {
			if (tds[idx]) tds[idx].textContent = val;
		});
	}

	var TOOLS = {
		/* (1) 사업자 거래명세표·입금표·간이영수증 통합 발행기 */
		biz_statement: function () {
			var docType = $('doctype') || '거래명세표 (공급자·공급받는자 겸용)';
			var taxMode = $('taxmode') || '과세 (부가세 10% 별도)';
			var issueDate = blank($('date'), '2027-01-02');
			var supBizNo = blank($('sup_no'), '000-00-00000');
			var supName = blank($('sup_name'), '○○상사 (홍길동)');
			var buyerName = blank($('buy_name'), '(주)예시기업 귀하');
			var payMethod = $('paymethod') || '계좌이체';
			var raw = lines('items').filter(function (r) { return toNum(r[2]) || toNum(r[3]); });
			if (!raw.length) raw = [['사무용품 세트', '규격A', '2', '45000']];

			var supplySum = 0, vatSum = 0;
			var itemRows = raw.map(function (r, idx) {
				var name = r[0] || ('품목 ' + (idx + 1));
				var spec = r.length >= 4 ? (r[1] || '-') : '-';
				var qty = r.length >= 4 ? (toNum(r[2]) || 1) : (toNum(r[1]) || 1);
				var unit = r.length >= 4 ? toNum(r[3]) : toNum(r[2]);
				var lineAmt = Math.round(qty * unit);
				var lineSupply = lineAmt, lineVat = 0;
				if (taxMode.indexOf('별도') >= 0) {
					lineVat = Math.round(lineAmt * 0.1);
				} else if (taxMode.indexOf('포함') >= 0) {
					lineSupply = Math.round(lineAmt / 1.1);
					lineVat = lineAmt - lineSupply;
				}
				supplySum += lineSupply;
				vatSum += lineVat;
				return [String(idx + 1), name + (spec !== '-' ? ' (' + spec + ')' : ''), String(qty), won(unit), won(lineSupply), won(lineVat)];
			});
			var grandTotal = supplySum + vatSum;
			var receiptWarn = (docType.indexOf('간이영수증') >= 0 && grandTotal > 30000)
				? '주의: 건당 3만 원 초과 일반 간이영수증(현재 ' + won(grandTotal) + ')은 세금계산서·현금영수증·카드전표 미수취 시 매입자에게 증빙불비 가산세(2%)가 부과될 수 있습니다(접대비/기업업무추진비는 3만 원 초과 시 손금불산입).'
				: '적격증빙 안내: 거래명세표·입금표는 수량·대금 수령 확인용이며, 부가가치세 매입세액 공제를 받으려면 홈택스 전자세금계산서·현금영수증(지출증빙)·법인카드 전표를 함께 보관하세요.';

			updateTopSummary([
				docType.split(' ')[0] + ' · ' + payMethod,
				'공급가액 ' + won(supplySum) + ' / 부가세 ' + won(vatSum),
				'총 합계금액 ' + won(grandTotal)
			]);

			var nodes = [
				docHeader(docType, '문서번호: ' + issueDate.replace(/[^0-9]/g, '') + '-01 · 결제수단: ' + payMethod),
				makeTable([
					['공급자 사업자번호', supBizNo, '공급자 상호(성명)', supName],
					['공급받는 자', buyerName, '작성·거래일자', issueDate],
					['공급가액 합계', won(supplySum), '부가가치세 / 총액', won(vatSum) + ' / ' + won(grandTotal)]
				]),
				makeTable(itemRows, ['No', '품목(규격)', '수량', '단가', '공급가액', '세액']),
				makeTable([
					['최종 청구·영수 합계', won(grandTotal) + ' (' + taxMode + ')'],
					['세무 증빙 점검', receiptWarn],
					['비고 / 입금계좌', blank($('memo'), '위 금액을 정히 청구(영수)함.')]
				]),
				signBox('공급자 (발행인)', supName, '인수·확인자', buyerName, issueDate)
			];
			return nodes;
		},

		/* (2) 프리랜서·크리에이터 외주 용역·저작권 표준계약서 즉시 생성·PDF 출력기 */
		outsourcing_contract: function () {
			var project = blank($('project'), '브랜드 웹·콘텐츠 제작 외주 용역');
			var totalFee = num('fee') || 3000000;
			var taxType = $('taxtype') || '2027 기본 원천징수 2.2% (국세2%+지방세0.2%)';
			var startD = blank($('start'), '2027-01-05');
			var endD = blank($('end'), '2027-01-31');
			var paySplit = $('paysplit') || '착수금 30% / 잔금 70%';
			var revCount = num('revisions') || 2;
			var extraRevFee = num('extrarev') || 100000;
			var copyMode = $('copyright') || '이용허락(라이선스) 부여 · 원본 및 2차적저작물작성권은 창작자 유보';
			var inspectDays = num('inspect') || 5;

			var taxAmt = 0, localAmt = 0, vatAmt = 0, netPay = totalFee;
			if (taxType.indexOf('부가세') >= 0) {
				vatAmt = Math.round(totalFee * 0.1);
				netPay = totalFee + vatAmt;
			} else {
				var r = taxType.indexOf('3.3') >= 0 ? 0.03 : 0.02;
				taxAmt = Math.floor(totalFee * r / 10) * 10;
				localAmt = Math.floor(taxAmt * 0.1 / 10) * 10;
				if (taxAmt < 1000) { taxAmt = 0; localAmt = 0; }
				netPay = totalFee - taxAmt - localAmt;
			}
			var downRatio = paySplit.indexOf('50%') >= 0 ? 0.5 : (paySplit.indexOf('30%') >= 0 ? 0.3 : 0);
			var downNet = Math.round(netPay * downRatio);
			var remainNet = netPay - downNet;

			updateTopSummary([
				'세전 계약금액 ' + won(totalFee),
				taxType.indexOf('부가세') >= 0 ? ('부가세 포함 ' + won(netPay)) : ('원천징수 ' + won(taxAmt + localAmt) + ' 공제 후 실입금 ' + won(netPay)),
				'무상 수정 ' + revCount + '회 · 검수 ' + inspectDays + '영업일'
			]);

			return [
				docHeader('프리랜서·크리에이터 외주 용역 및 저작권 표준계약서', '용역명: ' + project),
				makeTable([
					['발주자 (갑)', blank($('client'), '(주)발주기업'), '수행자 (을)', blank($('creator'), '홍길동 크리에이터')],
					['계약 기간', startD + ' ~ ' + endD, '무상 수정 한도', '납품 후 ' + revCount + '회 (초과 시 회당 ' + won(extraRevFee) + ')'],
					['계약 공급가액', won(totalFee), '세금·원천징수 기준', taxType],
					['실지급(청구) 총액', won(netPay) + (vatAmt ? ' (부가세 ' + won(vatAmt) + ' 포함)' : ' (국세 ' + won(taxAmt) + '·지방세 ' + won(localAmt) + ' 공제)'), '대금 지급 일정', downRatio > 0 ? ('착수 ' + won(downNet) + ' / 검수완료 잔금 ' + won(remainNet)) : ('검수 완료 후 일시불 ' + won(netPay))]
				]),
				clauseList([
					'제1조(과업 범위 및 검수) 을은 약정 기한 내 결과물을 인도하며, 갑은 인도일로부터 ' + inspectDays + '영업일 이내 서면 이의가 없으면 검수 완료·승인된 것으로 간주한다.',
					'제2조(대금 지급 및 2027 원천징수) 대금 지급일이 2027년 1월 1일 이후인 일반 인적용역 사업소득은 개정 소득세법 제129조 제1항 제3호에 따라 기본 2.2%(의료보건·보험모집·방문판매·음료배달 예외 직종은 3.3%)를 원천징수하며, 과세사업자는 전자세금계산서(부가세 10%)를 발급한다.',
					'제3조(수정 및 추가 과업) 최초 기획안을 벗어난 재기획 또는 무상 수정 ' + revCount + '회를 초과하는 변경 요청은 회당 ' + won(extraRevFee) + '의 추가 용역비를 별도 정산한다.',
					'제4조(저작권 및 2차적저작물) 결과물의 권리 귀속은 [' + copyMode + '] 조건에 따른다. 저작권법 제45조 제2항에 의거, 양도 계약 시에도 2차적저작물작성권은 별도 명시 합의가 없는 한 을에게 유보되며, 작업 과정의 미채택 시안·원본 프로젝트 파일은 별도 약정이 없는 한 인도 대상에서 제외한다.',
					'제5조(중도 해지 및 손해배상) 갑의 단순 변심으로 중도 해지 시 기수행 공정률(최소 기지급 착수금 이상)에 해당하는 대금을 정산하며, 쌍방 합의 없이 제3자 기밀을 누설하지 아니한다.'
				]),
				signBox('발주자 (갑)', $('client'), '수행자 (을)', $('creator'), startD)
			];
		},

		/* (3) 상가·원룸 임대차 계약 갱신거절 통지서·원상복구 합의서 & 보증금 정산서 */
		lease_settlement: function () {
			var propType = $('proptype') || '주택·원룸·오피스텔(주거용)';
			var docMode = $('docmode') || '통합본 (갱신거절 통지 + 원상복구 합의 + 보증금 정산서)';
			var endD = day($('enddate')) || day('2027-04-30');
			var deposit = num('deposit') || 50000000;
			var unpaidRent = num('unpaid') || 0;
			var utilFee = num('utility') || 85000;
			var repairFee = num('repair') || 0;
			var ltRepairRefund = num('ltrefund') || 180000;

			var isComm = propType.indexOf('상가') >= 0;
			var noticeStart = addMonths(endD, -6);
			var noticeDeadline = addMonths(endD, isComm ? -1 : -2);
			var finalRefund = deposit - unpaidRent - utilFee - repairFee + ltRepairRefund;

			updateTopSummary([
				(isComm ? '상가 만료 1개월 전' : '주택 만료 2개월 전') + ' (' + fmtDate(noticeDeadline) + '까지 도달)',
				'공제 ' + won(unpaidRent + utilFee + repairFee) + ' / 장충금 환급 +' + won(ltRepairRefund),
				'최종 실반환 보증금 ' + won(finalRefund)
			]);

			var nodes = [
				docHeader(propType + ' — ' + docMode, '목적물 소재지: ' + blank($('addr'), '서울특별시 ○○구 ○○로 00, 000호')),
				makeTable([
					['임대인 (수신·갑)', blank($('landlord'), '김임대'), '임차인 (발신·을)', blank($('tenant'), '이임차')],
					['임대차 만료일', fmtDate(endD), '법정 갱신거절 도달기한', fmtDate(noticeStart) + ' ~ ' + fmtDate(noticeDeadline)],
					['임대차 보증금 원금', won(deposit), '보증금 반환 입금계좌', blank($('bank'), '○○은행 000-0000-0000 (예금주 본인)')]
				]),
				makeTable([
					['① 임대차 보증금 원금', '+ ' + won(deposit), '계약서상 반환 대상 보증금'],
					['② 미납 차임(월세)·연체료 공제', '- ' + won(unpaidRent), '퇴거일 기준 일할 정산분'],
					['③ 관리비·도시가스·전기·수도 정산', '- ' + won(utilFee), '퇴거 당일 계량기 검침 기준'],
					['④ 합의 원상복구 수선비(통상손모 제외)', '- ' + won(repairFee), '자연 변색·생활 마모는 임대인 부담 원칙'],
					['⑤ 장기수선충당금 정산 환급액', '+ ' + won(ltRepairRefund), '관리사무소 납부 확인서 기준 임대인 반환'],
					['최종 실반환 보증금 (①-②-③-④+⑤)', won(finalRefund), fmtDate(endD) + ' 열쇠 인도와 동시 이체']
				], ['정산 항목', '금액', '산출·법정 기준']),
				clauseList([
					(isComm ? '상가건물 임대차보호법 제10조' : '주택임대차보호법 제6조 제1항') + '에 따라 임차인은 위 만료일(' + fmtDate(endD) + ')을 끝으로 계약을 갱신하지 아니함을 통지하며, 만료일에 목적물을 인도함과 동시에 정산 보증금 ' + won(finalRefund) + '을 반환받는다.',
					'원상복구 범위 합의: 일조·세월에 의한 벽지·장판 자연 변색 및 통상적 사용에 따른 마모(통상손모)는 보증금 공제 대상에서 제외하며, 위 표 ④항에 합의 기재한 파손 수선비 외에 퇴거 후 추가 비용을 청구하지 아니한다.',
					'동시이행 확인: 임차인의 호실 비밀번호·열쇠 인도(퇴거 점검 완료)와 임대인의 최종 정산 보증금 계좌 이체는 만료일 당일 동시이행으로 종결한다.'
				]),
				signBox('임대인 확인', $('landlord'), '임차인 확인', $('tenant'), fmtDate(new Date()))
			];
			return nodes;
		},

		/* (4) 재직증명서·경력증명서·퇴직금 정산 확인서 브라우저 즉시 PDF 생성기 */
		hr_certificate: function () {
			var certType = $('certtype') || '경력증명서 + 퇴직금 정산 확인서';
			var joinD = day($('joindate')) || day('2024-03-01');
			var endD = day($('leavedate')) || day('2027-01-02');
			var avgMonthly3m = num('pay3m') || 9600000;
			var annualBonus = num('bonus') || 2400000;
			var unusedLeavePay = num('leavepay') || 600000;
			var ordinaryDaily = num('orddaily') || 110000;
			var purpose = blank($('purpose'), '금융기관·이직처 제출 및 퇴직정산 보관용');

			var totalDays = Math.max(1, diffDays(joinD, endD) + 1);
			var yrs = Math.floor(totalDays / 365);
			var remMonths = Math.floor((totalDays % 365) / 30);
			var total3mWage = avgMonthly3m + (annualBonus * 3 / 12) + (unusedLeavePay * 3 / 12);
			var calcAvgDaily = total3mWage / 91;
			var appliedDaily = Math.max(calcAvgDaily, ordinaryDaily);
			var eligible = totalDays >= 365;
			var estSeverance = eligible ? Math.round(appliedDaily * 30 * (totalDays / 365)) : 0;
			var payDeadline = fmtDate(addDays(endD, 14));

			updateTopSummary([
				'재직일수 ' + totalDays.toLocaleString('ko-KR') + '일 (' + yrs + '년 ' + remMonths + '개월)',
				'적용 1일 임금 ' + won(appliedDaily) + (ordinaryDaily > calcAvgDaily ? ' (통상임금 우선)' : ' (평균임금 기준)'),
				eligible ? ('세전 퇴직금 ' + won(estSeverance) + ' · 지급기한 ' + payDeadline) : '계속근로 1년 미만 (법정 퇴직금 비대상)'
			]);

			var rows = [
				['성명 / 소속부서', blank($('empname'), '홍길동') + ' / ' + blank($('dept'), '기획운영팀'), '직위 / 담당업무', blank($('role'), '대리 · 서비스 기획 및 운영')],
				['재직(근속) 기간', fmtDate(joinD) + ' ~ ' + fmtDate(endD) + ' (' + totalDays + '일)', '발급 용도', purpose],
				['사업장명 / 대표자', blank($('comp'), '(주)예시기업 · 대표이사 김대표'), '사업장 사업자번호', blank($('compno'), '000-00-00000')]
			];
			var nodes = [
				docHeader(certType, '근로기준법 제39조(사용증명서 — 근로자가 요구한 사실만 기재) 준수 서식'),
				makeTable(rows)
			];
			if (certType.indexOf('퇴직금') >= 0) {
				nodes.push(makeTable([
					['퇴직 전 3개월 임금 총액', won(avgMonthly3m), '세전 기본급·고정수당 3개월 합계'],
					['연간 상여금·연차수당 3/12 가산', won((annualBonus + unusedLeavePay) * 3 / 12), '연간 지급액의 3/12 산입'],
					['산정 1일 평균임금 (91일 기준)', won(calcAvgDaily), ordinaryDaily > calcAvgDaily ? ('1일 통상임금 ' + won(ordinaryDaily) + '이 더 높아 통상임금 적용') : '평균임금 정상 적용'],
					['예상 세전 퇴직금 총액', eligible ? won(estSeverance) : '0원 (계속근로 365일 미만)', '1일 적용임금 × 30일 × (' + totalDays + ' ÷ 365)'],
					['법정 지급 기한 및 IRP 안내', payDeadline + ' 이내', '퇴직일로부터 14일 이내 IRP 계좌 이전 원칙(지연 시 연 20% 지연이자)']
				], ['퇴직금 산정 항목', '산출 금액', '근로자퇴직급여 보장법 기준']));
			}
			nodes.push(
				el('p', 'doc-note', '위 기재 사항이 사실과 다름없음을 증명합니다. (근로기준법 제39조 제2항에 따라 근로자가 요구하지 아니한 해고·징계 사유 등 취업 방해 우려 사항은 일절 기재하지 않습니다.)'),
				signBox('발급 사업장 대표자', $('comp'), '교부 확인 (근로자)', $('empname'), fmtDate(new Date()))
			);
			return nodes;
		},

		/* (5) 개인 간 금전차용증(법정 최고이자율 연 20%·변제기일·지연이자 자동계산) & 영수증 */
		promissory_note: function () {
			var docKind = $('dockind') || '금전차용증 (금전소비대차계약서)';
			var principal = num('principal') || 20000000;
			var preDeduct = num('prededuct') || 0;
			var reqRate = num('rate');
			if ($('rate') === '') reqRate = 4.6;
			var overdueRate = num('overduerate');
			if ($('overduerate') === '') overdueRate = 15.0;
			var loanD = day($('loandate')) || day('2027-01-02');
			var dueD = day($('duedate')) || day('2028-01-02');
			var overdueDays = num('overduedays') || 0;

			var actualReceived = Math.max(1, principal - preDeduct);
			var daysTerm = Math.max(1, diffDays(loanD, dueD));
			var cappedRate = Math.min(20.0, reqRate);
			var cappedOverdue = Math.min(20.0, overdueRate);
			var annualInterestOnActual = actualReceived * (cappedRate / 100);
			var effectiveRateIfUncapped = ((principal * (reqRate / 100) + preDeduct * (365 / daysTerm)) / actualReceived) * 100;
			var termInterest = Math.round(actualReceived * (cappedRate / 100) * (daysTerm / 365));
			var monthlyInterest = Math.round(annualInterestOnActual / 12);
			var overdueInterest = Math.round(actualReceived * (cappedOverdue / 100) * (overdueDays / 365));
			var legalVerdict = (reqRate > 20 || overdueRate > 20 || effectiveRateIfUncapped > 20.001)
				? '법정 한도 초과 경보: 이자제한법 제2조 최고이자율(연 20%) 초과분(선이자 공제 포함 실효 연 ' + pct(effectiveRateIfUncapped, 2) + ')은 법률상 무효이며 원금(' + won(actualReceived) + ') 기준으로 연 ' + pct(cappedRate, 1) + '%만 유효 계산했습니다.'
				: '적법 판정: 이자제한법 최고한도(연 20%) 이내 적법 약정입니다. (참고: 가족 간 차용 시 세법상 적정이자율 연 4.6% 대비 연간 이자차액 1,000만 원 미만은 증여세 비과세 구간)';

			updateTopSummary([
				'실수령 원금 ' + won(actualReceived) + (preDeduct > 0 ? ' (선공제 ' + won(preDeduct) + ' 반영)' : ''),
				'적법 적용금리 연 ' + pct(cappedRate, 1) + ' · 월 이자 약 ' + won(monthlyInterest),
				'만기 상환총액 ' + won(actualReceived + termInterest + overdueInterest)
			]);

			return [
				docHeader(docKind, '이자제한법 제2조(최고이자율 연 20%) 적법성 자동 검증 완료 서식'),
				makeTable([
					['채권자 (대여인)', blank($('lender'), '김채권'), '채무자 (차용인)', blank($('borrower'), '박채무')],
					['약정 차용원금 / 실수령액', won(principal) + ' / ' + won(actualReceived), '차용일 ~ 변제기일', fmtDate(loanD) + ' ~ ' + fmtDate(dueD) + ' (' + daysTerm + '일)'],
					['약정 이자율 (법정한도 반영)', '연 ' + pct(cappedRate, 2) + ' (월 약 ' + won(monthlyInterest) + ')', '지연손해금(연체이율)', '연 ' + pct(cappedOverdue, 2) + (overdueDays ? ' (' + overdueDays + '일 지연이자 ' + won(overdueInterest) + ')' : '')],
					['기간 총 이자 / 만기 합계', won(termInterest) + ' / ' + won(actualReceived + termInterest + overdueInterest), '원리금 상환 계좌', blank($('acct'), '○○은행 000-0000-0000 (채권자 명의)')]
				]),
				makeTable([['이자제한법 적법성 판정', legalVerdict]]),
				clauseList(docKind.indexOf('영수증') >= 0 ? [
					'위 채무자가 차용한 원금 ' + won(actualReceived) + ' 및 약정·지연이자 ' + won(termInterest + overdueInterest) + ' 합계 ' + won(actualReceived + termInterest + overdueInterest) + '을 전액 변제받았음을 확인하며, 본 금전소비대차 채권·채무가 완전히 소멸하였음을 증명합니다.',
					'채권자는 기존 보관 중이던 차용증 원본을 반환(또는 폐기 확인)하고 추후 동일 채권으로 일체의 민·형사상 청구를 하지 아니한다.'
				] : [
					'제1조(차용 및 변제) 채무자는 위 실수령 원금을 계좌이체로 정히 수령하였으며, 변제기일(' + fmtDate(dueD) + ')까지 원금과 약정이자를 채권자 지정 계좌로 이체 상환한다.',
					'제2조(이자제한법 준수) 약정이자 및 지연손해금은 이자제한법상 최고이자율(연 20%)을 초과할 수 없으며, 선이자·수수료를 공제한 경우 실제 수령액을 원본으로 본다.',
					'제3조(기한의 이익 상실) 채무자가 이자 지급을 2회 이상 연속 지체할 경우 변제기 전이라도 기한의 이익을 상실하고 즉시 잔여 원리금 전액을 상환하여야 한다.'
				]),
				signBox('채권자 (대여인)', $('lender'), '채무자 (차용인)', $('borrower'), fmtDate(loanD))
			];
		},

		/* (6) 중고차·전자기기 개인 직거래 매매계약서 & 하자면책 체크리스트 */
		direct_sale_contract: function () {
			var itemCat = $('itemcat') || '중고 자동차 개인 직거래';
			var itemName = blank($('itemname'), itemCat.indexOf('자동차') >= 0 ? '현대 아반떼 CN7 1.6 가솔린 (123가4567)' : 'MacBook Pro 14 M4 Pro 24GB/512GB');
			var serialNo = blank($('serial'), itemCat.indexOf('자동차') >= 0 ? '주행거리 42,500km / 차대번호 KMH________' : '일련번호/IMEI: C02________ · 배터리 효율 94%');
			var price = num('price') || (itemCat.indexOf('자동차') >= 0 ? 16500000 : 1850000);
			var downPay = num('downpay') || Math.round(price * 0.1);
			var tradeD = day($('tradedate')) || day('2027-01-05');
			var defectNote = blank($('defects'), itemCat.indexOf('자동차') >= 0 ? '조수석 도어 미세 문콕 1곳 외 무사고·침수/압류/저당 없음 고지 완료' : '하판 미세 스크래치 1곳 고지 · 액정 잔상 없음 · 계정 로그아웃 완료');

			var remainPay = Math.max(0, price - downPay);
			var regDeadline = fmtDate(addDays(tradeD, 15));
			var isCar = itemCat.indexOf('자동차') >= 0;

			updateTopSummary([
				itemCat + ' · 매매대금 ' + won(price),
				'계약금 ' + won(downPay) + ' / 인도 시 잔금 ' + won(remainPay),
				isCar ? ('이전등록 법정기한 ' + regDeadline + ' (15일 이내)') : '계정 잠금 해제 · 정상해지/분실도난 0건 확인'
			]);

			var checks = isCar ? [
				['자동차등록원부(갑·을구)', '압류·저당권·체납 과태료 0건 당일 열람 확인'],
				['침수·주행거리·사고 고지', '보험개발원 카히스토리 및 전손·침수·계기판 조작 없음 확인'],
				['매수자 자동차보험 개시', '차량 열쇠 인도 직전 매수자 명의 자동차보험 효력 개시 확인'],
				['명의이전 법정 기한', '자동차관리법 제12조에 따라 ' + regDeadline + ' 이내 구청·민원24 이전등록 완료']
			] : [
				['계정·원격잠금 완전 해제', 'Apple 나의 찾기(iCloud) / 삼성·구글 FRP 계정 로그아웃 현장 초기화 확인'],
				['분실·도난 및 25% 선택약정', '이동전화 단말기 자급제 사이트(IMEI) 분실·도난 없음 및 정상해지 확인'],
				['핵심 기능·배터리 현장 검수', '디스플레이 잔상·터치·카메라·포트·스피커·배터리 사이클 이상 없음 확인'],
				['정품 구성품·보증기간', '박스·충전기 포함 여부 및 제조사 무상보증/케어 잔여일 확인']
			];

			return [
				docHeader(itemCat + ' 표준 매매계약서 및 하자고지 확인서', '거래 목적물: ' + itemName),
				makeTable([
					['매도인 (양도인)', blank($('seller'), '김매도'), '매수인 (양수인)', blank($('buyer'), '이매수')],
					['목적물 식별정보', serialNo, '인도·잔금 지급일', fmtDate(tradeD)],
					['총 매매대금', won(price), '계약금 / 잔금', won(downPay) + ' / ' + won(remainPay)],
					['사전 고지 하자 내역', defectNote, isCar ? '명의이전 기한' : '직거래 검수 방식', isCar ? (regDeadline + ' 이내 (매수인 책임 이전)') : '대면 현장 작동 검수 완료']
				]),
				checkGrid(checks),
				clauseList([
					'제1조(소유권 이전 및 인도) 매도인은 잔금 ' + won(remainPay) + ' 수령과 동시에 목적물' + (isCar ? ' 및 이전등록 서류 일체' : '') + '를 인도하며, 인도 시점 이후 발생하는 과태료·사고·파손 책임은 매수인에게 귀속된다.',
					'제2조(하자담보책임 및 면책 특약) 민법 제580조와 관련하여 매수인은 위 사전 고지된 하자 및 중고 물품의 통상적 사용감을 현장에서 직접 확인·수용하고 매수하므로 인도 후 단순 변심 및 고지된 사유로 환불·감액을 청구하지 아니한다. 단, 매도인이 고의로 은폐한 중대 하자(침수·도난품·주행거리 조작·미고지 메인보드 수리 등)는 면책되지 아니한다.'
				]),
				signBox('매도인 (양도인)', $('seller'), '매수인 (양수인)', $('buyer'), fmtDate(tradeD))
			];
		},

		/* (7) 자동차보험 다이렉트 특약 조합별 할인율 & 갱신 체크리스트 매칭기 */
		auto_insurance: function () {
			var basePrem = num('base') || 950000;
			var directPct = num('direct') || 17.5;
			var milePct = num('mileage') || 28;
			var tmapPct = num('safe') || 12;
			var adasPct = num('adas') || 6;
			var childPct = num('child') || 7;
			var bboxPct = num('bbox') || 3;

			var upfrontFactor = (1 - directPct / 100) * (1 - tmapPct / 100) * (1 - adasPct / 100) * (1 - childPct / 100) * (1 - bboxPct / 100);
			var upfrontPay = Math.round(basePrem * upfrontFactor);
			var mileageRefund = Math.round(upfrontPay * (milePct / 100));
			var finalNet = upfrontPay - mileageRefund;
			var naiveSumPct = directPct + milePct + tmapPct + adasPct + childPct + bboxPct;
			var realEffPct = (1 - finalNet / basePrem) * 100;

			var quotes = lines('quotes').filter(function (r) { return toNum(r[1]); });
			var compRows = [[
				'내 특약 조합 시뮬레이션',
				won(upfrontPay),
				'- ' + won(mileageRefund) + ' (' + milePct + '%)',
				won(finalNet),
				'실효 ' + pct(realEffPct, 1) + ' 절감'
			]];
			var bestName = '내 특약 조합 시뮬레이션', bestCost = finalNet;
			quotes.forEach(function (r) {
				var qPay = toNum(r[1]);
				var qMile = toNum(r[2]) || milePct;
				var qCard = toNum(r[3]) || 0;
				var qRefund = Math.round(qPay * (qMile / 100));
				var qNet = Math.max(0, qPay - qRefund - qCard);
				if (qNet < bestCost) { bestCost = qNet; bestName = r[0] || '비교 보험사'; }
				compRows.push([r[0] || '비교 보험사', won(qPay), '- ' + won(qRefund) + ' / 혜택 -' + won(qCard), won(qNet), qNet <= finalNet ? '최저가 후보' : ('+' + won(qNet - bestCost))]);
			});

			updateTopSummary([
				'단순합산 착시 ' + pct(naiveSumPct, 1) + ' vs 복리 실효할인 ' + pct(realEffPct, 1),
				'선결제 보험료 ' + won(upfrontPay) + ' / 만기 마일리지 환급 ' + won(mileageRefund),
				'최종 실부담 ' + won(bestCost) + ' (' + bestName + ')'
			]);

			return [
				docHeader('2027 다이렉트 자동차보험 특약 조합 실부담액 & 갱신 점검표', '오프라인 기준 보험료 ' + won(basePrem) + ' 대비 총 ' + won(basePrem - finalNet) + ' 절감'),
				makeTable(compRows, ['비교 구분', '가입 시 결제액', '만기 환급·결제혜택', '만기 실질 부담액', '판정']),
				makeTable([
					['착시 주의 (단순 합산 vs 복리 적용)', '광고상 특약 숫자를 단순 더하면 ' + pct(naiveSumPct, 1) + '처럼 보이지만, 실제로는 선할인 후 잔여 보험료에 순차 곱셈(복리 차감)이 적용되어 실질 총할인율은 ' + pct(realEffPct, 1) + '입니다.'],
					['보장 공백 방어 1순위', '자기신체사고(자손) 대신 치료비·위자료 전액 한도 내 보상되는 [자동차상해(자상)] 선택 여부를 반드시 확인하세요(보험료 차이 연 1~3만 원 수준).'],
					['대물배상 & 무보험차상해', '고가 수입차·다중 추돌 대비 대물배상 5억~10억 원 설정 및 무보험차상해(다른 차 운전·보행 중 사고 보장) 특약 포함 여부를 점검하세요.']
				])
			];
		},

		/* (8) 포장이사·반포장·용달 견적 비교표 & 추가금 방어 체크리스트 매칭기 */
		moving_matcher: function () {
			var moveType = $('movetype') || '포장이사 (전 과정 포장·정리)';
			var tons = $('tons') || '5톤 (30평대 표준)';
			var ladderOut = num('ladder_out') || 150000;
			var ladderIn = num('ladder_in') || 150000;
			var peakPct = $('peak') === '손없는날·금토·월말 (할증 주의)' ? 20 : 0;
			var airconFee = num('aircon') || 180000;
			var extraOpt = num('extra') || 0;

			var raw = lines('quotes').filter(function (r) { return toNum(r[1]); });
			if (!raw.length) {
				raw = [
					['A관허익스프레스', '1150000', '사다리별도', '적재물보험가입'],
					['B포장이사', '1420000', '사다리포함', '시스템장분해포함'],
					['C팀직거래', '1050000', '사다리별도', '식대요구주의']
				];
			}
			var list = raw.map(function (r) {
				var base = toNum(r[1]);
				var incLadder = (r[2] || '').indexOf('포함') >= 0;
				var lad = incLadder ? 0 : (ladderOut + ladderIn);
				var total = base + lad + airconFee + extraOpt;
				return {
					name: r[0] || '이사업체',
					base: base,
					lad: lad,
					opt: airconFee + extraOpt,
					total: total,
					note: (incLadder ? '사다리 포함' : '사다리 ' + won(lad) + ' 가산') + (r[3] ? ' · ' + r[3] : '')
				};
			}).sort(function (a, b) { return a.total - b.total; });

			var gap = list.length > 1 ? (list[list.length - 1].total - list[0].total) : 0;
			updateTopSummary([
				moveType.split(' ')[0] + ' · ' + tons + (peakPct ? ' (손없는날 성수기)' : ' (평일 비수기)'),
				'1위 최저 총액 ' + list[0].name + ' ' + won(list[0].total),
				'최고가 대비 ' + won(gap) + ' 절약 (사다리·에어컨 통합 기준)'
			]);

			return [
				docHeader('이사 업체별 숨은 부대비용 통합 총액 비교표', moveType + ' · ' + tons + (peakPct ? ' · 손없는날 평일 이전 시 평균 15~25% 추가 절감 가능' : '')),
				makeTable(list.map(function (x, i) {
					return [(i + 1) + '위', x.name, won(x.base), won(x.lad + x.opt), won(x.total), x.note];
				}), ['순위', '업체명', '기본 견적', '사다리·에어컨·옵션', '실질 총부담액', '포함 조건']),
				checkGrid([
					['관허 주선사업자 확인', '무허가 당일 하청 피해 방지를 위해 화물자동차 운송주선사업 허가증·적재물배상책임보험 확인'],
					['당일 추가금 0원 특약', '방문견적서에 작업 인원수(남/여), 차량 대수, 식대·수고비 요구 없음, 사다리차 불발 시 계단비 기준 명시'],
					['계약금 10% 표준약관', '공정위 이사화물 표준약관상 계약금은 총액의 10% 이내로 지급하고 현금 완납 선입금 요구 거절'],
					['파손 책임 기한', '가전·가구 파손 발견 시 이사 당일 현장에서 사진 촬영 및 인수증에 특기사항 기재']
				])
			];
		},

		/* (9) 정수기·공기청정기·비데·안마의자 렌탈 vs 일시불 구매 3년/5년 총비용 손익 매칭기 */
		appliance_tco: function () {
			var item = $('item') || '직수 냉온정수기';
			var monthlyRental = num('rental') || 34900;
			var cardDisc = num('carddisc') || 15000;
			var cardMonths = Math.min(60, num('cardmonths') || 36);
			var regFee = num('regfee') || 0;
			var buyPrice = num('buyprice') || 890000;
			var annualFilter = num('filter') || 110000;
			var repairReserve5y = num('repair5y') || 80000;

			var m36Card = Math.min(36, cardMonths);
			var rental36 = monthlyRental * 36 - cardDisc * m36Card + regFee;
			var buy36 = buyPrice + annualFilter * 2; // 1년차 기본 필터 포함 가정 외 2~3년차 교체
			var rental60 = monthlyRental * 60 - cardDisc * cardMonths + regFee;
			var buy60 = buyPrice + annualFilter * 4 + repairReserve5y;

			var netMonthlyAvg60 = Math.max(1, (rental60 - regFee) / 60);
			var breakEvenMonth = Math.ceil(buyPrice / netMonthlyAvg60);
			var winner60 = buy60 <= rental60 ? ('일시불+자가필터가 5년간 ' + won(rental60 - buy60) + ' 유리') : ('제휴카드 렌탈이 5년간 ' + won(buy60 - rental60) + ' 유리');

			updateTopSummary([
				'3년(36개월) 총비용: 렌탈 ' + won(rental36) + ' vs 일시불 ' + won(buy36),
				'5년(60개월 소유권이전): 렌탈 ' + won(rental60) + ' vs 일시불 ' + won(buy60),
				winner60 + ' (단순 원금회수 약 ' + breakEvenMonth + '개월)'
			]);

			return [
				docHeader(item + ' — 렌탈(약정·제휴카드) vs 일시불 자가관리 3년·5년 총비용(TCO) 비교', '제휴카드 실적 충족 인정: 60개월 중 ' + cardMonths + '개월 반영'),
				makeTable([
					['렌탈 (제휴카드 실적 ' + cardMonths + '개월 충족)', won(rental36), won(rental60), '무상 A/S·방문케어 포함 · 중도해지 위약금 주의'],
					['렌탈 (제휴카드 미충족 · 정상요금)', won(monthlyRental * 36 + regFee), won(monthlyRental * 60 + regFee), '카드 실적 미달 시 실제 청구 총액'],
					['일시불 구매 + 정품필터 자가교체', won(buy36), won(buy60), '소유권 즉시 취득 · 위약금 0원 · 1년 후 유상수리 예비비 반영']
				], ['선택 방식', '3년(36개월) 총비용', '5년(60개월) 총비용', '핵심 장단점']),
				makeTable([
					['5년 최종 손익 판정', winner60],
					['제휴카드 착시 경고', '제휴카드 월 ' + won(cardDisc) + ' 할인은 본래 다른 할인·적립 카드에서 받을 수 있던 기회비용이며, 전월 실적(보통 30만~70만 원)을 한 달이라도 놓치면 정상 렌탈료 ' + won(monthlyRental) + '이 그대로 청구됩니다.'],
					['의무약정 vs 소유권이전', '의무사용 3년 후 해지하면 위약금은 없더라도 기기를 반납해야 하며, 대개 5년(60개월)을 다 채워야 소유권이 이전됩니다.']
				])
			];
		},

		/* (10) 해외송금(은행 vs 핀테크 송금앱) 금액·통화별 수수료·환전 스프레드 실수령액 비교 매칭기 */
		remittance: function () {
			var krwBudget = num('krw') || 5000000;
			var cur = $('currency') || 'USD';
			var midRate = num('midrate') || (cur === 'JPY' ? 9.45 : (cur === 'EUR' ? 1520 : 1430));
			var bankSpreadPct = num('bankspread') || 0.5; // 50% 환율우대 시 약 0.5%
			var bankFixedKrw = num('bankfee') || 18000; // 송금+전신료
			var swiftInterFx = num('swiftfx') || (cur === 'JPY' ? 3000 : 22); // 중개·수취은행 외화 차감
			var appSpreadPct = num('appspread') || 0.25;
			var appFeeKrw = num('appfee') || 5000;

			// 은행 일반창구 (우대 없음 ~1.0% 스프레드 + 창구수수료 +10,000원)
			var branchRate = midRate * 1.01;
			var branchFx = Math.max(0, (krwBudget - (bankFixedKrw + 10000)) / branchRate - swiftInterFx);

			// 주거래은행 모바일 우대 송금
			var mobBankRate = midRate * (1 + bankSpreadPct / 100);
			var mobBankFx = Math.max(0, (krwBudget - bankFixedKrw) / mobBankRate - swiftInterFx);
			var mobBankHiddenKrw = Math.round((krwBudget - bankFixedKrw) * (bankSpreadPct / 100) + swiftInterFx * midRate);

			// 핀테크 해외송금 앱
			var appRate = midRate * (1 + appSpreadPct / 100);
			var appFx = Math.max(0, (krwBudget - appFeeKrw) / appRate);
			var appHiddenKrw = Math.round((krwBudget - appFeeKrw) * (appSpreadPct / 100));

			var list = [
				{ name: '핀테크 해외송금 전문앱', fx: appFx, fee: appFeeKrw + appHiddenKrw, note: '표면수수료 ' + won(appFeeKrw) + ' + 환율차 ' + won(appHiddenKrw) },
				{ name: '주거래은행 모바일 비대면 송금', fx: mobBankFx, fee: bankFixedKrw + mobBankHiddenKrw, note: '전신·송금료 ' + won(bankFixedKrw) + ' + 환율·중개수수료 약 ' + won(mobBankHiddenKrw) },
				{ name: '은행 영업점 일반 창구 SWIFT', fx: branchFx, fee: Math.round(krwBudget - branchFx * midRate), note: '창구 수수료 + 기본 전신환 매도율 + 중개수수료 차감' }
			].sort(function (a, b) { return b.fx - a.fx; });

			var diffFx = list[0].fx - list[1].fx;
			var diffKrw = Math.round(diffFx * midRate);
			var usdEquiv = cur === 'USD' ? (krwBudget / midRate) : (krwBudget / 1430);

			updateTopSummary([
				'1위 최다 수령: ' + list[0].name + ' (' + fxFmt(list[0].fx, cur) + ')',
				'2위 대비 +' + fxFmt(diffFx, cur) + ' (원화 약 ' + won(diffKrw) + ' 절약)',
				usdEquiv > 5000 ? '미화 5천 불 초과 구간 — 송금 사유·지정외국환은행 확인' : '건당 미화 5천 불 이하 무증빙 간편송금 구간'
			]);

			return [
				docHeader('원화 ' + won(krwBudget) + ' 해외송금 경로별 현지 실수령액 비교표', '적용 매매기준율: 1 ' + cur + ' = ' + midRate + '원 기준 (JPY·VND도 1단위 원화 환산값 입력)'),
				makeTable(list.map(function (x, i) {
					return [(i + 1) + '위', x.name, fxFmt(x.fx, cur), won(x.fee), x.note];
				}), ['순위', '송금 경로', '현지 최종 실수령액', '실질 총수수료(환율차 포함)', '비용 구조 분해']),
				makeTable([
					['수수료 0원 광고 함정 점검', '송금수수료 무료여도 적용 환율이 매매기준율보다 0.8~1.2% 높으면 500만 원 송금 시 4만~6만 원이 환율 스프레드로 빠집니다. 반드시 [최종 현지 수령 외화 금액]으로 비교하세요.'],
					['외국환거래 규정 체크', '건당 미화 5,000달러 이하(연간 누계 10만 달러 이내)는 증빙서류 없이 송금 가능하며, 유학·체재비·해외부동산 등 고액 송금은 거래외국환은행 지정이 필요합니다.']
				])
			];
		},

		/* (11) 노트북·태블릿·스마트폰 용도별 스펙·자급제·교육할인·리퍼 최저가 구매 의사결정 매칭기 */
		device_matcher: function () {
			var cat = $('devcat') || '노트북 (맥북·그램·갤럭시북 등)';
			var usage = $('usage') || '코딩·데이터분석·다중 브라우저 탭 (중고부하)';
			var openPrice = num('openprice') || 1890000;
			var cardPct = num('cardpct') || 7;
			var eduPrice = num('eduprice') || 1740000;
			var eduGift = num('edugift') || 120000;
			var refurbPrice = num('refurbprice') || 1490000;
			var carePrice = num('careprice') || 0;

			var specMap = {
				'문서작성·인강·웹서핑 (경량 사무·학습)': ['RAM 16GB (스마트폰·태블릿은 8GB+)', 'SSD 256~512GB', '1.2kg 이하 휴대성·배터리 12시간+ 우선 (외장 GPU 불필요 — 오버스펙 지출 방어)'],
				'코딩·데이터분석·다중 브라우저 탭 (중고부하)': ['RAM 24~32GB 권장 (온보드 8GB 절대 회피)', 'NVMe SSD 512GB~1TB', '고해상도(QHD+/Retina) 논글레어·USB-C PD 충전·멀티모니터 출력 확인'],
				'4K 영상편집·3D·로컬 AI 추론 (크리에이터)': ['통합메모리/RAM 32~64GB+', '고속 SSD 1TB~2TB + 외장 SSD', '고성능 GPU/미디어엔진·P3 광색역·지속 발열 팬 쿨링 구조 필수'],
				'고주사율 3D 게이밍·방송 송출': ['RAM 32GB + 외장 RTX급 GPU(TGP 확인)', 'SSD 1TB+', '120~240Hz 주사율·어댑터 포함 무게 및 전원 연결 환경 점검']
			};
			var rec = specMap[usage] || specMap['코딩·데이터분석·다중 브라우저 탭 (중고부하)'];

			var openNet = Math.round(openPrice * (1 - cardPct / 100)) + carePrice;
			var eduNet = Math.max(0, eduPrice - eduGift) + carePrice;
			var refurbNet = refurbPrice + carePrice;

			var options = [
				{ name: '오픈마켓·공홈 카드 즉시할인 새제품', pay: Math.round(openPrice * (1 - cardPct / 100)) + carePrice, eff: openNet, note: '카드 ' + cardPct + '% 즉시할인 적용 · 미개봉 신품' },
				{ name: '공식 교육할인 스토어 (학생·교직원)', pay: eduPrice + carePrice, eff: eduNet, note: '사은품 체감가 ' + won(eduGift) + ' 차감 반영 · 자격 인증 필요' },
				{ name: '제조사 공식 인증 리퍼비시 / S급 검수품', pay: refurbNet, eff: refurbNet, note: '신품 대비 ' + won(Math.max(0, openNet - refurbNet)) + ' 절감 · 보증기간 확인 필수' }
			].sort(function (a, b) { return a.eff - b.eff; });

			updateTopSummary([
				'권장 최소 스펙: ' + rec[0] + ' / ' + rec[1],
				'1위 최적 구매처: ' + options[0].name + ' (체감 ' + won(options[0].eff) + ')',
				'2위 대비 ' + won(options[1].eff - options[0].eff) + ' 절약'
			]);

			return [
				docHeader(cat + ' — 용도별 스펙 판정 & 3대 구매채널 실질 최저가 비교', '선택 용도: ' + usage),
				makeTable([
					['권장 메모리(RAM)', rec[0]],
					['권장 저장용량(SSD)', rec[1]],
					['과소비 방어 핵심 포인트', rec[2]]
				]),
				makeTable(options.map(function (x, i) {
					return [(i + 1) + '위', x.name, won(x.pay), won(x.eff), x.note];
				}), ['순위', '구매 채널', '실제 카드 결제액', '사은품 반영 체감원가', '검증 메모'])
			];
		},

		/* (12) 국내(제주)·해외(일본·미국·유럽) 렌터카 자차보험 보장범위·추가금 비교 매칭기 */
		rental_car_cdw: function () {
			var region = $('region') || '일본 (NOC 휴차보상료·단독사고 주의)';
			var days = Math.max(1, num('days') || 4);
			var baseDaily = num('basedaily') || 65000;
			var basicInsDaily = num('basicins') || 14000;
			var superInsDaily = num('superins') || 26000;
			var otaInsDaily = num('otains') || 13000;
			var deductible = num('deduct') || 500000;
			var nocFee = num('noc') || 300000;

			var baseTotal = baseDaily * days;
			var optBasic = {
				name: '일반/기본 자차 (면책금·휴차료 본인부담)',
				rentPay: baseTotal + basicInsDaily * days,
				scratchRisk: baseTotal + basicInsDaily * days + deductible + nocFee,
				note: '무사고 시 저렴하나 경미 접촉·단독 파손 시 면책금 ' + won(deductible) + '+휴차료(NOC) ' + won(nocFee) + ' 즉시 부담'
			};
			var optSuper = {
				name: '현지 렌터카사 직가입 슈퍼/완전무제한 자차(NOC 면제)',
				rentPay: baseTotal + superInsDaily * days,
				scratchRisk: baseTotal + superInsDaily * days,
				note: '현지 반납 시 서류·선결제 없이 0원 즉시 종결 (타이어·휠·유리·단독사고 포함 약관 확인)'
			};
			var optOta = {
				name: '기본자차 + OTA 플랫폼 풀커버리지(사후청구형)',
				rentPay: baseTotal + basicInsDaily * days + otaInsDaily * days,
				scratchRisk: baseTotal + basicInsDaily * days + otaInsDaily * days,
				note: '보험료 절감 가능하나 사고 시 현지에 먼저 카드 결제 후 폴리스리포트·영수증으로 사후 환급 청구 필요'
			};

			var extraForPeace = optSuper.rentPay - optBasic.rentPay;
			var regTip = {
				'국내·제주 (완전자차 한도·단독사고 확인)': '제주·내륙 렌터카는 이름만 완전자차이고 보장한도가 200만~300만 원이거나 단독사고·타이어·휠·출동서비스가 제외된 상품이 많으니 [보장한도 무제한 + 단독사고 포함] 여부를 확인하세요.',
				'일본 (NOC 휴차보상료·단독사고 주의)': '일본은 경미한 긁힘에도 경찰 사고증명서(110번)가 없으면 자차보험 적용이 거절되며, 자력 주행 시 2만 엔·견인 시 5만 엔의 NOC(휴차보상료)가 면제되는 안심보장(RAP/NOC 커버) 포함이 핵심입니다.',
				'미국·캐나다 (CDW/LDW + LIS 대인·대물 100만불)': '북미는 차량 파손 면책(CDW/LDW) 못지않게 상대방 의료·배상 한도인 LIS/SLI(대인·대물 50만~100만 달러) 포함 여부가 가장 중요합니다.',
				'유럽 (Super CDW 높은 면책금·유리/타이어)': '유럽 기본 CDW는 자기부담금(Excess)이 1,000~2,500유로로 매우 높고 휠·유리·하부가 제외되므로 Super CDW(Zero Excess) 또는 풀커버리지 대비가 필수입니다.'
			}[region] || '';

			updateTopSummary([
				region.split(' ')[0] + ' ' + days + '일 · 무사고 총액: 일반 ' + won(optBasic.rentPay) + ' vs 직가입 슈퍼 ' + won(optSuper.rentPay),
				'슈퍼자차 추가비용 총 ' + won(extraForPeace) + ' (1일 +' + won(extraForPeace / days) + ')',
				'경미 사고 발생 시 일반자차 총지출 ' + won(optBasic.scratchRisk) + ' 대비 ' + won(optBasic.scratchRisk - optSuper.scratchRisk) + ' 방어'
			]);

			return [
				docHeader(region + ' · ' + days + '일 렌터카 자차보험 옵션별 무사고 vs 사고 시 총지출 비교', '1일 기본 대여료 ' + won(baseDaily) + ' 기준'),
				makeTable([
					[optSuper.name, won(optSuper.rentPay), won(optSuper.scratchRisk), optSuper.note],
					[optOta.name, won(optOta.rentPay), won(optOta.scratchRisk) + ' (선결제 후 환급)', optOta.note],
					[optBasic.name, won(optBasic.rentPay), won(optBasic.scratchRisk), optBasic.note]
				], ['보험 구성', '무사고 시 총결제액', '경미 파손·접촉 시 예상 총지출', '현장 처리 차이']),
				makeTable([
					['권역별 필수 방어 수칙', regTip],
					['차량 인수 1분 루틴', '출발 전 범퍼 하단·휠 4개·앞유리 돌빵·루프·연료 게이지를 4K 동영상으로 한 바퀴 촬영해 두면 반납 시 기존 흠집 오인 청구를 100% 차단할 수 있습니다.']
				])
			];
		}
	};

	if (!TOOLS[tool]) return;
	function render() {
		while (out.firstChild) out.removeChild(out.firstChild);
		TOOLS[tool]().forEach(function (node) { out.appendChild(node); });
	}

	function buildShareLink() {
		var q = new URLSearchParams();
		fields.forEach(function (f) {
			if (f.hasAttribute('data-private')) return;
			var val = f.type === 'checkbox' ? (f.checked ? '1' : '0') : String(f.value || '').trim();
			if (!val) return;
			q.set(f.name, val.slice(0, 1500));
		});
		var qs = q.toString();
		return location.origin + location.pathname + (qs ? '?' + qs : '');
	}

	function say(t) {
		if (msg) msg.textContent = t;
	}

	function shareResult() {
		var url = buildShareLink();
		var shareData = { title: document.title, text: document.title + ' — 내 입력 조건·계산 결과 바로 보기', url: url };
		if (navigator.share) {
			navigator.share(shareData).then(function () {
				say('공유 창을 열었습니다. (이름·계좌 등 개인 식별란은 링크에서 자동 제외됩니다)');
			}).catch(function () {});
		} else if (navigator.clipboard && navigator.clipboard.writeText) {
			navigator.clipboard.writeText(url).then(function () {
				say('내 견적·문서 조건 링크를 복사했습니다. 카카오톡이나 메신저에 붙여 넣으세요. (개인 식별란 제외)');
			}, function () {
				say('공유 링크: ' + url);
			});
		} else {
			say('공유 링크: ' + url);
		}
	}

	var initQ = new URLSearchParams(location.search);
	fields.forEach(function (f) {
		if (f.hasAttribute('data-private') || !initQ.has(f.name)) return;
		var v = initQ.get(f.name).slice(0, 1500);
		if (f.type === 'checkbox') {
			f.checked = (v === '1' || v === 'true');
		} else if (f.tagName === 'SELECT') {
			var ok = Array.prototype.some.call(f.options, function (o) { return o.value === v; });
			if (ok) f.value = v;
		} else {
			f.value = v;
		}
	});

	form.addEventListener('input', render);
	form.addEventListener('change', render);
	form.addEventListener('submit', function (e) { e.preventDefault(); render(); });

	var shareBtn = document.getElementById('w159-share');
	if (shareBtn) shareBtn.addEventListener('click', shareResult);

	var printBtn = document.getElementById('w159-print');
	if (printBtn) printBtn.addEventListener('click', function () { window.print(); });

	var resetBtn = document.getElementById('w159-reset');
	if (resetBtn) resetBtn.addEventListener('click', function () {
		fields.forEach(function (f) {
			if (f.hasAttribute('data-default')) {
				f.value = f.getAttribute('data-default').replace(/\\n/g, '\n');
			}
		});
		render();
		say('표준 예시 조건으로 다시 불러왔습니다. 내 실제 금액·조건으로 수정해 즉시 인쇄하거나 공유하세요.');
	});

	render();
})();

