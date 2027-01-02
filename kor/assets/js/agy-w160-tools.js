/* Wave 160 AGY: B2B·부동산 PDF 서식 6종 + 보험·구독·생활 매칭기 6종 순수 DOM 엔진 (innerHTML 0건) */
(function () {
	'use strict';
	var form = document.getElementById('agy160-form');
	if (!form) return;
	var tool = form.getAttribute('data-tool');
	var out = document.getElementById('agy160-out');
	var msg = document.getElementById('agy160-msg');
	var topSummary = document.getElementById('agy160-top-summary');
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
	function toNum(s) {
		var v = parseFloat(String(s || '').replace(/[^0-9.\-]/g, ''));
		return isFinite(v) ? v : 0;
	}
	function won(v) {
		return Math.round(v).toLocaleString('ko-KR') + '원';
	}
	function pct(v, d) {
		return Number(v || 0).toFixed(d === undefined ? 1 : d) + '%';
	}
	function blank(v, fb) {
		return v ? v : (fb || '________________');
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
	function updateTopSummary(vals) {
		if (!topSummary || !vals || !vals.length) return;
		var tds = topSummary.querySelectorAll('td[data-sum]');
		vals.forEach(function (val, idx) {
			if (tds[idx]) tds[idx].textContent = val;
		});
	}

	var TOOLS = {
		/* (1) 초단시간·단시간 아르바이트 표준 근로계약서 */
		short_parttime: function () {
			var wage = num('wage') || 11000;
			var dailyH = num('dailyh') || 4;
			var weekDays = num('weekdays') || 3;
			var monthsPlan = num('months') || 6;
			var taxOption = $('taxopt') || '4대보험 원칙 적용 (산재·고용 등)';
			var startD = blank($('startdate'), '2027-01-05');
			var payDay = num('payday') || 10;

			var weekH = +(dailyH * weekDays).toFixed(1);
			var isUnder15 = weekH < 15;
			var holHoursWeek = isUnder15 ? 0 : +(Math.min(weekH, 40) / 40 * 8).toFixed(2);
			var weeksPerMonth = 365 / 7 / 12; // 4.3452
			var monthlyBase = Math.round(wage * Math.min(weekH, 40) * weeksPerMonth);
			var monthlyHol = Math.round(wage * holHoursWeek * weeksPerMonth);
			var grossMonth = monthlyBase + monthlyHol;
			var minWageWarn = wage < 10700
				? '법정 최저임금 미달 경고: 2027년 최저임금(시급 10,700원 · 고용노동부고시 제2026-60호) 이상으로 시급을 수정해야 합니다!'
				: '2027년 최저임금(시급 10,700원) 준수 확인 완료';

			var insJudge = isUnder15
				? ('초단시간(주 ' + weekH + '시간 < 15시간): 주휴수당·연차·퇴직금 적용 제외 / 산재보험 필수 가입 / 고용보험은 ' + (monthsPlan >= 3 ? '3개월 이상 계속근로로 가입 대상(근로자 0.9%)' : '3개월 미만 일시근로 시 제외(3개월 이상 시 가입)'))
				: ('단시간·통상(주 ' + weekH + '시간 ≥ 15시간): 개근 시 주휴수당(주 ' + holHoursWeek + '시간분) 발생 · 4대보험(국민·건강·고용·산재) 가입 · 1년 이상 시 퇴직금 대상');

			var dedEst = 0;
			if (taxOption.indexOf('일용') >= 0) {
				dedEst = Math.round(grossMonth * 0.009);
			} else if (isUnder15) {
				dedEst = monthsPlan >= 3 ? Math.round(grossMonth * 0.009) : 0;
			} else {
				dedEst = Math.round(grossMonth * 0.094);
			}

			updateTopSummary([
				'주 ' + weekH + '시간 (' + (isUnder15 ? '15시간 미만 초단시간' : '15시간 이상 주휴 대상') + ')',
				'월 예상 세전 ' + won(grossMonth) + ' (기본 ' + won(monthlyBase) + ' + 주휴 ' + won(monthlyHol) + ')',
				minWageWarn
			]);

			return [
				docHeader((isUnder15 ? '초단시간(주 15시간 미만) ' : '단시간 ') + '표준 근로계약서', minWageWarn),
				makeTable([
					['사업주 (갑)', blank($('boss'), '○○카페 대표 김사업'), '근로자 (을)', blank($('worker'), '이알바')],
					['근로 개시일 / 예정기간', startD + ' (' + monthsPlan + '개월 예정)', '근무 장소·담당 업무', blank($('duty'), '매장 내 음료 제조 및 홀 응대')],
					['소정근로시간', '1일 ' + dailyH + '시간 × 주 ' + weekDays + '일 = 주 ' + weekH + '시간', '휴게시간 기준', dailyH >= 8 ? '1일 60분 이상(근로시간 중 부여)' : (dailyH >= 4 ? '1일 30분 이상(4시간당 30분 의무)' : '4시간 미만 해당 없음')],
					['시간급 임금', won(wage) + ' / 시간', '주휴수당 판정', isUnder15 ? '주 15시간 미만 적용 제외 (0원)' : ('개근 시 주 ' + holHoursWeek + '시간분 (월 약 ' + won(monthlyHol) + ')')],
					['월 환산 세전 / 예상실수령', won(grossMonth) + ' / 약 ' + won(grossMonth - dedEst), '임금 지급일', '매월 ' + payDay + '일 근로자 본인 계좌 이체']
				]),
				makeTable([['주휴·4대보험·퇴직금 법정 판정', insJudge]]),
				clauseList([
					'제1조(근로조건 서면 교부) 사업주는 근로기준법 제17조에 따라 임금의 구성항목·계산방법·지급방법, 소정근로시간, 휴일·연차유급휴가에 관한 사항을 명시한 본 계약서 1부를 근로자에게 즉시 교부한다(미교부 시 500만 원 이하 벌금·과태료).',
					'제2조(초단시간·단시간 특칙) 4주 평균 1주 소정근로시간이 15시간 미만인 경우 근로기준법 제18조 제3항에 따라 유급 주휴일(제55조) 및 연차유급휴가(제60조), 퇴직급여가 적용되지 아니하며, 실제 연장·야간근로 발생 시 법정 가산 기준을 준수한다.',
					'제3조(임금명세서 교부) 사업주는 매월 임금 지급과 동시에 기본급·주휴수당·공제내역이 적힌 임금명세서를 서면 또는 전자문서로 교부한다.'
				]),
				signBox('사업주 (갑)', $('boss'), '근로자 (을) · 계약서 1부 수령 확인', $('worker'), startD)
			];
		},

		/* (2) 프리랜서·1인사업자 비밀유지계약서(NDA) & 외주 산출물 검수확인서 */
		nda_acceptance: function () {
			var docMode = $('docmode') || '통합본 (상호 비밀유지계약서 NDA + 외주 산출물 검수확인서)';
			var ndaDir = $('ndadir') || '쌍방 상호 비밀유지 (갑·을 모두 보호)';
			var keepYears = num('keepyears') || 2;
			var penaltyAmt = num('penalty') || 30000000;
			var projName = blank($('proj'), '신규 앱 UI/UX 리뉴얼 및 운영 데이터 연동');
			var delivItems = blank($('deliv'), '최종 피그마 디자인 시스템 1식, 퍼블리싱 소스코드 1식');
			var balFee = num('balfee') || 2100000;
			var payDue = blank($('paydue'), '2027-01-12');
			var signD = blank($('signdate'), '2027-01-05');

			updateTopSummary([
				docMode.split(' ')[0] + ' · ' + ndaDir.split(' ')[0],
				'비밀유지 ' + keepYears + '년 · 위반 손해배상 기준 ' + won(penaltyAmt),
				'검수 승인 완료 → 잔금 ' + won(balFee) + ' (' + payDue + ' 지급 확정)'
			]);

			var nodes = [
				docHeader(docMode, '대상 프로젝트: ' + projName),
				makeTable([
					['발주자·정보제공자 (갑)', blank($('party_a'), '(주)발주컴퍼니'), '수행자·정보수령자 (을)', blank($('party_b'), '홍길동 스튜디오')],
					['비밀유지 보호 방식', ndaDir, '종료 후 비밀유지 기간', '계약 종료일로부터 ' + keepYears + '년간 존속'],
					['검수 완료 인도 산출물', delivItems, '검수 합격 후 확정 잔금', won(balFee) + ' (지급기한: ' + payDue + ')']
				])
			];
			if (docMode.indexOf('NDA') >= 0 || docMode.indexOf('비밀') >= 0) {
				nodes.push(clauseList([
					'제1조(영업비밀의 정의 및 비밀관리성) 본 계약상 비밀정보란 부정경쟁방지 및 영업비밀보호에 관한 법률 제2조 제2호에 따른 기술·고객·단가·소스코드·기획 문서 등 일체의 비공개 정보를 말하며, 서면·구두·메신저 제공 자료를 포함한다.',
					'제2조(목적 외 사용 금지 및 파기) 수령 당사자는 본 프로젝트 수행 목적 외에 비밀정보를 복제·누설·제3자 제공하거나 자체 경쟁 서비스에 유용할 수 없으며, 프로젝트 종료 또는 반환 요청 시 7일 이내 일체 사본을 영구 삭제·폐기한다.',
					'제3조(위반 시 책임) 비밀유지 의무 위반으로 상대방에게 손해를 입힌 당사자는 위약벌(또는 손해배상 예정액) ' + won(penaltyAmt) + '을 배상하며, 실손해가 이를 초과할 경우 별도 배상을 청구할 수 있다.'
				]));
			}
			if (docMode.indexOf('검수') >= 0 || docMode.indexOf('통합') >= 0) {
				nodes.push(makeTable([
					['검수 판정 결과', '최종 합격 (약정 과업 범위 100% 이행 및 기능·외관 이상 없음 확인)'],
					['대금 확정 및 사후 면책', '본 검수확인서 서명과 동시에 을의 납품 의무가 완결되어 잔금 ' + won(balFee) + ' 지급청구권이 확정되며, 이후 갑의 신규 기획 변경·추가 요청은 별도 유상 유지보수 계약으로 진행한다.']
				], ['산출물 검수확인 항목', '법적 확정 효력']));
			}
			nodes.push(signBox('발주자 (갑) 확인', $('party_a'), '수행자 (을) 확인', $('party_b'), signD));
			return nodes;
		},

		/* (3) 전월세 부동산 중개보수(복비) 영수증·계약 특약 체크리스트 & 가계약금 반환 약정서 */
		realestate_broker: function () {
			var propCat = $('propcat') || '주택 임대차 (아파트·빌라·다가구 전월세)';
			var docSub = $('docsub') || '중개보수 정산 영수증 + 전세사기 방어 특약 + 가계약금 반환 약정';
			var deposit = num('deposit') || 200000000;
			var monthly = num('monthly') || 0;
			var agreedRate = num('agreedrate'); // 0 이면 상한요율 자동 적용
			var taxType = $('brokertax') || '일반과세 중개사무소 (부가세 10% 별도)';
			var preDeposit = num('predep') || 3000000;
			var contractPlanD = blank($('plandate'), '2027-01-10');

			// 환산보증금 계산 (주택/오피스텔 공통: 보증금 + 월세×100, 단 5천만 미만 시 ×70 소액 특례)
			var conv100 = deposit + monthly * 100;
			var convAmt = conv100 < 50000000 ? (deposit + monthly * 70) : conv100;

			var maxRate = 0.3, capLimit = 0;
			if (propCat.indexOf('주거용 오피스텔') >= 0) {
				maxRate = 0.4; capLimit = 0;
			} else if (propCat.indexOf('상가') >= 0) {
				maxRate = 0.9; capLimit = 0;
			} else {
				// 주택 임대차 별표 1
				if (convAmt < 50000000) { maxRate = 0.5; capLimit = 200000; }
				else if (convAmt < 100000000) { maxRate = 0.4; capLimit = 300000; }
				else if (convAmt < 600000000) { maxRate = 0.3; capLimit = 0; }
				else if (convAmt < 1200000000) { maxRate = 0.4; capLimit = 0; }
				else if (convAmt < 1500000000) { maxRate = 0.5; capLimit = 0; }
				else { maxRate = 0.6; capLimit = 0; }
			}

			var useRate = (agreedRate > 0 && agreedRate <= maxRate) ? agreedRate : maxRate;
			var rawFee = Math.round(convAmt * (useRate / 100));
			var cappedFee = (capLimit > 0 && rawFee > capLimit) ? capLimit : rawFee;
			var vat = taxType.indexOf('일반과세') >= 0 ? Math.round(cappedFee * 0.1) : 0;
			var totalBrokerFee = cappedFee + vat;
			var overWarn = (agreedRate > maxRate)
				? '법정 상한 초과 경보: 입력 요율(' + agreedRate + '%)이 법정 상한(' + maxRate + '%)을 초과하여 법정 상한 기준으로 자동 감액했습니다(초과 수수 약정 무효).'
				: ('법정 상한요율 ' + maxRate + '%' + (capLimit ? ' (한도액 ' + won(capLimit) + ')' : '') + ' 이내 적법 산출');

			updateTopSummary([
				'환산 거래금액 ' + won(convAmt) + (conv100 < 50000000 && monthly > 0 ? ' (×70 소액특례)' : ''),
				'중개보수 ' + won(cappedFee) + ' + 부가세 ' + won(vat) + ' = 총 ' + won(totalBrokerFee),
				overWarn
			]);

			return [
				docHeader(docSub, '대상 부동산: ' + blank($('addr'), '서울특별시 ○○구 ○○로 00, 000동 000호') + ' (' + propCat.split(' ')[0] + ')'),
				makeTable([
					['보증금 / 월세', won(deposit) + ' / ' + won(monthly), '환산 거래금액', won(convAmt)],
					['법정 상한요율 / 적용요율', maxRate + '% / ' + useRate + '%', '법정 한도액 적용', capLimit ? ('최대 ' + won(capLimit) + ' 상한 적용') : '한도액 없음(요율 산출액)'],
					['중개보수 공급가 / 부가세', won(cappedFee) + ' / ' + won(vat), '최종 영수·지급 합계', won(totalBrokerFee) + ' (현금영수증 30% 공제 대상)'],
					['가계약금(임시예치금)', won(preDeposit), '본계약 체결 예정기한', contractPlanD]
				]),
				checkGrid([
					['익일 권리유지 필수 특약', '임대인은 잔금 지급일 익일(전입신고 확정일자 효력 발생 시)까지 근저당 등 일체의 신규 담보권을 설정하지 않으며 위반 시 계약을 즉시 해제하고 보증금 전액을 반환한다.'],
					['보증보험 반려 시 해제 특약', '임대인·목적물 하자로 전세보증금 반환보증(HUG·HF·SGI) 가입 또는 전세대출 승인이 거절될 경우 본 계약은 무효로 하고 임대인은 수령한 계약금 전액을 즉시 무이자 반환한다.'],
					['가계약금 조건부 반환 약정', '주요 계약 조건(보증금·특약·입주일·권리상태) 합의가 불성립하여 ' + contractPlanD + '까지 본계약서가 작성되지 않을 경우 수령한 가계약금 ' + won(preDeposit) + '은 위약금 없이 즉시 전액 반환한다.']
				]),
				signBox('공인중개사 / 임대인 측 확인', $('broker'), '의뢰인(임차인) 확인', $('tenant'), contractPlanD)
			];
		},

		/* (4) 사직서·권고사직 확인서·실업급여 이직확인서 발급요청서 통합 즉시 PDF */
		exit_ei_docs: function () {
			var docType = $('exitdoc') || '비자발적 권고사직 확인서 + 이직확인서 발급요청서 (실업급여용)';
			var reasonCat = $('reason') || '경영상 필요 및 인원 감축에 의한 회사 권고사직 (코드 23 계열)';
			var joinD = day($('joindate')) || day('2025-02-01');
			var lastD = day($('lastdate')) || day('2027-01-15');
			var reqD = day($('reqdate')) || day('2027-01-16');

			var workDays = Math.max(1, diffDays(joinD, lastD) + 1);
			var estInsDays = Math.round(workDays * 6 / 7); // 주 5~6일 유급일수(주휴 포함 주6일 인정) 근사
			var eiDeadline = fmtDate(addDays(reqD, 10));
			var isVoluntary = docType.indexOf('자발적') >= 0 || reasonCat.indexOf('자발적') >= 0;
			var eiJudge = isVoluntary
				? '주의: 단순 개인 사정("일신상의 사유") 자발적 사직서를 제출하면 원칙적으로 실업급여(구직급여) 수급이 제한됩니다! 회사 권유로 퇴사하는 경우 반드시 [권고사직 확인서]로 작성하세요.'
				: ('실업급여 적격 사유(' + reasonCat.split(' ')[0] + ') + 추정 피보험단위기간 약 ' + estInsDays + '일(기준 180일 ' + (estInsDays >= 180 ? '충족 추정' : '미달 시 이전 직장 합산 확인') + ') · 이직확인서 법정 발급기한: ' + eiDeadline);

			updateTopSummary([
				isVoluntary ? '자발적 퇴사 (실업급여 원칙 제외 주의!)' : '비자발적 퇴사 (실업급여 수급 검토 대상)',
				'근속 ' + workDays + '일 (추정 유급 피보험단위기간 약 ' + estInsDays + '일 / 180일 기준)',
				'이직확인서 법정 제출기한: 요청일로부터 10일 이내 (' + eiDeadline + ')'
			]);

			return [
				docHeader(docType, '고용보험법 제42조 제3항(이직확인서 10일 이내 발급 의무) 근거 서식'),
				makeTable([
					['근로자 성명 / 부서·직위', blank($('emp'), '홍길동') + ' / ' + blank($('dept'), '운영팀 대리'), '사업장명 / 대표자', blank($('comp'), '(주)예시기업 대표 김대표')],
					['입사일 ~ 최종 근무일', fmtDate(joinD) + ' ~ ' + fmtDate(lastD), '이직일 (퇴직 다음 날)', fmtDate(addDays(lastD, 1))],
					['실제 퇴직·이직 사유', reasonCat, '이직확인서 법정 처리기한', eiDeadline + ' 이내 (고용24·근로복지공단 전송)']
				]),
				makeTable([['실업급여 수급권 보호 판정', eiJudge]]),
				clauseList(isVoluntary ? [
					'본인은 위 최종 근무일(' + fmtDate(lastD) + ')을 끝으로 사직하고자 본 사직서를 제출하며, 퇴직 전까지 담당 업무 인수인계 및 회사 자산 반납을 성실히 완료합니다.',
					'퇴직에 따른 잔여 급여·미사용 연차수당·퇴직급여는 근로기준법 제36조에 따라 퇴직일로부터 14일 이내 본인 급여(및 IRP) 계좌로 정산 지급을 요청합니다.'
				] : [
					'확인 사항: 위 근로자의 퇴직은 근로자 본인의 자발적 의사(일신상의 사유)가 아니라 회사의 [' + reasonCat + '] 사정에 따른 권유를 수용하여 성립한 이직임을 상호 확인합니다(사직서에 허위로 "일신상의 사유" 기재를 강요하지 아니함).',
					'이직확인서 발급 공식 요청: 근로자는 고용보험법 제42조 제3항 및 시행규칙 제82조의2에 의거하여 피보험자 이직확인서의 발급·제출을 서면 요청하오니, 요청일(' + fmtDate(reqD) + ')로부터 법정 기한인 10일 이내(' + eiDeadline + ')에 사실과 일치하는 이직 코드로 처리해 주시기 바랍니다(미이행·허위 기재 시 과태료 대상).'
				]),
				signBox('사업장 대표(인사담당) 확인', $('comp'), '신청·제출 근로자', $('emp'), fmtDate(reqD))
			];
		},

		/* (5) 헬스장·PT·필라테스·학원 중도해지 위약금 계산 & 환불요청 내용증명 */
		refund_dispute: function () {
			var bizType = $('biztype') || '헬스장·피트니스 기간권 (체육시설업 10% 위약금)';
			var paidAmt = num('paid') || 720000;
			var origUnitTotal = num('orig') || 720000; // 업체가 주장하는 정상가 기준 비교용
			var totalUnits = Math.max(1, num('totalu') || 180); // 총 계약일수 또는 총 횟수(학원은 해당월 총 교습시간/일수)
			var usedUnits = Math.min(totalUnits, num('usedu') || 30);
			var futureMonthsPaid = num('futurem') || 0; // 학원 다개월 결제 중 아직 개시 전인 잔여 월 수강료
			var giftCost = num('gift') || 0; // 사은품·운동복 미개봉 반납 외 사용분 실비

			var legalRefund = 0, usedCharge = 0, penalty = 0, ruleText = '';
			var isAcademy = bizType.indexOf('학원') >= 0;

			if (isAcademy) {
				// 학원법 시행령 제18조 별표 4: 위약금 10% 공제 불가!
				var curMonthPaid = Math.max(0, paidAmt - futureMonthsPaid);
				var ratio = usedUnits / totalUnits;
				if (usedUnits === 0) {
					legalRefund = paidAmt;
					ruleText = '학원법 시행령 [별표 4]: 교습 시작 전 해지 시 위약금 없이 납부 수강료 100% 전액 반환 의무';
				} else if (ratio < (1 / 3)) {
					legalRefund = Math.round(curMonthPaid * (2 / 3)) + futureMonthsPaid;
					usedCharge = paidAmt - legalRefund;
					ruleText = '학원법 시행령 [별표 4]: 당해 월 총 교습시간 1/3 경과 전(' + pct(ratio * 100, 1) + ') → 당해 월 수강료의 2/3 + 미개시 잔여월 전액(' + won(futureMonthsPaid) + ') 반환';
				} else if (ratio < 0.5) {
					legalRefund = Math.round(curMonthPaid * 0.5) + futureMonthsPaid;
					usedCharge = paidAmt - legalRefund;
					ruleText = '학원법 시행령 [별표 4]: 당해 월 총 교습시간 1/2 경과 전(' + pct(ratio * 100, 1) + ') → 당해 월 수강료의 1/2 + 미개시 잔여월 전액(' + won(futureMonthsPaid) + ') 반환';
				} else {
					legalRefund = futureMonthsPaid;
					usedCharge = curMonthPaid;
					ruleText = '학원법 시행령 [별표 4]: 당해 월 교습시간 1/2 경과 후(' + pct(ratio * 100, 1) + ') 당해 월분은 반환 의무 없으나, 미개시 잔여월 수강료(' + won(futureMonthsPaid) + ')는 100% 전액 반환 대상';
				}
			} else {
				// 체육시설업 (헬스·PT·필라테스): 공정위 소비자분쟁해결기준 — 총 계약금액의 10% 위약금 + 실제 이용일수/횟수 정산
				penalty = Math.round(paidAmt * 0.10);
				if (usedUnits === 0) {
					usedCharge = 0;
					legalRefund = Math.max(0, paidAmt - penalty - giftCost);
					ruleText = '공정위 소비자분쟁해결기준(체육시설업): 개시일 이전 해지 시 총 결제금액의 10% 위약금만 공제 후 90% 환급';
				} else {
					// 약정 결제단가 비례 정산 (공정위·방판법 표준)
					usedCharge = Math.round(paidAmt * (usedUnits / totalUnits));
					legalRefund = Math.max(0, paidAmt - usedCharge - penalty - giftCost);
					ruleText = '방문판매법 제31조(계속거래 해지) & 공정위 기준: 실결제액(' + won(paidAmt) + ') - 기이용분(' + usedUnits + '/' + totalUnits + ', ' + won(usedCharge) + ') - 위약금 10%(' + won(penalty) + ') 공제 환급';
				}
			}
			var unfairTrapRefund = Math.max(0, paidAmt - Math.round(origUnitTotal * (usedUnits / totalUnits)) - penalty - giftCost);

			updateTopSummary([
				isAcademy ? '학원법 법정 반환기준 (10% 위약금 금지!)' : ('계속거래 위약금 10%(' + won(penalty) + ') 상한 적용'),
				'기이용 차감 ' + won(usedCharge) + (giftCost ? ' · 사은품실비 ' + won(giftCost) : ''),
				'청구 가능 정당 환불액: ' + won(legalRefund)
			]);

			return [
				docHeader('계속거래·수강계약 중도해지 정산서 및 환불요청 통지서(내용증명)', '해지 통보일(' + blank($('noticedate'), '2027-01-02') + ') 기준 잔여기간 진행 즉시 정지 요청'),
				makeTable([
					['수신 (사업자·학원장)', blank($('center'), '○○피트니스·필라테스 대표'), '발신 (소비자·회원)', blank($('member'), '홍길동')],
					['계약 업종 / 결제 총액', bizType.split(' ')[0] + ' / ' + won(paidAmt), '전체 기간(횟수) 중 이용량', usedUnits + ' / ' + totalUnits + ' (' + pct(usedUnits / totalUnits * 100, 1) + ' 경과)'],
					['기이용분 정산 차감액', '- ' + won(usedCharge), isAcademy ? '미개시 잔여월 전액환급분' : '법정 위약금 (총액 10%)', isAcademy ? ('+ ' + won(futureMonthsPaid)) : ('- ' + won(penalty))],
					['최종 환불 청구 금액', won(legalRefund), '환불 입금 계좌 (카드취소 외)', blank($('acct'), '결제 신용카드 부분취소 또는 본인 계좌')]
				]),
				makeTable([
					['적용 법령·고시 근거', ruleText],
					['불공정 약관 방어 메모', origUnitTotal > paidAmt ? ('업체가 부풀린 1회/1개월 정상가(' + won(origUnitTotal) + ' 기준 환불 ' + won(unfairTrapRefund) + ')를 강요하며 "이벤트 특가 환불 불가·카드수수료 추가 공제"를 주장하는 것은 방문판매법 제31조·제32조 및 약관규제법 위반 소지가 큽니다.') : '"특가 이벤트 환불 불가" 서명 각서 및 위약금 외 카드수수료 이중 공제는 방문판매법상 소비자에게 불리한 약정으로 효력이 부인됩니다.']
				]),
				clauseList([
					'본인은 금일(' + blank($('noticedate'), '2027-01-02') + ')부로 위 이용계약을 정식 해지 통지하오니 오늘부터 잔여 일수 차감을 즉시 중단해 주시기 바랍니다.',
					'본 통지 도달일로부터 3영업일(최대 7일) 이내에 정당 환불금 ' + won(legalRefund) + '을 환급(또는 카드 부분취소)해 주시기 바라며, 지연·거부 시 1372 소비자상담센터·한국소비자원 피해구제' + (isAcademy ? ' 및 관할 교육지원청 지도점검 민원' : ' 및 신용카드 할부항변권(20만 원·3개월 이상 할부 시)') + ' 절차를 진행할 예정입니다.'
				]),
				signBox('발신인 (해지 신청 회원)', $('member'), '수령·접수 확인 (업체 담당자)', $('center'), blank($('noticedate'), '2027-01-02'))
			];
		},

		/* (6) 소규모 법인·개인사업자 회의의사록·출장여비 정산서 & 법인카드 지출증빙서 */
		corp_admin_pack: function () {
			var docTab = $('admindoc') || '국내·해외 출장여비 실비·일비 정산서';
			var docDate = blank($('docdate'), '2027-01-02');
			var compName = blank($('comp'), '(주)예시코퍼레이션');
			var writer = blank($('writer'), '경영기획팀 과장 홍길동');
			var titleTopic = blank($('topic'), '2027년 1분기 신규 거래처 기술 미팅 및 현장 실사');
			var expCat = $('expcat') || '일반 업무경비 (출장·교통·회의식대)';
			var raw = lines('rows').filter(function (r) { return r[0]; });
			if (!raw.length) {
				raw = [
					['KTX 왕복 교통비', '서울↔부산 영수증 첨부', '119600'],
					['비즈니스 숙박비(1박)', '법인카드 매출전표', '110000'],
					['사규 출장 일비·식대(2일)', '여비지급규정 비과세 한도 내', '80000']
				];
			}

			var totalAmt = 0, overWarnList = [];
			var tableRows = raw.map(function (r, i) {
				var amt = toNum(r[2]);
				totalAmt += amt;
				if (expCat.indexOf('기업업무추진비') >= 0 && amt > 30000 && (r[1] || '').indexOf('간이') >= 0) {
					overWarnList.push(r[0] + '(' + won(amt) + ')');
				}
				return [String(i + 1), r[0] || '항목', r[1] || '-', amt ? won(amt) : '의결/기록 완료'];
			});

			var taxCheck = overWarnList.length
				? ('주의: 기업업무추진비(접대비) 건당 3만 원 초과 간이영수증 [' + overWarnList.join(', ') + ']은 전액 손금불산입(비용 부인)됩니다! 반드시 법인카드·세금계산서·현금영수증으로 결제하세요.')
				: (expCat.indexOf('기업업무추진비') >= 0
					? '기업업무추진비 적격증빙 기준(건당 3만 원·경조사 20만 원 초과 시 법인카드 등 필수 + 거래처·참석자 업무관련성 기재) 점검 완료'
					: '출장여비 비과세 기준: 사규(여비지급규정)에 따라 실제 소요 교통·숙박 증빙과 사회통념상 타당한 일비를 정산하면 근로소득 비과세 및 법인 손금으로 인정됩니다.');

			updateTopSummary([
				docTab,
				'집행·결의 합계금액: ' + won(totalAmt) + ' (' + tableRows.length + '건)',
				overWarnList.length ? '경보: 3만 원 초과 간이영수증 손금불산입 위험!' : '세무 적격증빙·사규 비과세 요건 적합'
			]);

			return [
				docHeader(compName + ' — ' + docTab, '문서일자: ' + docDate + ' · 분류: ' + expCat),
				makeTable([
					['안건·출장·지출 목적', titleTopic, '기안자 / 참석자', writer + (blank($('attendees'), '') !== '________________' ? ' 외 (' + $('attendees') + ')' : '')]
				]),
				makeTable(tableRows, ['No', '세부 항목 / 의결 안건', '증빙 종류 / 결의 내용', '금액 / 판정']),
				makeTable([
					['합계 정산·집행 금액', won(totalAmt)],
					['세무·감사 증빙 판정', taxCheck]
				]),
				signBox('기안·정산 신청자', writer, '검토·승인 결재권자 (대표이사)', compName, docDate)
			];
		},

		/* (7) 실손의료보험 1·2·3·4세대 갱신 보험료 vs 4세대 전환 손익·자기부담금 비교 매칭기 */
		silson_matcher: function () {
			var curGen = $('curgen') || '1세대 구실손 (2009.9 이전 · 자기부담 거의 없음)';
			var curMonthly = num('curprem') || 145000;
			var gen4Monthly = num('gen4prem') || 38000;
			var gen4NonCovShare = 0.55; // 4세대 월보험료 중 비급여 특약 비중 약 55%
			var coveredBill = num('covbill') || 600000; // 연간 급여 본인부담 의료비
			var nonCovBill = num('noncovbill') || 1300000; // 연간 비급여(도수·주사·MRI 등) 의료비
			var exemptSpecial = $('special') === '암·희귀난치 산정특례 또는 장기요양 1·2등급 (할증 제외)';

			// 세대별 병원비 자기부담액 근사
			var curOutPocket = 0;
			if (curGen.indexOf('1세대') >= 0) {
				curOutPocket = Math.min(coveredBill + nonCovBill, 50000); // 통원 건당 5천원 내외 소액 공제
			} else if (curGen.indexOf('2세대') >= 0) {
				curOutPocket = Math.round((coveredBill + nonCovBill) * 0.15);
			} else {
				// 3세대: 급여 10~20%(평균 15%), 비급여 20~30%(평균 25%)
				curOutPocket = Math.round(coveredBill * 0.15 + nonCovBill * 0.25);
			}

			// 4세대 병원비 자기부담금 (급여 20%, 비급여 30%) 및 수령 비급여 보험금
			var gen4OutPocket = Math.round(coveredBill * 0.20 + nonCovBill * 0.30);
			var gen4NonCovClaimed = Math.max(0, nonCovBill - Math.round(nonCovBill * 0.30));

			// 차년도 4세대 비급여 차등제 등급 판정 (수령한 비급여 보험금 기준!)
			var surchargeMult = 1.0, gradeLabel = '2등급 (유지 · 비급여 수령 100만 원 미만)';
			if (exemptSpecial) {
				surchargeMult = 1.0;
				gradeLabel = '할증 제외 특례 (산정특례 질환·장기요양 1·2등급)';
			} else if (gen4NonCovClaimed === 0) {
				surchargeMult = 0.95;
				gradeLabel = '1등급 (약 5% 할인 · 비급여 무청구)';
			} else if (gen4NonCovClaimed < 1000000) {
				surchargeMult = 1.0;
				gradeLabel = '2등급 (할증 없음 · 비급여 수령 ' + won(gen4NonCovClaimed) + ')';
			} else if (gen4NonCovClaimed < 1500000) {
				surchargeMult = 2.0;
				gradeLabel = '3등급 (비급여 보험료 +100% 2배 할증 · 수령 ' + won(gen4NonCovClaimed) + ')';
			} else if (gen4NonCovClaimed < 3000000) {
				surchargeMult = 3.0;
				gradeLabel = '4등급 (비급여 보험료 +200% 3배 할증 · 수령 ' + won(gen4NonCovClaimed) + ')';
			} else {
				surchargeMult = 4.0;
				gradeLabel = '5등급 (비급여 보험료 +300% 4배 할증 · 수령 ' + won(gen4NonCovClaimed) + ')';
			}

			var nextYrGen4Monthly = Math.round(gen4Monthly * (1 - gen4NonCovShare) + (gen4Monthly * gen4NonCovShare) * surchargeMult);
			var curYrTotal = curMonthly * 12 + curOutPocket;
			var gen4Yr1Total = gen4Monthly * 12 + gen4OutPocket;
			var gen4Yr2Total = nextYrGen4Monthly * 12 + gen4OutPocket;

			var diffYr2 = curYrTotal - gen4Yr2Total;
			var verdict = diffYr2 > 150000
				? ('4세대 전환 시 차년도 할증 반영 후에도 연 ' + won(diffYr2) + ' 절감 우위 (병원 이용 대비 기존 보험료 과다 구간)')
				: (diffYr2 >= 0
					? ('연간 차이 ' + won(diffYr2) + ' 수준으로 근소함 — 한 번 전환하면 구실손 재복귀가 불가하므로 비급여 치료 예정이 있다면 유지 신중 검토')
					: ('주의: 기존 ' + curGen.split(' ')[0] + ' 유지가 차년도 기준 연 ' + won(-diffYr2) + ' 더 유리! (비급여 청구 할증 및 자기부담금 30% 상승 때문)'));

			updateTopSummary([
				'1년차 총지출(보험료+본인부담): 기존 ' + won(curYrTotal) + ' vs 4세대 ' + won(gen4Yr1Total),
				'4세대 차년도 등급: ' + gradeLabel.split(' · ')[0] + ' (예상 월 ' + won(nextYrGen4Monthly) + ')',
				diffYr2 > 150000 ? ('4세대 전환 연 ' + won(diffYr2) + ' 유리') : ('기존 실손 유지 권장 또는 신중 검토 (' + (diffYr2 < 0 ? '유지가 연 ' + won(-diffYr2) + ' 유리' : '차이 근소') + ')')
			]);

			return [
				docHeader('실손의료보험 기존 세대 유지 vs 4세대 전환 연간 총지출(보험료+자기부담금) 비교', '연간 의료비 가정: 급여 ' + won(coveredBill) + ' + 비급여 ' + won(nonCovBill)),
				makeTable([
					['기존 ' + curGen.split(' ')[0] + ' 유지', won(curMonthly * 12), won(curOutPocket), won(curYrTotal), '비급여 많이 써도 개인 차등 할증 없음'],
					['4세대 전환 (1년차 기본)', won(gen4Monthly * 12), won(gen4OutPocket), won(gen4Yr1Total), '급여 20% · 비급여 30% 자기부담'],
					['4세대 전환 (2년차 차등반영)', won(nextYrGen4Monthly * 12), won(gen4OutPocket), won(gen4Yr2Total), gradeLabel]
				], ['시나리오', '연간 납입 보험료', '병원비 본인부담금', '연간 실질 총지출', '비급여 차등제 영향']),
				makeTable([
					['최종 전환 의사결정 판정', verdict],
					['비가역성 경고', '계약전환 후 청약철회·전환취소 가능 기간(무사고 6개월 이내 등 약관 요건)이 지나면 다시는 1·2·3세대 구실손으로 돌아갈 수 없습니다.']
				])
			];
		},

		/* (8) 운전자보험 핵심 특약 중복가입 점검 & 적정 보장 매칭기 */
		driver_ins: function () {
			var policyCount = Math.max(1, num('pcount') || 2);
			var totalMonthly = num('monthly') || 42000;
			var savingPortion = num('saving') || 18000; // 만기환급 적립보험료
			var settleLimit = num('settle') || 10000; // 만원 단위 -> 1억=10000만원? 원 단위로 통일하자: 억/천만원 select!
			var lawyerPolice = $('police') || '미포함 (구속·기소 시에만 보장 구약관)';
			var fineZone = $('fine') || '대인 2,000만 원 (스쿨존 3,000만 미달 구약관)';

			var pureStandard = 13500; // 순수보장형 적정 표준 월 보험료(1건 기준)
			var dupWasteMonthly = policyCount > 1 ? Math.round((totalMonthly - savingPortion) * ((policyCount - 1) / policyCount)) : 0;
			var totalReducible = Math.max(0, totalMonthly - pureStandard);
			var threeYrSave = totalReducible * 36;

			var settleVal = num('settle_man') || 10000; // 만원 단위 (예: 10000 = 1억, 20000 = 2억)
			var gapNotes = [];
			if (policyCount > 1) gapNotes.push('중복가입 누수: 현재 ' + policyCount + '건 가입 중이나 형사합의금·변호사비·벌금은 실손 비례보상 담보여서 2배로 나오지 않습니다(1건으로 정리 권장).');
			if (lawyerPolice.indexOf('미포함') >= 0) gapNotes.push('보장 공백: 경찰조사(불송치·약식명령) 단계 변호사선임비용이 빠져 있어 초기 수사 방어에 취약합니다.');
			if (fineZone.indexOf('2,000') >= 0) gapNotes.push('스쿨존 한도 부족: 어린이보호구역 벌금 상향 기준(대인 최대 3,000만 원 + 대물 500만 원) 증액 배서 여부를 점검하세요.');
			if (settleVal < 20000) gapNotes.push('형사합의금 한도 점검: 사망·중상해·6주 미만 경상 스쿨존 대비 교통사고처리지원금 2억~2.5억 원(보험사 선지급 특약) 수준인지 확인하세요.');
			if (!gapNotes.length) gapNotes.push('핵심 3대 형사비용 한도와 경찰조사 단계 보장이 최신 기준에 부합합니다. 적립보험료 거품만 점검하세요.');

			updateTopSummary([
				policyCount > 1 ? ('경보: ' + policyCount + '건 중복가입 (실손 비례보상 낭비!)') : '단일 계약 유지 중 (중복 없음)',
				'현재 월 ' + won(totalMonthly) + ' (만기적립금 ' + won(savingPortion) + ' 포함)',
				'순수보장 1건 슬림화 시 3년간 약 ' + won(threeYrSave) + ' 절감 가능'
			]);

			return [
				docHeader('운전자보험 3대 핵심 특약 비례보상 중복진단 & 보험료 슬림화 결과', '가입 건수: ' + policyCount + '건 · 월 총납입액 ' + won(totalMonthly)),
				makeTable([
					['교통사고처리지원금(형사합의)', (settleVal / 10000).toFixed(1) + '억 원', '2억~2.5억 원 (피해자 직접 선지급 포함)', '실손 비례보상 (중복 무의미)'],
					['변호사선임비용', lawyerPolice, '3,000만~5,000만 원 (경찰조사·불송치 포함)', '실손 비례보상 (중복 무의미)'],
					['자동차사고 벌금(대인/스쿨존)', fineZone, '대인 2천(스쿨존 3천만) + 대물 500만 원', '실손 비례보상 (중복 무의미)'],
					['월 납입 보험료 구조', won(totalMonthly) + ' (적립 ' + won(savingPortion) + ')', '순수보장형 월 1.1만~1.5만 원대', '3년 약 ' + won(threeYrSave) + ' 절약 여력']
				], ['점검 담보', '내 현재 상태', '2027 권장 적정 기준', '중복보상 여부']),
				makeTable(gapNotes.map(function (g, idx) { return ['진단 ' + (idx + 1), g]; }))
			];
		},

		/* (9) OTT·음원·멤버십 월 구독료 다이어트 조합 매칭기 */
		sub_diet: function () {
			var curOtt = num('ott') || 31500; // 넷플+유튜브+디즈니 등 현재 개별 합계
			var curMusic = num('music') || 10900;
			var curShop = num('shop') || 12890; // 와우+네플 등
			var curAiCloud = num('aicloud') || 29000;
			var carrierBundleSave = num('carriersave') || 9500; // 통신사 구독팩/요금제 기본제공 절감액
			var cardCashback = num('cardsave') || 10000; // 구독 특화 카드/페이 할인액
			var rotateOttCount = num('rotate') || 1; // 격월 순환(동시해지)할 서브 OTT 월 요금 합계 (원 단위 입력)

			var rotateSave = num('rotatesave') || 13500;
			var curMonthly = curOtt + curMusic + curShop + curAiCloud;
			var afterMonthly = Math.max(0, curMonthly - carrierBundleSave - cardCashback - rotateSave);
			var monthSave = curMonthly - afterMonthly;
			var yearSave = monthSave * 12;
			var threeYrSave = monthSave * 36;

			updateTopSummary([
				'현재 월 구독 총액 ' + won(curMonthly) + ' (연간 ' + won(curMonthly * 12) + ')',
				'다이어트 후 월 ' + won(afterMonthly) + ' (매월 ' + won(monthSave) + ' 즉시 절감)',
				'1년 ' + won(yearSave) + ' · 3년 누적 ' + won(threeYrSave) + ' 고정지출 절약'
			]);

			return [
				docHeader('고정 구독료(OTT·음원·쇼핑·AI) 3단계 다이어트 비교표', '현재 연 ' + won(curMonthly * 12) + ' → 최적화 후 연 ' + won(afterMonthly * 12)),
				makeTable([
					['현재 개별 결제 합계', won(curMonthly), won(curMonthly * 12), won(curMonthly * 36), 'OTT ' + won(curOtt) + ' · 음원 ' + won(curMusic) + ' · 멤버십/AI ' + won(curShop + curAiCloud)],
					['1단계: 통신사·멤버십 번들 통합', won(Math.max(0, curMonthly - carrierBundleSave)), won(Math.max(0, curMonthly - carrierBundleSave) * 12), won(Math.max(0, curMonthly - carrierBundleSave) * 36), '중복 음원·유튜브/OTT 제휴팩 차감 (-' + won(carrierBundleSave) + '/월)'],
					['2단계: 순환 구독(안 보는 OTT 일시정지)', won(Math.max(0, curMonthly - carrierBundleSave - rotateSave)), won(Math.max(0, curMonthly - carrierBundleSave - rotateSave) * 12), won(Math.max(0, curMonthly - carrierBundleSave - rotateSave) * 36), '주력 1개 유지 + 서브 OTT 몰아보기 순환 (-' + won(rotateSave) + '/월)'],
					['3단계: 구독 할인카드·연간결제 최종본', won(afterMonthly), won(afterMonthly * 12), won(afterMonthly * 36), '카드 정기결제 할인 (-' + won(cardCashback) + '/월) 반영 최저가']
				], ['구독 최적화 단계', '월 부담액', '1년 누적', '3년 누적', '절감 내역']),
				checkGrid([
					['인앱결제 수수료 15~30% 제거', '아이폰·안드로이드 앱 내 결제 대신 PC·모바일 웹 브라우저 공식 홈페이지 직접 결제로 전환 시 동일 요금제 즉시 15~25% 절감'],
					['통신사 요금제 기본제공 중복 확인', '현재 고가 5G 요금제에 이미 포함된 OTT·음원 무료 혜택과 내 카드 자동결제가 이중 청구되고 있지 않은지 명세서 대조'],
					['무료체험 해지 알림 예약', '첫 달 무료 가입 즉시 스마트폰 캘린더에 결제일 2일 전 해지 알림 등록']
				])
			];
		},

		/* (10) 에어컨·세탁기·건조기·보일러 가전 분해청소·설치·이전 견적 비교 매칭기 */
		appliance_service: function () {
			var svcType = $('svctype') || '벽걸이·스탠드 2in1 에어컨 완전분해 세척';
			var pipeMeters = num('pipem') || 0; // 에어컨 이전설치 시 추가 배관 m
			var pipeUnit = num('pipeunit') || 18000;
			var angleVacuum = num('anglevac') || 0; // 앵글·타공·진공·냉매 예상 추가비
			var premiumAdd = num('premadd') || 30000; // 수입/일체형 세탁건조기·시스템 천장형 특수분해 할증

			var raw = lines('quotes').filter(function (r) { return toNum(r[1]); });
			if (!raw.length) {
				raw = [
					['제조사 공식 서비스센터', '210000', '추가할증포함', '정품부품·3개월A/S'],
					['전문 홈케어 플랫폼 A', '155000', '할증별도', '완전분해·배상보험가입'],
					['저가 전단 업체 B', '95000', '할증별도', '송풍팬미탈거·약제확인필요']
				];
			}
			var pipeExtra = Math.round(pipeMeters * pipeUnit) + angleVacuum;
			var list = raw.map(function (r) {
				var base = toNum(r[1]);
				var incExtra = (r[2] || '').indexOf('포함') >= 0;
				var add = incExtra ? 0 : (pipeExtra + premiumAdd);
				var total = base + add;
				return {
					name: r[0] || '업체',
					base: base,
					add: add,
					total: total,
					note: (incExtra ? '특수할증·부자재 포함' : '현장추가 +' + won(add) + ' 반영') + (r[3] ? ' · ' + r[3] : '')
				};
			}).sort(function (a, b) { return a.total - b.total; });

			updateTopSummary([
				svcType,
				'1위 실질 최저 총액: ' + list[0].name + ' (' + won(list[0].total) + ')',
				'현장 추가금(배관·특수모델 할증 ' + won(pipeExtra + premiumAdd) + ') 반영 비교 완료'
			]);

			return [
				docHeader(svcType + ' — 현장 추가금 포함 실질 총액 비교표', '추가 배관 ' + pipeMeters + 'm · 특수모델/부자재 예상가 ' + won(pipeExtra + premiumAdd) + ' 기준'),
				makeTable(list.map(function (x, i) {
					return [(i + 1) + '위', x.name, won(x.base), won(x.add), won(x.total), x.note];
				}), ['순위', '서비스 업체', '기본 공시가', '예상 현장추가금', '최종 예상결제액', '분해범위·보증']),
				checkGrid([
					['완전분해 범위 사전 확약', '에어컨은 필터·커버만 닦는 간이세척이 아니라 [드레인판·송풍팬(크로스플로우팬) 완전 탈거] 포함인지, 세탁기는 [세탁조(드럼통) 완전 인출]인지 예약 메시지로 확인'],
					['에어컨 이전설치 4대 단가표', '기본 설치비 무료 문구에 속지 말고 ① 배관 m당 단가, ② 인버터 필수 진공작업비 포함 여부, ③ 벽 타공·실외기 앵글비, ④ 냉매(가스) 보충 기준을 방문 전 확정'],
					['고장 배상책임보험 & 무상 A/S', '분해 조립 직후 누수·기판 에러코드 발생 시 1~3개월 무상 사후보증 및 영업배상책임보험 가입 업체인지 확인']
				])
			];
		},

		/* (11) 홈캠·도어락·CCTV·무인경비 월 이용료 vs 자가설치 3년 총비용 손익 매칭기 */
		home_security: function () {
			var place = $('place') || '소형 매장·사무실 (외부 출입구+실내 4채널 CCTV)';
			var camCount = Math.max(1, num('cams') || 4);
			var dispatchMonthly = num('dispmon') || 77000; // 출동 무인경비 월 요금
			var dispatchInstall = num('dispins') || 110000;
			var cloudMonthly = num('cloudmon') || 26000; // 통신사 클라우드 CCTV/홈캠 월 요금
			var diyUnitCost = num('diyunit') || 75000; // 자가설치 카메라+SD카드 대당 비용
			var diyNvrLabor = num('diynvr') || 180000; // 녹화기(NVR) 또는 스마트도어락·설치공임 1회 비용

			var tcoDispatch = dispatchMonthly * 36 + dispatchInstall;
			var tcoCloud = cloudMonthly * 36;
			var tcoDiy = camCount * diyUnitCost + diyNvrLabor;

			var list = [
				{ name: '자가설치 로컬 저장(SD카드·NVR · 월 0원)', y1: tcoDiy, y3: tcoDiy, note: '초기 1회 구매 후 고정비·약정 위약금 0원 (긴급출동 없음)' },
				{ name: '통신사·클라우드 지능형 홈캠/CCTV 구독', y1: cloudMonthly * 12, y3: tcoCloud, note: '본체 도난·파손 시에도 클라우드 영상 보존 · 3년 약정 주의' },
				{ name: '출동 무인경비 + CCTV 통합 약정', y1: dispatchMonthly * 12 + dispatchInstall, y3: tcoDispatch, note: '24시간 현장 출동·도난배상보험 포함 · 고가 재고 매장에 적합' }
			].sort(function (a, b) { return a.y3 - b.y3; });

			updateTopSummary([
				place.split(' ')[0] + ' · 카메라 ' + camCount + '대 3년(36개월) 총비용 비교',
				'1위 최저 TCO: ' + list[0].name.split('(')[0] + ' (' + won(list[0].y3) + ')',
				'출동경비(' + won(tcoDispatch) + ') 대비 3년간 최대 ' + won(Math.max(0, tcoDispatch - tcoDiy)) + ' 절감'
			]);

			return [
				docHeader(place + ' — 보안 방식별 1년·3년 총소유비용(TCO) 비교', '카메라 ' + camCount + '대 기준 (36개월 약정 주기)'),
				makeTable(list.map(function (x, i) {
					return [(i + 1) + '위', x.name, won(x.y1), won(x.y3), x.note];
				}), ['순위', '보안 구성 방식', '1년차 지출', '3년(36개월) 총비용', '핵심 차이 및 적합 대상']),
				checkGrid([
					['IP 홈캠 해킹 방어 필수 수칙', '출고 초기 관리자 비밀번호(admin/0000 등) 즉시 변경 + 앱 2단계 인증(OTP) 활성화 + 최신 펌웨어 자동업데이트 + 실내 사생활 공간 미사용 시 물리 렌즈 가림(프라이버시 셔터) 기능 확인'],
					['약정 만료 해지 통보 & 철거비', '무인경비 계약은 만료 1개월 전 해지 의사 미통보 시 자동 연장되는 약관이 있는지와 중도해지 철거비·면제설치비 반환 조건을 반드시 확인']
				])
			];
		},

		/* (12) 반려동물(강아지·고양이) 펫보험 자기부담금·보장비율별 적정 플랜 매칭기 */
		pet_insurance: function () {
			var petType = $('pettype') || '소형견 (말티즈·푸들·포메 — 슬개골·치과 빈발)';
			var clinicVisits = num('visits') || 6; // 연간 통원 횟수
			var avgVisitBill = num('visitbill') || 110000; // 1회 평균 통원 병원비
			var surgeryBill = num('surgbill') || 1800000; // 3년 내 예상 고액 수술비 1회(슬개골·치과 발치 등, 없으면 0)
			var p70Mon = num('p70mon') || 36000; // 실속형 (70% 보장, 자기부담 3만원)
			var p80Mon = num('p80mon') || 52000; // 표준형 (80% 보장, 자기부담 1만원)
			var visitCap = num('visitcap') || 150000; // 1일 통원 한도
			var surgCap = num('surgcap') || 2000000; // 1일 수술 한도

			function calcPlan(monthly, ratio, deduct, name) {
				var yrPrem3 = monthly * 36;
				var perVisitPay = Math.min(visitCap, Math.max(0, (avgVisitBill - deduct) * ratio));
				var claimVisits3y = Math.round(perVisitPay * clinicVisits * 3);
				var claimSurg3y = surgeryBill > 0 ? Math.round(Math.min(surgCap, Math.max(0, (surgeryBill - deduct) * ratio))) : 0;
				var totalClaim3y = claimVisits3y + claimSurg3y;
				var totalBill3y = avgVisitBill * clinicVisits * 3 + surgeryBill;
				var netOut3y = yrPrem3 + (totalBill3y - totalClaim3y);
				return { name: name, prem3: yrPrem3, claim3: totalClaim3y, net3: netOut3y };
			}

			var totalRawBill3y = avgVisitBill * clinicVisits * 3 + surgeryBill;
			var selfSave = { name: '펫보험 미가입 (매월 전용 적금 자가적립)', prem3: 0, claim3: 0, net3: totalRawBill3y };
			var plan70 = calcPlan(p70Mon, 0.70, 30000, '70% 실속 플랜 (자기부담 3만 원 · 월 ' + won(p70Mon) + ')');
			var plan80 = calcPlan(p80Mon, 0.80, 10000, '80% 고급 플랜 (자기부담 1만 원 · 월 ' + won(p80Mon) + ')');

			var list = [plan70, plan80, selfSave].sort(function (a, b) { return a.net3 - b.net3; });

			updateTopSummary([
				'3년 예상 총병원비 ' + won(totalRawBill3y) + ' (연 통원 ' + clinicVisits + '회 + 수술 ' + won(surgeryBill) + ')',
				'1위 최소 순부담: ' + list[0].name.split(' (')[0] + ' (3년 순지출 ' + won(list[0].net3) + ')',
				'70%플랜 환급 ' + won(plan70.claim3) + ' vs 80%플랜 환급 ' + won(plan80.claim3)
			]);

			return [
				docHeader(petType + ' — 3년 누적 보험료+자기부담금 실질 손익 매칭표', '1일 통원한도 ' + won(visitCap) + ' · 수술한도 ' + won(surgCap) + ' 적용 시뮬레이션'),
				makeTable(list.map(function (x, i) {
					return [(i + 1) + '위', x.name, won(x.prem3), won(x.claim3), won(x.net3)];
				}), ['순위', '선택 플랜', '3년 납입 보험료', '3년 예상 보험금 수령', '3년 실질 총지출(보험료+자비)']),
				checkGrid([
					['슬개골·관절 1년 면책기간', '일반 질병 면책기간은 가입 후 30일이지만, 슬개골 탈구·고관절 등 근골격계 질환은 대부분 [가입 후 1년 면책]이며 가입 전 동물병원 차트에 의심 소견 기록이 있으면 보장이 제외될 수 있습니다.'],
					['구강·치과·피부 특약 포함 확인', '강아지·고양이 내원 사유 1~3위인 피부염·외이염과 스케일링 후 발치·치주질환 치료비가 기본 담보에 포함되는지 별도 특약인지 약관을 꼭 확인하세요.'],
					['갱신 주기(3년·5년) 및 재가입 연령', '1년마다 손해율로 급격히 인상되는 상품보다 3년·5년 단위 갱신 및 노령기(만 15~20세)까지 재가입이 보장되는 플랜이 장기 유리합니다.']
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
		var shareData = { title: document.title, text: document.title + ' — 내 입력 조건·결과 바로 보기', url: url };
		if (navigator.share) {
			navigator.share(shareData).then(function () {
				say('공유 창을 열었습니다. (이름·계좌 등 개인 식별란은 링크에서 자동 제외됩니다)');
			}).catch(function () {});
		} else if (navigator.clipboard && navigator.clipboard.writeText) {
			navigator.clipboard.writeText(url).then(function () {
				say('내 견적·서식 링크를 복사했습니다. 카카오톡이나 메신저에 붙여 넣으세요. (개인 식별란 제외)');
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

	var shareBtn = document.getElementById('agy160-share');
	if (shareBtn) shareBtn.addEventListener('click', shareResult);

	var printBtn = document.getElementById('agy160-print');
	if (printBtn) printBtn.addEventListener('click', function () { window.print(); });

	var resetBtn = document.getElementById('agy160-reset');
	if (resetBtn) resetBtn.addEventListener('click', function () {
		fields.forEach(function (f) {
			if (f.hasAttribute('data-default')) {
				f.value = f.getAttribute('data-default').replace(/\\n/g, '\n');
			}
		});
		render();
		say('표준 예시 조건으로 다시 채웠습니다. 실제 조건으로 수정 후 인쇄하거나 카톡으로 공유하세요.');
	});

	render();
})();
