/* 2027 구매·개통 매칭기와 문서 생성기 공통 엔진. DOM 은 createElement/textContent 만 쓴다. */
(function () {
	'use strict';
	var form = document.getElementById('w158-form');
	if (!form) return;
	var tool = form.getAttribute('data-tool');
	var out = document.getElementById('w158-out');
	var msg = document.getElementById('w158-msg');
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
		var t = el('table', 'w158-t');
		var body = document.createElement('tbody');
		if (head) rows = [head].concat(rows);
		rows.forEach(function (r, i) {
			var tr = document.createElement('tr');
			r.forEach(function (c, j) { tr.appendChild(el((head && i === 0) || (!head && j === 0) ? 'th' : 'td', '', String(c))); });
			body.appendChild(tr);
		});
		t.appendChild(body);
		return t;
	}
	function H(t) { return el('h3', 'w158-h', t); }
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

	var TOOLS = {
		esim: function () {
			var days = num('days'), gb = num('gb'), people = Math.max(1, num('people')), total = days * gb, list = [];
			if (!days) return need('여행 일수와 받아 본 가격을 입력하면 1인당 총액을 비교합니다.');
			if (num('roam')) list.push(['통신사 로밍', num('roam') * days, '1일 요금 × ' + days + '일']);
			lines('plans').forEach(function (r) {
				var p = toNum(r[1]), g = toNum(r[2]);
				if (p) list.push([r[0] || 'eSIM', p, g && g < total ? '데이터 ' + g + 'GB: 예상 ' + total + 'GB 에 부족' : (g ? '데이터 ' + g + 'GB' : '용량 미입력')]);
			});
			if (num('wifi')) list.push(['포켓와이파이', num('wifi') * days / people, people + '명이 나눠 씀']);
			if (!list.length) return need('로밍 1일 요금, eSIM 상품, 포켓와이파이 대여료 중 하나 이상을 입력해 주세요.');
			return [P('예상 데이터 사용량 ' + total + 'GB')].concat(rank(list, '방식(1인)'));
		},
		phone: function () {
			var price = num('price'), plan = num('plan'), rate = num('rate'), m = Math.min(24, num('promo')), list = [];
			if (!price) return need('단말 가격과 요금을 입력하면 24개월 총통신비를 비교합니다.');
			if (num('mvno') || num('mvnoafter')) list.push(['자급제 + 알뜰폰', price - num('card') + num('mvno') * m + num('mvnoafter') * (24 - m), '할인 ' + m + '개월 후 정상가']);
			if (plan) {
				list.push(['통신3사 선택약정', price + plan * (1 - rate / 100) * 24, '요금 ' + rate + '% 할인']);
				list.push(['통신3사 공시지원금', price - num('subsidy') + plan * 24, '지원금 ' + won(num('subsidy'))]);
			}
			return list.length ? rank(list, '가입 방식(24개월)') : need('알뜰폰 요금 또는 통신3사 요금제를 입력해 주세요.');
		},
		internet: function () {
			var m = num('months') || 36;
			if (!num('stayfee') && !num('movefee')) return need('재약정 조건과 이동 조건의 월 요금을 입력해 주세요.');
			var stay = num('stayfee') * m - num('staycash');
			var move = num('movefee') * m - num('movecash') + num('install') + num('penalty');
			return rank([['현재 통신사 재약정', stay, '사은품 ' + won(num('staycash'))], ['통신사 이동', move, '설치비·위약금 포함']], m + '개월 실부담');
		},
		ev: function () {
			var car = $('car'), inlet = $('inlet'), st = $('station'), need_ = num('watts'), car_ = num('v2l');
			var rows = [['차종', car], ['내 차 충전구', inlet], ['이용할 충전기', st]];
			var verdict;
			if (inlet === '모름') verdict = '충전구 모양을 실물과 취급설명서로 먼저 확인하세요. 충전구를 모르면 어댑터를 고를 수 없습니다.';
			else if (inlet === st) verdict = '충전구와 충전기 규격이 같아 어댑터가 필요 없습니다.';
			else verdict = st + ' 충전기를 ' + inlet + ' 차량에 쓰려면 "' + st + ' → ' + inlet + '" 방향 어댑터가 필요합니다. 차량 제조사와 충전사업자가 허용하는지 확인한 뒤 구매하세요.';
			rows.push(['어댑터 판정', verdict]);
			if (need_) rows.push(['V2L 판정', !car_ ? '취급설명서의 V2L 최대 출력을 입력해 주세요.' : need_ <= car_ * 0.8 ? '여유 있음 (출력의 ' + Math.round(need_ / car_ * 100) + '%)' : need_ <= car_ ? '가능하지만 여유가 적음: 기동전력이 큰 기기는 차단될 수 있음' : '초과: 기기를 줄여야 합니다']);
			return [table(rows)];
		},
		range: function () {
			var hi = num('warm'), lo = num('cold'), t = parseFloat($('temp')), list = [];
			if (!hi || !lo || !isFinite(t)) return need('상온·저온 1회 충전 주행거리와 오늘 기온을 입력해 주세요.');
			var r = t >= 25 ? hi : t <= -7 ? lo : lo + (hi - lo) * (t + 7) / 32;
			var soc = Math.min(100, num('soc') || 100);
			var nodes = [table([['기온', t + '℃'], ['가득 충전 추정', Math.round(r) + 'km'], ['현재 잔량 ' + soc + '% 추정', Math.round(r * soc / 100) + 'km']])];
			var kwh = num('kwh') * Math.max(0, num('target') - soc) / 100;
			lines('prices').forEach(function (x) { if (toNum(x[1]) && kwh) list.push([x[0] || '사업자', kwh * toNum(x[1]), toNum(x[1]) + '원/kWh']); });
			if (list.length) nodes = nodes.concat([P(num('target') + '%까지 약 ' + kwh.toFixed(1) + 'kWh 충전')], rank(list, '충전사업자'));
			return nodes;
		},
		backup: function () {
			var month = num('cloud'), ssd = num('ssd'), n = Math.max(1, num('copies')), years = num('years') || 3;
			if (!month && !ssd) return need('클라우드 월 요금과 SSD 가격을 입력해 주세요.');
			var list = [];
			if (month) list.push(['클라우드 구독', month * 12 * years, '해지하면 용량이 줄어듦']);
			if (ssd) list.push(['외장 SSD ' + n + '개', ssd * n, n > 1 ? '이중 보관' : '1개만 두면 고장에 취약']);
			if (month && ssd) list.push(['SSD 1개 + 클라우드', ssd + month * 12 * years, '서로 다른 두 곳에 보관']);
			return rank(list, years + '년 비용');
		},
		entry: function () {
			var c = $('country'), d = day($('date'));
			var M = {
				'일본': [['여권 유효기간과 체류 조건을 공식 안내에서 확인'], ['Visit Japan Web 에 입국·세관 정보 등록(선택) — services.digital.go.jp']],
				'대만': [['온라인 입국신고서(TWAC) 작성: 도착 전 3일 이내, 무료 — twac.immigration.gov.tw'], ['수수료를 요구하는 대행·사칭 사이트 주의']],
				'베트남': [['한국 일반여권 무비자 체류 45일 (외교부 안내)'], ['여권 잔여 유효기간 6개월 이상']],
				'유럽(솅겐)': [['출입국 전자등록(EES) 운영 중: 입국 때 얼굴·지문 등록 가능성'], ['ETIAS 시행 여부를 travel-europe.europa.eu 에서 확인']],
				'미국': [['ESTA 는 공식 사이트 esta.cbp.dhs.gov 에서 신청하고 수수료를 화면에서 확인'], ['승인 상태와 여권번호 일치 확인']]
			};
			var items = M[c].map(function (x) { return x[0]; }).concat([
				'왕복 항공권과 숙소 주소', '로밍·eSIM 설치와 국내 문자 수신 설정', '해외 결제 카드 2장 이상, 해외결제 차단 설정 확인', '여행자보험 증권과 긴급 연락처 저장', '상비약과 처방전 영문 사본']);
			var nodes = [el('h3', 'w158-h', c + ' 출국 체크리스트' + (d ? ' · ' + fmt(d) + ' 출발' : ''))];
			nodes.push(table(items.map(function (x) { return ['□', x]; })));
			if (d) nodes.push(P('점검일: 2주 전 ' + fmt(new Date(d - 14 * 864e5)) + ', 3일 전 ' + fmt(new Date(d - 3 * 864e5))));
			nodes.push(P('입국 요건은 바뀔 수 있습니다. 예약 전과 출발 전에 해당국 공식 사이트와 0404.go.kr 에서 다시 확인하세요.'));
			return nodes;
		},
		split: function () {
			var names = lines('names').map(function (r) { return r[0]; }).filter(Boolean);
			var exp = lines('items').filter(function (r) { return toNum(r[2]); });
			if (!names.length || !exp.length) return need('참여자(한 줄에 한 명)와 지출(낸 사람, 항목, 금액)을 입력해 주세요.');
			var paid = {}, total = 0, bad = [];
			names.forEach(function (n) { paid[n] = 0; });
			exp.forEach(function (r) {
				if (!(r[0] in paid)) { bad.push(r[0]); return; }
				paid[r[0]] += toNum(r[2]);
				total += toNum(r[2]);
			});
			var share = total / names.length;
			var bal = names.map(function (n) { return [n, paid[n] - share]; });
			var give = bal.filter(function (b) { return b[1] < -0.5; }).map(function (b) { return [b[0], -b[1]]; });
			var take = bal.filter(function (b) { return b[1] > 0.5; }).map(function (b) { return [b[0], b[1]]; });
			var moves = [];
			while (give.length && take.length) {
				var m = Math.min(give[0][1], take[0][1]);
				moves.push([give[0][0], take[0][0], won(m)]);
				give[0][1] -= m; take[0][1] -= m;
				if (give[0][1] < 0.5) give.shift();
				if (take[0][1] < 0.5) take.shift();
			}
			var nodes = [H('정산 내역서'), table([['총 지출', won(total)], ['참여 인원', names.length + '명'], ['1인 부담', won(share)]]),
				table(names.map(function (n) { return [n, won(paid[n]), won(paid[n] - share)]; }), ['이름', '낸 돈', '차액(+받을 돈)']),
				H('송금할 내용'), moves.length ? table(moves, ['보내는 사람', '받는 사람', '금액']) : P('송금할 금액이 없습니다.')];
			if (bad.length) nodes.unshift(P('참여자 목록에 없는 이름은 제외했습니다: ' + bad.join(', ')));
			return nodes;
		},
		invoice: function () {
			var items = lines('items').filter(function (r) { return toNum(r[2]); });
			if (!items.length) return need('품목, 수량, 단가를 한 줄에 하나씩 입력해 주세요. (예시 값 버튼을 누르면 즉시 미리보기가 생성됩니다.)');
			var sum = 0, mode = $('mode');
			var rows = items.map(function (r) { var q = toNum(r[1]) || 1, a = q * toNum(r[2]); sum += a; return [r[0] || '품목', q, won(toNum(r[2])), won(a)]; });
			var tail = [['공급가액(세전 총액)', won(sum)]];
			var basisNote = '';
			if (mode.indexOf('부가세 10%') >= 0) {
				var vat = Math.round(sum * 0.1);
				tail.push(['부가가치세 (10%)', won(vat)], ['청구 합계(공급대가)', won(sum + vat)], ['적용 기준', '일반과세 사업자 · 홈택스 전자세금계산서 별도 발급 대상']);
				basisNote = '과세사업자 거래명세서·견적서입니다. 적격증빙 효력을 위해 홈택스에서 전자세금계산서를 별도 발급하세요.';
			} else if (mode.indexOf('0%') >= 0) {
				tail.push(['원천징수·부가세', '0원 (해당 없음)'], ['실지급·청구 합계', won(sum)], ['적용 기준', '면세사업자 계산서 발급 또는 원천징수 비대상']);
				basisNote = '면세사업자 용역은 부가가치세 면제 대상이며 홈택스 전자계산서 발급 여부를 확인하세요.';
			} else {
				var is33 = mode.indexOf('3.3') >= 0;
				var r = is33 ? 0.03 : 0.02;
				var tax = Math.floor(sum * r / 10) * 10, local = Math.floor(tax * 0.1 / 10) * 10;
				if (tax < 1000) { tax = 0; local = 0; }
				tail.push(
					['원천징수 소득세 (' + (r * 100) + '%)', won(tax)],
					['지방소득세 (' + (r * 10).toFixed(1) + '%)', won(local)],
					['공제 후 실지급액', won(sum - tax - local)],
					['법정 세율 근거', is33 ? '예외 4대 업종(의료보건·보험모집·방문판매·음료배달) 또는 2026년 이전 지급분 3.3%' : '2027.1.1 이후 지급분 일반 인적용역 기본 2.2% (개정 소득세법 제129조 제1항 제3호)']
				);
				basisNote = (tax === 0 && sum > 0)
					? '소득세법 제86조 소액부징수(소득세 1,000원 미만) 구간에 해당하여 원천징수 세액이 0원으로 처리됩니다.'
					: '원천징수세액은 용역 제공일이 아닌 실제 대금 지급일 기준으로 지급처가 공제·신고하며(10원 미만 절사), 5월 종합소득세 확정신고에서 최종 정산합니다.';
			}
			return [H($('doc') + ' · 작성일 ' + blank($('date'))), table([['공급자(수행자)', blank($('from'))], ['공급받는 자(발주처)', blank($('to'))], ['대금 지급 예정일 기준', mode]]),
				table(rows, ['품목', '수량', '단가', '금액']), table(tail),
				P(basisNote)];
		},
		contract: function () {
			var wage = num('wage'), h = num('hours'), d = num('days'), week = h * d;
			if (!wage || !week) return need('시급, 하루 근로시간, 주 근무일을 입력해 주세요.');
			var hol = week >= 15 ? Math.min(week, 40) / 40 * 8 : 0;
			var mh = (Math.min(week, 40) + hol) * 365 / 7 / 12;
			var base = wage * Math.min(week, 40) * 365 / 7 / 12, holpay = wage * hol * 365 / 7 / 12, ded = num('deduct');
			var nodes = [];
			if (wage < 10700) nodes.push(P('경고: 입력한 시급이 2027년 최저임금 10,700원보다 낮습니다.'));
			if (week > 40) nodes.push(P('주 40시간을 넘는 연장근로 시간과 가산수당은 이 계산에 넣지 않았습니다.'));
			nodes.push(H('표준 근로계약서 초안'), table([
				['사용자', blank($('boss'))], ['근로자', blank($('worker'))], ['근무 장소·업무', blank($('work'))], ['근로 시작일', blank($('start'))],
				['소정근로시간', '1일 ' + h + '시간, 주 ' + d + '일 (주 ' + week + '시간)'], ['휴게시간', '4시간 근로에 30분 이상, 8시간에 1시간 이상'],
				['휴일', week >= 15 ? '개근 시 유급 주휴일 1일' : '주 15시간 미만: 주휴일 규정 적용 제외'], ['연차 유급휴가', '근로기준법에 따름(적용 대상인 경우)'],
				['임금', '시급 ' + won(wage)], ['지급일·방법', '매월 ___일, 근로자 명의 계좌']]),
				P('사용자 서명: ______________   근로자 서명: ______________   작성일: ______________'),
				H('월 급여명세서 초안'), table([
					['성명(식별정보)', blank($('worker'))], ['임금 지급일', '________'], ['기본급', won(base) + ' (시급 × 월 ' + (Math.min(week, 40) * 365 / 7 / 12).toFixed(1) + '시간)'],
					['주휴수당', won(holpay) + ' (시급 × 월 ' + (hol * 365 / 7 / 12).toFixed(1) + '시간)'], ['임금 총액', won(base + holpay)],
					['공제(직접 입력)', won(ded)], ['실지급액', won(base + holpay - ded)]]),
				P('월 환산은 365일÷7일÷12개월 평균이며 합계 ' + mh.toFixed(1) + '시간입니다. 실제 지급액은 출근일과 근로시간에 따라 달라집니다.'));
			return nodes;
		},
		notice: function () {
			var end = day($('end')), dep = num('deposit'), kind = $('kind');
			if (!end || !dep) return need('계약 만료일과 보증금을 입력해 주세요.');
			var from = addMonths(end, -6), to = addMonths(end, -2);
			var body = kind === '만료 전 갱신거절·반환 요청'
				? '본인은 위 주택의 임대차계약을 갱신하지 않겠음을 통지합니다. 계약 만료일인 ' + fmt(end) + '에 주택을 인도할 예정이니 같은 날 보증금 ' + won(dep) + '을 아래 계좌로 반환해 주시기 바랍니다.'
				: kind === '묵시적 갱신 후 해지'
					? '본인은 묵시적으로 갱신된 위 임대차계약의 해지를 통지합니다. 주택임대차보호법에 따라 이 통지를 받은 날부터 3개월이 지나면 해지 효력이 생기므로, 그날 보증금 ' + won(dep) + '을 아래 계좌로 반환해 주시기 바랍니다.'
					: '위 임대차계약은 ' + fmt(end) + '에 끝났으나 보증금 ' + won(dep) + '이 반환되지 않았습니다. 이 통지를 받은 날부터 7일 안에 아래 계좌로 반환해 주시기 바랍니다. 반환되지 않으면 임차권등기명령 신청 등 법적 절차를 검토하겠습니다.';
			var tl = [['갱신거절 통지 가능 기간', fmt(from) + ' ~ ' + fmt(to)], ['계약 만료일', fmt(end)]];
			if (kind !== '만료 전 갱신거절·반환 요청') tl = [['계약 만료일', fmt(end)], ['해지·반환 기준', kind === '묵시적 갱신 후 해지' ? '통지 도달 후 3개월' : '만료 후 미반환']];
			return [H('내용증명 초안'), table([['수신(임대인)', blank($('to'))], ['발신(임차인)', blank($('from'))], ['목적물', blank($('addr'))], ['반환 계좌', blank($('account'))]]),
				P('제목: 임대차계약 ' + (kind === '만료 후 보증금 미반환' ? '보증금 반환 최고' : '해지 및 보증금 반환 요청')), P(body),
				P('작성일 ______________   발신인 ______________ (서명)'), H('발송 타임라인'), table(tl),
				P('같은 문서 3부를 우체국에 가져가 내용증명으로 보내고, 배달 확인까지 챙기세요. 도달이 중요하므로 기간 끝에 보내지 마세요.')];
		},
		drive: function () {
			var rows = lines('log').filter(function (r) { return toNum(r[2]) > toNum(r[1]); });
			var cost = num('cost');
			if (!rows.length && !cost) return need('운행 기록(날짜, 주행전 km, 주행후 km, 용도) 또는 연간 차량 비용을 입력해 주세요.');
			var total = 0, biz = 0;
			var body = rows.map(function (r) {
				var km = toNum(r[2]) - toNum(r[1]), u = r[3] || '업무';
				total += km;
				if (u.indexOf('사적') < 0) biz += km;
				return [r[0], r[1], r[2], km, u];
			});
			var ratio = total ? biz / total : 0, nodes = [H('업무용 승용차 운행기록')];
			if (rows.length) nodes.push(table(body, ['날짜', '주행 전', '주행 후', '거리(km)', '용도']), table([['총 주행', total + 'km'], ['업무용(출퇴근 포함)', biz + 'km'], ['업무사용비율', (ratio * 100).toFixed(1) + '%']]));
			if (cost) {
				var cap = cost <= 15000000 ? cost : 15000000;
				nodes.push(table([['연간 차량 관련비용', won(cost)], ['기록 없을 때 인정', won(cap)], ['기록 있을 때 인정(비율 적용)', rows.length ? won(cost * ratio) : '운행 기록 필요']]),
					P('업무전용 보험 가입 요건, 감가상각비 한도, 보유 기간 월할은 별도로 확인해야 합니다.'));
			}
			return nodes;
		},
		spa: function () {
			var a = num('adult'), c = num('child');
			var list = lines('list').filter(function (r) { return toNum(r[1]) || toNum(r[4]); }).map(function (r) {
				var t = toNum(r[1]) * a + toNum(r[2]) * c + toNum(r[4]) - toNum(r[3]);
				return [r[0] || '후보', Math.max(0, t), '할인 ' + won(toNum(r[3])) + ' · 추가 ' + won(toNum(r[4]))];
			});
			if (!a && !c || !list.length) return need('인원과 후보 시설의 요금을 입력해 주세요.');
			return [P('대인 ' + a + '명, 소인 ' + c + '명 기준')].concat(rank(list, '시설'));
		},
		freeze: function () {
			var s = $('symptom'), part = num('part'), fix = num('fix');
			var M = {
				'수도 계량기·노출 배관이 얼었다': ['자가 조치 가능', '밸브 확인 후 미지근한 물수건이나 드라이어 약풍으로 천천히 녹입니다. 화기·끓는 물은 금지. 계량기 파손은 수도사업소에 연락합니다.'],
				'녹인 뒤 물이 샌다': ['수리 요청', '주 밸브를 잠그고 사진을 찍은 뒤 관리사무소나 수리업체에 연락합니다.'],
				'보일러 배관이 반복해서 언다': ['보온재·열선 검토', '인증 표시가 있는 열선을 설명서 길이대로 설치합니다. 겹쳐 감지 않습니다.'],
				'보일러 에러코드가 뜨고 난방이 안 된다': ['수리 요청', '설명서의 코드를 확인하고 제조사 서비스에 접수합니다. 내부를 열지 않습니다.'],
				'가스 냄새가 난다': ['즉시 대피·신고', '불과 스위치를 만지지 말고 창을 연 뒤 밸브를 잠그고 밖에서 도시가스사 또는 119에 신고합니다.']
			};
			var r = M[s], rows = [['증상', s], ['판정', r[0]], ['먼저 할 일', r[1]]];
			if (part && fix && (r[0] === '자가 조치 가능' || r[0] === '보온재·열선 검토')) rows.push(['비용 비교', '자가 부품 ' + won(part) + ' vs 출장수리 ' + won(fix) + ' (차액 ' + won(Math.abs(fix - part)) + ')']);
			return [table(rows)];
		},
		account: function () {
			var s = $('service'), x = $('symptom');
			var U = {'구글·유튜브': 'https://accounts.google.com/signin/recovery', '삼성': 'https://account.samsung.com', '애플': 'https://iforgot.apple.com', '네이버': 'https://nid.naver.com/user2/help/pwInquiry'};
			var S = {
				'비밀번호를 잊었다': ['평소 쓰던 기기·장소에서 복구 시작', '복구 이메일·전화번호 확인', '마지막으로 기억나는 비밀번호 입력'],
				'2단계 인증 번호를 못 받는다': ['이미 로그인된 다른 기기의 승인 알림 확인', '백업 코드 찾기', '통신사 스팸 차단과 번호 변경 여부 확인', '인증 앱 시간 자동 설정'],
				'해킹이 의심된다': ['복구 후 모든 기기에서 로그아웃', '복구 연락처와 전달 설정 확인', '같은 비밀번호를 쓴 다른 서비스 변경', '결제 내역 확인과 카드사 신고'],
				'계정이 잠겼다': ['반복 시도를 멈추고 안내된 대기 시간 지키기', '공식 안내 메일의 주소 확인', '본인 확인 자료 준비']
			};
			var nodes = [table(S[x].map(function (t, i) { return [(i + 1) + '단계', t]; }))];
			var a = el('a', 'w158-official', s + ' 공식 복구 페이지 열기 →');
			a.href = U[s]; a.rel = 'nofollow noopener'; a.target = '_blank';
			var bar = el('div', 'google-anno-skip w158-bar'); bar.appendChild(a); nodes.push(bar);
			nodes.push(P('비밀번호와 인증번호를 이 페이지나 전화 상대에게 알려주지 마세요.'));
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
	document.getElementById('w158-share').addEventListener('click', share);
	var ex = document.getElementById('w158-example');
	if (ex) ex.addEventListener('click', function () {
		fields.forEach(function (f) { if (f.hasAttribute('data-ex')) f.value = f.getAttribute('data-ex').replace(/\\n/g, '\n'); });
		render();
		say('예시 값을 채웠습니다. 실제 가격이 아니니 내 견적으로 바꿔 주세요.');
	});
	var pr = document.getElementById('w158-print');
	if (pr) pr.addEventListener('click', function () { window.print(); });
	render();
})();
