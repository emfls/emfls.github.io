/* Wave 162 AGY Pure DOM Interactive IT/Account/Payment 3-Step Recovery Engine (agy-w162-, innerHTML 0건) */
(function () {
	'use strict';
	var form = document.getElementById('agy-w162-form');
	if (!form) return;
	var tool = form.getAttribute('data-tool');
	var out = document.getElementById('agy-w162-out');
	var msg = document.getElementById('agy-w162-msg');
	var topSummary = document.getElementById('agy-w162-top-summary');
	var fields = Array.prototype.slice.call(form.querySelectorAll('[name]'));

	function $(n) {
		var e = form.elements[n];
		return e ? String(e.value || '').trim() : '';
	}
	function num(n) {
		var v = parseFloat($(n).replace(/,/g, ''));
		return isFinite(v) && v >= 0 ? v : 0;
	}
	function el(tag, cls, text) {
		var e = document.createElement(tag);
		if (cls) e.className = cls;
		if (text !== undefined && text !== null) e.textContent = String(text);
		return e;
	}
	function makeTable(rows, head) {
		var t = el('table', 'agy-w162-t');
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
	function boxHead(title, sub) {
		var d = el('div', 'agy-w162-head');
		d.appendChild(el('div', 'agy-w162-title', title));
		if (sub) d.appendChild(el('div', 'agy-w162-sub', sub));
		return d;
	}
	function stepList(arr) {
		var ol = el('ol', 'agy-w162-steps');
		arr.forEach(function (s) { ol.appendChild(el('li', '', s)); });
		return ol;
	}
	function updateTop(vals) {
		if (!topSummary || !vals) return;
		var tds = topSummary.querySelectorAll('td[data-sum]');
		vals.forEach(function (v, i) { if (tds[i]) tds[i].textContent = v; });
	}
	function say(t) { if (msg) msg.textContent = t; }

	var FLOWS = {
		/* A-1: 2단계 인증코드 미수신·새 폰 기기변경 잠금 원인 판별기 */
		a1_2fa_diag: function () {
			var svc = $('svc') || 'Google (Gmail·유튜브)';
			var sym = $('sym') || '새 폰 기변 후 옛날 폰으로만 승인 알림이 감';
			var env = $('env') || '국내 동일 번호 유지';

			var cause = '', stopAct = '인증번호 재전송을 5회 이상 연속 클릭하면 24~72시간 자동 보안 잠금이 걸리므로 즉시 연타를 멈추세요!';
			var actions = [];

			if (sym.indexOf('옛날 폰') >= 0) {
				cause = '신뢰 기기 세션 미전환 (푸시 프롬프트가 초기화·보상판매된 구형 단말로 발송 중)';
				actions = [
					'로그인 화면 하단의 [다른 방법 시도(Try another way)]를 눌러 푸시 알림 대신 [SMS 문자 / 백업 코드 / 복구 이메일] 경로로 강제 전환합니다.',
					'집이나 사무실에 로그인 상태가 살아 있는 PC 크롬·아이패드가 있다면 해당 기기 보안 설정에서 옛날 폰을 신뢰 기기 목록에서 제거합니다.',
					'구형 폰이 아직 Wi-Fi 연결 가능한 공기계라면 유심이 없어도 Wi-Fi만 켜면 즉시 승인 팝업이나 보안 코드를 열람할 수 있습니다.'
				];
			} else if (sym.indexOf('SMS') >= 0) {
				cause = env.indexOf('해외') >= 0
					? '해외 로밍 중 국내 유심 비활성화 또는 통신사 해외 SMS 수신 차단 부가서비스 작동'
					: '통신사 스팸차단 앱(국제발신 [Web발신] 차단)·번호도용문자차단 또는 006/00700 국제게이트웨이 필터링';
				actions = [
					'메시지 앱의 [차단된 메시지함/스팸함]을 가장 먼저 열어 국외발신 코드(006, 009, +1 등)가 자동 격리되었는지 확인합니다.',
					'통신사 앱(T월드·마이케이티·당신의U+)에서 [국제전화/국제문자 수신차단] 및 [스팸차단 서비스]를 일시 해제한 뒤 3분 후 1회만 재요청합니다.',
					env.indexOf('해외') >= 0 ? '해외 eSIM 사용 중이라면 설정 › 셀룰러에서 한국 주 회선을 [켬]으로 활성화하고 [데이터 로밍만 끔]으로 두어야 무료 인증 문자가 들어옵니다.' : '유심 기변 직후라면 비행기 모드 10초 ON/OFF 또는 단말 재부팅 2회로 기지국 SMS 라우팅을 갱신합니다.'
				];
			} else {
				cause = 'OTP 인증앱(Google/MS Authenticator) 스마트폰 내부 시스템 시각 오차 또는 기기 이전 미동기화';
				actions = [
					'스마트폰 설정 › 일반(날짜 및 시간)에서 [날짜 및 시간 자동 설정]을 껐다가 다시 켜서 서버 표준시와 1초 이내로 동기화합니다.',
					'계정 복구 화면에서 [인증 앱 사용 불가 → 8자리 백업 코드 또는 복구 전화번호] 우회 경로를 선택해 진입합니다.',
					'아래 2단계 실행표로 이동해 ' + svc + ' 전용 백업코드·복구키 우회 절차를 순서대로 실행하세요.'
				];
			}

			updateTop([
				svc + ' · 1순위 원인: ' + cause.slice(0, 28) + '…',
				'절대 금지: 재전송 5회+ 연타 시 24시간 이상 계정 동결',
				'해결 루트: 다른 인증수단 전환 → 2단계 백업코드/복구키 우회'
			]);

			return [
				boxHead('[플로우 A · 1단계 판정] ' + svc + ' 인증 잠금 원인 및 즉시 조치', '상황: ' + sym + ' (' + env + ')'),
				makeTable([
					['핵심 원인 판정', cause],
					['즉시 중단할 행동', stopAct]
				]),
				stepList(actions)
			];
		},

		/* A-2: 계정별 백업코드·복구키·본인인증 우회 해제 단계별 실행표 */
		a2_backup_runner: function () {
			var svc = $('svc') || 'Google 계정 (8자리 백업코드 / 계정복구)';
			var pcAlive = $('pcalive') || '로그인된 PC·태블릿 1대 남아 있음 (최단 3분 해결)';
			var recInfo = $('recinfo') || '복구 이메일·전화번호 둘 다 접근 가능';

			var fastTrack = pcAlive.indexOf('남아 있음') >= 0;
			var steps = [];
			if (svc.indexOf('Google') >= 0) {
				steps = fastTrack ? [
					'로그인 유지 중인 PC 브라우저에서 myaccount.google.com/security 접속 → [2단계 인증] 클릭',
					'[백업 코드] 항목에서 8자리 일회용 코드 10개를 즉시 발급(또는 재생성)하여 새 스마트폰 로그인 창에 입력',
					'새 스마트폰 로그인 성공 즉시 [Authenticator 앱 변경] 및 [패스키(Passkey) 등록]으로 주 인증기기를 교체'
				] : [
					'평소 가장 자주 접속하던 집/직장 Wi-Fi와 동일 브라우저에서 accounts.google.com/signin/recovery 접속 (낯선 IP·시크릿창 절대 비권장)',
					'복구 이메일(' + recInfo.split(' ')[0] + ') 인증코드 입력 후 마지막으로 기억나는 이전 비밀번호를 입력해 본인 신뢰도 점수를 확보',
					'보안 보류(24~48시간 대기) 안내가 뜨면 중간에 재시도하지 말고 대기 만료 메일의 복구 링크로 1회 확정 해제'
				];
			} else if (svc.indexOf('Apple') >= 0) {
				steps = fastTrack ? [
					'로그인된 아이패드·맥의 설정 › [내 이름] › 로그인 및 보안 › 이중 인증에서 [확인 코드 받기] 클릭 후 6자리 오프라인 코드 즉시 입력',
					'신뢰하는 전화번호 목록에 현재 수신 가능한 가족·보조 번호를 추가 등록한 뒤 새 아이폰 인증 통과'
				] : [
					'iforgot.apple.com 접속 후 Apple 계정 이메일/전화번호 입력 → [전화번호를 사용할 수 없음] 선택',
					'28자리 복구 키(Recovery Key)를 별도 설정한 적이 없다면 계정 복구(Account Recovery) 자동 절차를 개시하고 승인 완료 문자/메일 도착 시점까지 기존 기기 변조 시도 중단'
				];
			} else if (svc.indexOf('카카오') >= 0) {
				steps = [
					'새 폰 카카오톡 로그인 화면 하단 [2단계 인증을 할 수 없나요?] 클릭 → 비상 연락용 이메일 또는 본인명의 휴대폰 PASS/통신사 본인인증 진행',
					'번호까지 바뀐 상태에서 기존 폰도 없다면 고객센터 본인확인 서류(통신사 이용계약증명서 등) 절차 대신 PC 카톡 로그인 세션 내 [보안 설정] 해제 여부 먼저 확인',
					'로그인 직후 지갑/인증서 및 톡서랍 백업 암호를 별도 점검하여 대화 내역 유실 방지'
				];
			} else {
				steps = [
					'account.live.com/acsr (MS 공식 복구) 또는 로그인 화면 [지금 앱을 사용할 수 없음] 클릭 → 대체 이메일/SMS 보안코드 수신',
					'25자리 Microsoft 복구 코드가 저장되어 있다면 즉시 2단계 인증 초기화 가능 (보안 정보 교체 대기 30일 정책 발동 시 메일 열람 범위 확인)',
					'회사·학교 Microsoft 365(Entra ID) 계정은 개인 복구가 불가하므로 사내 IT 관리자에게 [MFA 세션 초기화(Require re-register MFA)]를 1분 요청'
				];
			}

			updateTop([
				svc.split(' ')[0] + ' · ' + (fastTrack ? '보조 기기 우회 즉시 해제 가능' : '공식 본인확인 복구 모드 진입'),
				'핵심 성공 조건: 평소 쓰던 Wi-Fi IP + 동일 브라우저 유지',
				'해제 직후 3단계 체크리스트로 백업코드 10개 오프라인 보관 필수'
			]);

			return [
				boxHead('[플로우 A · 2단계 실행표] ' + svc, pcAlive + ' · ' + recInfo),
				stepList(steps),
				makeTable([
					['복구 심사 거절 1위 원인', 'VPN을 켠 상태나 PC방·시크릿 모드에서 반복 복구를 시도하면 해킹 봇으로 오판되어 대기 기간이 초기화됩니다.'],
					['해제 성공 직후 할 일', '방금 뚫은 세션에서 곧바로 [백업 코드 PDF 인쇄] 및 [복구 전화번호 2개(가족 번호 포함)]를 등록한 뒤 아래 3단계 이전 체크리스트로 마무리하세요.']
				])
			];
		},

		/* A-3: 기기변경·해외로밍·번호이동 전 OTP·인증앱 무중단 이전 체크리스트 */
		a3_otp_migrate: function () {
			var plan = $('plan') || '새 스마트폰 기기변경 (기존 폰 보상판매·당근 처분 예정)';
			var appKind = $('appkind') || 'Google·MS Authenticator + 은행 모바일 OTP + 패스키';

			var list = [
				['1순위: 기존 폰 초기화 절대 보류', '새 폰에서 카카오톡·주거래은행·포털·사내 메일 로그인이 100% 끝날 때까지 기존 폰을 공장초기화하거나 매장에 반납하지 마세요(매장 현장 반납 시 Wi-Fi로 QR 내보내기 먼저 완료).'],
				['2순위: Authenticator QR 일괄 내보내기', '기존 폰 Google Authenticator 우측 상단 메뉴 › [계정 전송 › 계정 내보내기] QR코드를 띄우고 새 폰에서 스캔하면 10개 사이트 OTP가 5초 만에 통째로 복제됩니다.'],
				['3순위: 금융권 모바일 OTP·공동인증서 재발급', '은행 앱 내 보안매체(모바일 OTP)는 기기 고유값(IMEI/보안영역)에 귀속되어 단순 백업 복원으로는 작동하지 않으므로 새 폰 은행 앱에서 신분증·계좌 인증으로 즉시 재발급(기존 폰 자동 폐기)합니다.'],
				['4순위: 해외 출국 시 듀얼심 문자 수신 세팅', plan.indexOf('해외') >= 0 ? '출국 전 공항에서 한국 유심 [데이터 로밍 차단]만 켜고 회선 자체는 [켬]으로 유지해야 해외 현지에서 카드사·포털 본인인증 SMS를 무료로 수신합니다!' : '알뜰폰 번호이동 직전 주요 포털·거래소에 비상 복구 이메일과 보조 연락처가 최신인지 먼저 확인합니다.'],
				['5순위: 비상 8자리 백업코드 A4 인쇄 보관', '휴대폰 분실·침수에 대비해 구글·애플·네이버·카카오 백업코드를 본 페이지와 함께 A4 1장으로 인쇄해 지갑·서랍에 보관하세요.']
			];

			updateTop([
				plan.split(' (')[0] + ' 무중단 이전 5단계',
				'대상 보안수단: ' + appKind,
				'핵심 철칙: 새 폰 전체 로그인 확인 전 구형 폰 초기화 절대 금지'
			]);

			return [
				boxHead('[플로우 A · 3단계 예방 시트] ' + plan, '점검 대상: ' + appKind),
				makeTable(list.map(function (r) { return ['□ ' + r[0], r[1]]; }), ['이전 단계', '무중단 실행 기준'])
			];
		},

		/* B-1: 갤럭시·아이폰 유심/eSIM 인식불가·서비스없음·통화끊김 원인 판별기 */
		b1_sim_diag: function () {
			var dev = $('dev') || '갤럭시 (One UI · 국내/자급제)';
			var simType = $('simtype') || '알뜰폰 셀프개통·번호이동 물리 유심';
			var err = $('err') || '안테나 X · 서비스 없음 / 유심 카드 없음';

			var diag = '', fixes = [];
			if (err.indexOf('유심 카드 없음') >= 0 || err.indexOf('서비스 없음') >= 0) {
				diag = '개통 신호 미수신(나밍 미완료) 또는 유심 트레이 금속 접점 이물질·이전 회선 해지 전 조기 장착';
				fixes = [
					'번호이동 승인이 완료되었다는 문자(기존 폰 끊김)를 확인한 뒤 새 유심을 끼우고 전원을 완전히 껐다 켜기를 2~3회 반복(기지국 자동 나밍)합니다.',
					'여전히 [유심 없음]이 뜨면 전원을 끄고 유심 금속 칩 표면을 마른 안경닦이로 가볍게 닦아 트레이 방향을 맞춰 재장착합니다.',
					'eSIM 개통 건은 Wi-Fi가 연결된 상태에서만 프로파일 다운로드가 작동하므로 Wi-Fi 연결 후 QR 재스캔(단, 이미 등록된 프로파일은 삭제 금지!) 상태를 확인하세요.'
				];
			} else if (err.indexOf('전화·문자만 먹통') >= 0) {
				diag = 'VoLTE(HD보이스) 단말 미등록(OMD 누락) 또는 듀얼심 기본 음성 회선 오지정';
				fixes = [
					'3G 음성망 축소 이후 국내 통화는 100% VoLTE(HD보이스) 기반입니다. 자급제·외산폰·타사 출시 공기계는 통신사 고객센터에 [OMD(자급제 VoLTE) 단말 등록]을 요청하거나 유심기변 확정 처리를 해야 통화가 열립니다.',
					'물리 유심 + eSIM 동시 장착 중이라면 설정 › 연결(셀룰러) › SIM 관리자에서 [통화 및 문자 기본 회선]이 개통된 번호로 지정되어 있는지 확인하세요.'
				];
			} else {
				diag = '데이터 APN(액세스 포인트 이름) 자동 세팅 누락 또는 5G 음영지역 핸드오버 끊김';
				fixes = [
					'안테나와 LTE/5G 표시는 뜨거나 통화는 되는데 인터넷만 안 열리면 통신망 APN 수동 초기화가 필요합니다(바로 아래 2단계 APN 복구 가이드 참조).',
					'실내·지하주차장에서 통화가 뚝뚝 끊기면 불안정한 5G 대신 [LTE 우선모드]로 전환해 즉시 안정화할 수 있습니다.'
				];
			}

			updateTop([
				dev.split(' ')[0] + ' · ' + simType.split(' ')[0] + ' 판정 완료',
				'1순위 원인: ' + diag.slice(0, 30) + '…',
				'다음 조치: 2~3회 전원 재부팅 후 2단계 망별 APN·VoLTE 세팅'
			]);

			return [
				boxHead('[플로우 B · 1단계 판정] ' + dev + ' 유심·eSIM 먹통 진단 결과', '증상: ' + err),
				makeTable([
					['핵심 고장 원인', diag],
					['절대 주의사항', 'eSIM 프로파일은 일반 유심과 달리 사용자가 기기에서 임의 [eSIM 삭제]를 누르면 재스캔이 막혀 재발급 수수료(2,750원)가 드니 절대 삭제부터 누르지 마세요!']
				]),
				stepList(fixes)
			];
		},

		/* B-2: 통신3사·알뜰폰 APN·VoLTE·네트워크 초기화 기기별 복구 가이드 */
		b2_apn_fixer: function () {
			var net = $('net') || 'KT망 (KT 본사 및 KT엠모바일·스카이라이프 등 알뜰폰)';
			var phone = $('phone') || '갤럭시 (안드로이드 One UI)';

			var apnMap = {
				'SKT망 (SKT 본사 및 SK세븐모바일·티플러스 등 알뜰폰)': { apn: 'lte.sktelecom.com', mmsc: 'http://omms.nate.com:9082/oma_mms', port: 'smart.nate.com / 9093', code: '*147359*682* (일부 구형) 또는 고객센터 OMD PTA-VOLTE 등록' },
				'KT망 (KT 본사 및 KT엠모바일·스카이라이프 등 알뜰폰)': { apn: 'lte.ktfwing.com', mmsc: 'http://mmsc.ktfwing.com:9082', port: '미입력(비워둠)', code: '자급제·타사 단말 유심 이동 시 고객센터/셀프페이지 PTA-VOLTE 단말 등록' },
				'LGU+망 (LGU+ 본사 및 유모바일·헬로모바일 등 알뜰폰)': { apn: 'internet.lguplus.co.kr', mmsc: 'http://omammsc.uplus.co.kr:9084', port: '미입력(비워둠)', code: 'LGU+망은 유심 장착 후 기기 재부팅 2회 및 OMD 등록 여부 확인 필수' }
			};
			var cfg = apnMap[net] || apnMap['KT망 (KT 본사 및 KT엠모바일·스카이라이프 등 알뜰폰)'];

			var menuSteps = phone.indexOf('아이폰') >= 0 ? [
				'아이폰 설정 › 셀룰러 › 셀룰러 데이터 옵션 › [음성 및 데이터]에서 [LTE] 및 [VoLTE 켜기] 활성화 확인',
				'프로파일 잔재 충돌 해결: 설정 › 일반 › VPN 및 기기 관리에 예전 해외 eSIM이나 알뜰폰 구형 구성 프로파일이 남아 있다면 삭제 후 재부팅',
				'최종 복구: 설정 › 일반 › 전송 또는 iPhone 재설정 › 재설정 › [네트워크 설정 재설정] 실행 (사진·앱은 100% 보존되며 Wi-Fi 암호만 재입력)'
			] : [
				'갤럭시 설정 › 연결 › 모바일 네트워크 › [액세스 포인트 이름(APN)] 진입 → 우측 상단 점 3개 › [기본값으로 초기화] 터치 (90% 즉시 해결!)',
				'수동 입력이 필요한 외산·자급제 단말은 [추가]를 눌러 APN에 [' + cfg.apn + '], MMSC에 [' + cfg.mmsc + ']를 오타 없이 입력 후 저장·체크',
				'최종 복구: 설정 › 일반 › 초기화 › [모바일 네트워크 설정 초기화] 실행 후 전원 재부팅'
			];

			updateTop([
				net.split(' ')[0] + ' 표준 LTE/5G APN: ' + cfg.apn,
				phone.split(' ')[0] + ' 1순위 해결: APN 기본값 초기화 → 모바일 네트워크 초기화',
				'사진·카카오톡 데이터 삭제 0건 (네트워크 통신값만 안전 리셋)'
			]);

			return [
				boxHead('[플로우 B · 2단계 복구표] ' + net.split(' (')[0] + ' × ' + phone, '공식 APN 및 VoLTE 복구 세팅값'),
				makeTable([
					['표준 APN 주소', cfg.apn],
					['MMS 문자(MMSC) 주소', cfg.mmsc],
					['자급제·타사폰 VoLTE 팁', cfg.code]
				]),
				stepList(menuSteps)
			];
		},

		/* B-3: 5G↔LTE 전환·자급제 요금제 데이터 속도제한(QoS) 실사용량 진단기 */
		b3_qos_diag: function () {
			var qos = $('qos') || '1Mbps 무제한 (가성비 알뜰폰 주력)';
			var mode = $('netmode') || '5G 우선모드 켜짐 (실내 끊김·배터리 광탈 원인)';
			var dailyMin = num('vidmin') || 60; // 하루 영상 시청 분

			var qosSpec = {
				'400Kbps 무제한 (초저가 서브회선)': { kakao: '텍스트 카톡·음성통화 원활 (사진 전송 느림)', nav: '티맵·네이버지도 주행 안내 가능', yt: '유튜브 사실상 불가 (240p 버퍼링 · 음악 스트리밍만 가능)', tether: '노트북 핫스팟 실사용 불가' },
				'1Mbps 무제한 (가성비 알뜰폰 주력)': { kakao: '카톡·웹서핑·인스타 피드 무난 (고화질 로딩 1~2초)', nav: '내비게이션·음악 스트리밍 완벽 원활', yt: '유튜브 480p 끊김 없이 시청 가능 (720p는 간헐 버퍼링)', tether: '간단한 문서·이메일 핫스팟만 가능' },
				'3Mbps 무제한 (실속 메인회선 표준)': { kakao: '모든 메신저·웹·쇼핑 앱 쾌적 작동', nav: '내비+음악 동시 재생 완벽', yt: '유튜브 720p HD 및 쇼츠·릴스 쾌적 시청 가능 (1080p 일부 버퍼링)', tether: '노트북 웹업무·인강 핫스팟 원활' },
				'5Mbps 무제한 (고용량 헤비유저 표준)': { kakao: '일반 LTE 속도와 체감 차이 거의 없음', nav: '완벽 작동', yt: '유튜브 1080p 풀HD 실시간 시청 원활', tether: '화상회의·노트북 테더링 쾌적' }
			}[qos];

			var estMonthlyGb = Math.round((dailyMin / 60) * 1.1 * 30 + 8); // 720p 시간당 약 1.1GB + 웹/SNS 기본 8GB

			updateTop([
				qos.split(' ')[0] + ' 체감: ' + qosSpec.yt,
				'내 시청패턴(' + dailyMin + '분/일) 고속데이터 권장량: 월 약 ' + estMonthlyGb + 'GB',
				mode.indexOf('5G') >= 0 ? '권장 조치: LTE 우선모드 전환 시 끊김 해소 + 배터리 15%↑ 절약' : '현재 LTE 안정 모드 유지 중'
			]);

			return [
				boxHead('[플로우 B · 3단계 진단] ' + qos + ' 실사용 가능 범위 & 5G↔LTE 전환', '하루 영상 약 ' + dailyMin + '분 이용 시 월 약 ' + estMonthlyGb + 'GB 소모'),
				makeTable([
					['카톡·웹·SNS 체감', qosSpec.kakao],
					['티맵·내비·음원', qosSpec.nav],
					['유튜브·쇼츠 화질 한계', qosSpec.yt],
					['노트북 핫스팟·테더링', qosSpec.tether]
				]),
				stepList([
					'[갤럭시 5G → LTE 전환] 설정 › 연결 › 모바일 네트워크 › 데이터 네트워크 방식 › [LTE 우선모드] 선택 (5G 자급제/알뜰폰에서 막혀 있으면 Google Play 보호모드 확인 또는 LTE 요금제 유심 재인식)',
					'[아이폰 5G → LTE 전환] 설정 › 셀룰러 › 셀룰러 데이터 옵션 › 음성 및 데이터 › [LTE] 체크 (실내 5G 탐색 발열과 먹통이 즉시 사라집니다)'
				])
			];
		},

		/* C-1: 삼성페이·애플페이·네이버/카카오페이 NFC·교통카드 결제오류 판별기 */
		c1_pay_diag: function () {
			var payApp = $('payapp') || '삼성월렛(삼성페이) + 모바일 교통카드';
			var err = $('err') || '지하철·버스 개찰구 "카드를 한 장만 대주세요 / 미승인" 오류';

			var cause = '', steps = [];
			if (err.indexOf('한 장만') >= 0 || err.indexOf('교통카드') >= 0) {
				cause = '스마트폰 내 중복 교통카드 앱 충돌(삼성월렛 vs 모바일티머니/이즐/페이코 동시 NFC 점유) 또는 실물 카드 케이스 간섭';
				steps = [
					'휴대폰 뒷면 케이스에 꽂아 둔 실물 신용카드·사원증 또는 두꺼운 맥세이프 자석 그립톡을 먼저 분리합니다(전파 간섭 1위 원인).',
					'갤럭시 설정 › 연결 › NFC 및 비접촉 결제 › [비접촉 결제 › 기타 탭]에서 주력 교통카드 앱 1개만 켜고 나머지 중복 앱(페이코·티머니·금융앱 NFC결제) 체크를 모두 해제합니다.',
					'NFC 모드가 [카드 모드]가 아닌 [기본 모드]로 켜져 있는지 확인하고, 유심을 바꿨다면 NFC 지원 금융유심인지 및 교통카드 앱 내 [카드 복원/한도 재설정]을 1회 실행하세요.'
				];
			} else if (payApp.indexOf('애플페이') >= 0) {
				cause = '매장 구형 MST 전용 단말기(EMV 비접촉 NFC 패드 미장착) 또는 측면 버튼 이중클릭 Face ID 미인증 상태 태그';
				steps = [
					'애플페이는 마그네틱(MST)을 지원하지 않으므로 매장 단말기에 물결 모양 [비접촉 NFC 결제 마크] 또는 애플페이 스티커가 있는지 먼저 확인합니다.',
					'반드시 측면 버튼을 두 번 눌러 Face ID(또는 암호)로 화면에 [리더기에 가까이 대십시오]가 뜬 상태에서 아이폰 상단 끝부분을 패드에 2초간 접촉합니다.'
				];
			} else {
				cause = '삼성월렛 MST/NFC 코일 위치 오접촉, 절전모드 백그라운드 제한 또는 카드사 토큰 만료';
				steps = [
					'매장 카드 리더기의 [실물 카드 긁는 마그네틱 홈] 쪽에 휴대폰 뒷면 중앙을 2~3초간 흔들지 말고 밀착합니다(IC칩 꽂는 구멍 아래쪽은 인식률이 낮습니다).',
					'특정 카드만 계속 거절된다면 실물 카드 재발급·유효기간 갱신으로 디지털 토큰이 만료된 것이므로 앱에서 해당 카드를 삭제 후 재등록하세요.'
				];
			}

			updateTop([
				payApp.split(' ')[0] + ' 오류 원인: ' + cause.slice(0, 28) + '…',
				'1순위 점검: 뒷면 실물카드·맥세이프 분리 + 중복 비접촉 결제앱 해제',
				'카드 재등록 본인인증 실패 시 아래 2단계 인증서 해결기로 이동'
			]);

			return [
				boxHead('[플로우 C · 1단계 판정] ' + payApp + ' 결제·교통카드 즉시 복구표', '증상: ' + err),
				makeTable([['핵심 충돌 원인', cause]]),
				stepList(steps)
			];
		},

		/* C-2: 공동·금융·민간인증서 PC↔스마트폰 복사/인식 오류 해결기 */
		c2_cert_fixer: function () {
			var cert = $('cert') || '금융인증서 (클라우드 6자리 핀번호 · 무설치 권장)';
			var prob = $('prob') || '인증서 창을 열어도 내 인증서 목록이 빈칸으로 안 보임';
			var os = $('os') || 'Windows 11 (엣지 · 크롬 브라우저)';

			var steps = [];
			if (cert.indexOf('금융인증서') >= 0) {
				steps = [
					'금융인증서는 하드디스크(NPKI)가 아닌 금융결제원 클라우드에 저장됩니다. 팝업 창이 안 뜨거나 무한 로딩되면 브라우저 주소창 오른쪽 [팝업 차단 해제] 및 [서드파티 쿠키 임시 허용(시크릿 모드 해제)] 후 새로고침하세요.',
					'새 은행·관공서에서 목록이 빈칸으로 뜨면, 처음 금융인증서를 발급받았던 [원발급 주거래은행 앱 › 인증센터 › 타기관/타행 금융인증서 등록] 또는 해당 사이트의 [인증서 등록]을 먼저 1회 실행해야 조회됩니다.',
					'SMS 6자리 확인코드나 클라우드 알림이 오지 않으면 휴대폰 스팸함(1577-5500 금융결제원 번호) 차단 여부를 해제하고 6자리 PIN 번호로 즉시 서명을 완료하세요.'
				];
			} else if (cert.indexOf('공동인증서') >= 0) {
				steps = [
					os.indexOf('macOS') >= 0
						? '맥(macOS)은 브라우저 로컬 저장소와 앱 간 NPKI 폴더가 공유되지 않는 경우가 많으므로 USB 메모리 저장 대신 [금융인증서 또는 민간 간편인증(카카오·토스·PASS)] 탭으로 전환하는 것이 10배 빠릅니다.'
						: '윈도우 PC 하드디스크 표준 경로 [C:\\Users\\사용자명\\AppData\\LocalLow\\NPKI] 폴더에 인증서가 있는지 확인하고, 외장 USB는 보안프로그램이 드라이브 문자를 인식하도록 새 USB 포트에 재연결합니다.',
					'PC↔스마트폰 12자리 인증번호 복사가 실패하면 양쪽이 반드시 [같은 은행의 인증센터 메뉴(A은행 PC ↔ A은행 모바일앱)]를 열었는지 확인하세요(서로 다른 은행 간 직접 복사는 불가하며, 복사 후 타행 등록으로 확장).'
				];
			} else {
				steps = [
					'카카오·네이버·토스·PASS 민간인증서 푸시 알림이 스마트폰에 안 오면 ① PC 화면에 입력한 휴대폰 번호·생년월일 오타 확인, ② 해당 앱 내 [알림 허용] 및 앱 자체 인증서 유효기간 만료 여부를 확인합니다.',
					'관공서(홈택스·정부24) 간편인증 창이 멈추면 아래 3단계 보안프로그램 루프백 충돌 해제기로 에이전트 충돌을 먼저 정리하세요.'
				];
			}

			updateTop([
				cert.split(' ')[0] + ' (' + os.split(' ')[0] + ') 복구 루트 확정',
				prob.indexOf('빈칸') >= 0 ? '원인 1위: 타기관 인증서 미등록 또는 브라우저 팝업/쿠키 차단' : '원인 1위: 동일 발급은행 앱↔PC 매칭 불일치',
				'창 자체가 무한 새로고침되면 3단계 보안프로그램 충돌 해제 필수'
			]);

			return [
				boxHead('[플로우 C · 2단계 복구표] ' + cert + ' 인식·복사 오류 해결', '환경: ' + os + ' · 증상: ' + prob),
				stepList(steps)
			];
		},

		/* C-3: 윈도우11·맥OS 관공서·은행 보안프로그램 무한설치·충돌 해제 진단기 */
		c3_plugin_loop: function () {
			var osBr = $('osbr') || 'Windows 11 · 크롬/엣지 브라우저';
			var site = $('site') || '국세청 홈택스 · 정부24 · 대법원 인터넷등기소';
			var sym = $('sym') || '설치 완료 후에도 계속 "보안프로그램 설치" 창으로 되돌아감';

			var steps = [];
			if (sym.indexOf('되돌아감') >= 0) {
				steps = [
					'1순위 원인(브라우저 로컬 네트워크 차단): 최신 크롬·엣지·사파리가 웹페이지와 내 PC 보안 에이전트(127.0.0.1 로컬 포트) 간 통신을 막아서 생기는 현상입니다. 주소창 왼쪽 [자물쇠/설정 아이콘 › 로컬 네트워크 액세스(또는 안전하지 않은 콘텐츠) → 허용]으로 바꾸고 브라우저를 완전히 닫았다가 다시 여세요.',
					'2순위(통합 설치 매니저 서비스 멈춤): 윈도우 작업 관리자(Ctrl+Shift+Esc) › [서비스] 탭에서 Veraport, AnySign4PC, AhnLab Safe Transaction(ASTx), TouchEn nxKey 서비스가 [중지됨]이라면 우클릭 › [시작]을 누르거나 설치 파일을 우클릭해 [관리자 권한으로 실행]으로 재설치합니다.',
					osBr.indexOf('ARM') >= 0 || osBr.indexOf('macOS') >= 0 ? '맥(Apple Silicon) 또는 ARM 노트북에서 구형 ActiveX/플러그인 사이트가 막힐 때는 플러그인이 필요 없는 [브라우저 공동인증서 / 금융인증서 / 민간 간편인증] 로그인 탭을 선택하면 보안프로그램 설치 없이 즉시 통과됩니다!' : 'VPN·광고차단 확장프로그램(AdBlock 등)이 로컬 포트(127.0.0.1) 스크립트를 차단하고 있으므로 해당 관공서 도메인만 예외 허용하세요.'
				];
			} else if (sym.indexOf('키보드') >= 0) {
				steps = [
					'키보드 보안 모듈(TouchEn nxKey / nProtect Online Security) 이중 충돌입니다. 열려 있는 은행·관공서 탭을 모두 닫고 윈도우 설정 › 앱 › 설치된 앱에서 [TouchEn nxKey]와 [nProtect] 중 해당 사이트 것만 남기거나 삭제 후 재부팅하면 한글 입력 먹통이 즉시 풀립니다.'
				];
			} else {
				steps = [
					'업무가 끝난 뒤 부팅 속도 저하와 팬 소음을 막으려면 제어판(설치된 앱)에서 상시 상주형 프로그램인 [IPInside LWS, Delfino, VeraPort, Crosscert, AnySign4PC]를 정리해도 PC 시스템에는 아무 문제가 없습니다(다음 은행 접속 시 필요한 것만 10초 재설치 가능).'
				];
			}

			updateTop([
				site.split(' ')[0] + ' (' + osBr.split(' ')[0] + ') 무한루프 원인 판정',
				'핵심 해결책: 브라우저 로컬 네트워크(127.0.0.1) 허용 + 관리자 권한 재기동',
				'우회 지름길: 플러그인 불필요한 [민간 간편인증·금융인증서] 탭 활용'
			]);

			return [
				boxHead('[플로우 C · 3단계 해제기] ' + site + ' 보안프로그램 충돌 해결', '증상: ' + sym),
				stepList(steps)
			];
		},

		/* D-1: 공유기 와이파이 인터넷없음·속도저하·DNS/채널간섭 진단기 */
		d1_wifi_diag: function () {
			var sym = $('sym') || '"연결됨, 인터넷 없음" 표시 (와이파이는 잡히는데 웹 안 열림)';
			var setup = $('setup') || '통신사 모뎀 + 내 개인 공유기 연결 (이중 공유기 환경)';

			var cause = '', steps = [];
			if (sym.indexOf('인터넷 없음') >= 0) {
				cause = setup.indexOf('이중') >= 0
					? '통신사 모뎀과 사설 공유기 간 사설 IP 대역(192.168.0.x) 충돌 또는 WAN 포트 미인식'
					: '통신사 광모뎀 공인 IP 임대 멈춤 또는 단말기 고정 DNS/랜덤 MAC 인증 충돌';
				steps = [
					'순서가 생명인 30초 전원 리셋: ① 통신사 모뎀과 내 공유기 전원선을 모두 뽑고 30초 대기 → ② [통신사 모뎀] 전원을 먼저 꽂고 인터넷 램프가 깜빡일 때까지 1분 대기 → ③ 그다음 [내 공유기] 전원을 꽂아야 정상 공인 IP를 받아 옵니다.',
					setup.indexOf('이중') >= 0 ? '내 공유기 관리자 페이지(예: 192.168.0.1)에서 내부 IP 대역을 192.168.10.1 등으로 변경하거나 [허브 모드(브릿지 모드)]로 전환해 이중 NAT 충돌을 제거합니다.' : '특정 폰·노트북만 인터넷 없음이 뜨면 Wi-Fi 상세 설정에서 IP 설정을 [DHCP(자동)]로, DNS를 [1.1.1.1 또는 8.8.8.8]로 바꾼 뒤 네트워크 지우기 후 재연결하세요.'
				];
			} else if (sym.indexOf('속도') >= 0) {
				cause = '아파트 2.4GHz 대역 이웃 공유기 전파 포화 간섭 또는 100Mbps 구형 랜선(Cat.5) 병목';
				steps = [
					'와이파이 이름 뒤에 [_5G]가 붙은 5GHz 대역으로 연결하세요. 2.4GHz는 벽 투과성은 좋지만 블루투스·전자레인지·이웃 공유기와 간섭이 심해 속도가 1/5 이하로 떨어집니다.',
					'500Mbps 기가인터넷인데도 속도가 94Mbps에서 딱 멈춘다면 벽면↔공유기 사이 랜선이 구형 4가닥(Cat.5)이거나 포트 접점 불량이므로 [Cat.5e 또는 Cat.6] 랜선으로 교체하세요.'
				];
			} else {
				cause = 'ISP 기본 DNS 응답 지연 또는 공유기 오래된 펌웨어 세션 테이블 포화';
				steps = [
					'PC·스마트폰 또는 공유기 기본 DNS를 클라우드플레어(1.1.1.1)나 구글(8.8.8.8), KT(168.126.63.1)로 지정해 웹페이지 첫 응답 지연(DNS Lookup)을 즉시 단축합니다.',
					'공유기 관리자 앱에서 최신 보안 펌웨어 업데이트 및 주 1회 새벽 자동 재부팅 스케줄을 켜 두면 장시간 가동 먹통이 사라집니다.'
				];
			}

			updateTop([
				'1순위 원인: ' + cause.slice(0, 30) + '…',
				'표준 복구 순서: 모뎀 먼저 ON(1분 대기) → 공유기 ON → 5GHz 분리',
				'2.4GHz 전파 간섭으로 이어폰까지 끊기면 아래 2단계 블루투스 복구 이동'
			]);

			return [
				boxHead('[플로우 D · 1단계 진단] 공유기 와이파이·DNS 복구 순서표', sym + ' · ' + setup),
				makeTable([['진단된 병목 원인', cause]]),
				stepList(steps)
			];
		},

		/* D-2: 에어팟·버즈·차량 블루투스 한쪽 먹통·끊김 페어링 초기화 복구기 */
		d2_bt_fixer: function () {
			var dev = $('btdev') || '애플 에어팟 / 에어팟 프로 시리즈';
			var sym = $('btsym') || '왼쪽·오른쪽 중 한쪽만 소리가 안 나거나 배터리가 0%로 뜸';

			var steps = [];
			if (dev.indexOf('에어팟') >= 0) {
				steps = [
					'1단계(충전 접점 청소 — 70% 해결): 한쪽만 먹통인 원인의 대부분은 케이스 바닥 깊은 곳 금속 단자(포고핀)에 묻은 미세 유분·먼지입니다. 면봉에 소독용 에탄올을 아주 살짝 묻혀 케이스 안쪽 바닥 단자와 이어폰 기둥 끝 은색 링을 닦고 양쪽을 넣어 15분 충전합니다.',
					'2단계(공장 초기화 하드 리셋): 아이폰 블루투스 목록에서 에어팟 옆 (i) › [이 기기 지우기] 실행 → 뚜껑을 연 채 케이스 뒷면 설정 버튼을(에어팟 4는 전면 두 번 탭 후 계속 탭) 상태 표시등이 [호박색(주황색) 점멸 후 흰색으로 깜빡일 때까지 약 15초간] 길게 눌러 완전 초기화 후 재연결합니다.',
					'3단계(좌우 밸런스 확인): 여전히 한쪽 소리가 작거나 안 들리면 아이폰 설정 › 손쉬운 사용 › 오디오 및 시각 효과에서 좌우 오디오 밸런스 슬라이더가 중앙(0.00)에서 한쪽으로 쏠려 있지 않은지 확인하세요.'
				];
			} else if (dev.indexOf('버즈') >= 0) {
				steps = [
					'양쪽 이어버드를 충전 케이스에 넣었을 때 빨간색 충전 LED가 각각 켜지는지 먼저 확인하고, 안 켜지는 쪽 단자를 마른 면봉으로 닦아 살짝 눌러 안착시킵니다.',
					'갤럭시 웨어러블(Galaxy Wearable) 앱 › 이어버드 설정 › [초기화]를 실행하거나, 케이스에 양쪽 버즈를 넣은 상태로 양쪽 터치패드를 동시에 7~10초 이상 길게 눌러 표시등이 깜빡이면 페어링 테이블을 새로 맞춥니다.'
				];
			} else if (dev.indexOf('차량') >= 0) {
				steps = [
					'차량 인포테인먼트에 등록된 기존 스마트폰 대수(보통 5~8대 한도)가 꽉 차면 새 연결이나 자동 재연결이 튕깁니다. 차량 화면과 휴대폰 양쪽에서 기존 프로필을 모두 삭제하고 P단 정차 상태에서 새로 1:1 페어링하세요.',
					'무선 카플레이·안드로이드오토가 자주 끊기면 차량 내 Wi-Fi 핫스팟이나 사설 무선 동글과 2.4GHz/5GHz 채널 충돌이 나는 것이므로 휴대폰 VPN·자동 Wi-Fi 전환 옵션을 끄고 테스트하세요.'
				];
			} else {
				steps = [
					'윈도우 11에서 블루투스 이어폰 음질이 라디오처럼 먹먹해지거나 디스코드와 게임 소리가 동시에 안 나면, 이어폰의 저음질 통화 마이크 프로필(Hands-Free AG Audio)이 켜진 것입니다.',
					'윈도우 설정 › 시스템 › 소리 › 모든 사운드 장치에서 블루투스 헤드셋의 [마이크(입력)]를 사용 안 함으로 끄거나 노트북 내장 마이크로 지정하면 즉시 고음질 스테레오(A2DP) 사운드로 복구됩니다!'
				];
			}

			updateTop([
				dev.split(' ')[0] + ' 복구 핵심: 충전 포고핀 청소 → 기기 지우기 후 하드 리셋',
				sym.indexOf('한쪽') >= 0 ? '원인 1위: 케이스 내부 충전 접점 이물질로 인한 좌우 펌웨어 동기 풀림' : '원인 1위: 멀티포인트/핸즈프리 프로필 충돌',
				'PC 모니터 스피커와 소리가 꼬였을 때는 아래 3단계 오디오 복구기 이동'
			]);

			return [
				boxHead('[플로우 D · 2단계 복구표] ' + dev + ' 페어링·음향 초기화', '증상: ' + sym),
				stepList(steps)
			];
		},

		/* D-3: PC·노트북 듀얼모니터 신호없음(HDMI·DP·C타입)·소리먹통 복구기 */
		d3_monitor_fixer: function () {
			var pcType = $('pctype') || '데스크톱 본체 (외장 그래픽카드 RTX/라데온 장착)';
			var cable = $('cable') || 'DisplayPort (DP) 또는 HDMI 케이블';
			var sym = $('msym') || '"신호 없음(No Signal) · 절전 모드로 전환됩니다" 검은 화면';

			var steps = [];
			if (sym.indexOf('신호 없음') >= 0) {
				steps = [
					pcType.indexOf('데스크톱') >= 0
						? '실수 압도적 1위 점검: 모니터 케이블을 본체 뒷면 위쪽 세로 방향 [메인보드 내장 포트]에 꽂지 않았는지 확인하세요! 외장 그래픽카드가 달린 PC는 반드시 아래쪽 가로 방향 [그래픽카드 전용 포트]에 꽂아야 화면이 나옵니다(듀얼 모니터 2대 모두 그래픽카드에 연결).'
						: '노트북 USB-C 포트 확인: 모든 C타입 구멍이 모니터 출력을 지원하지는 않습니다! 포트 옆에 [번개(썬더볼트) 또는 D(DP Alt-Mode) 아이콘]이 그려진 포트에 꽂았는지 확인하세요(단순 충전·데이터 전용 C타입 포트에서는 영구 신호 없음).',
					'모니터 잔류전원 완전 방전(DP 케이블 먹통 특효약): 모니터 OSD 외부입력(Input)이 연결 단자(HDMI1/DP)와 일치하는지 확인하고, 모니터 뒷면에서 [전원 어댑터 코드 자체를 뽑고 60초 대기]해 내부 보드 잔류 전류를 방전시킨 뒤 다시 연결합니다.',
					'윈도우 화면 신호 강제 깨우기 단축키: 키보드에서 [Win + Ctrl + Shift + B]를 동시에 누르면 \'삑\' 소리와 함께 그래픽 드라이버가 1초 만에 재시작되며, 이어서 [Win + P] › 아래 화살표 › 엔터로 [확장] 모드를 호출합니다.'
				];
			} else if (sym.indexOf('소리') >= 0) {
				steps = [
					'원인 100% 확정: HDMI·DP·USB-C 케이블을 모니터에 꽂는 순간 윈도우/맥이 모니터를 \'새 스피커(HDMI Digital Audio)\'로 인식해 기본 소리 출력을 스피커 없는 모니터로 자동 납치했기 때문입니다!',
					'즉시 해결: 윈도우 작업표시줄 우측 하단 [스피커 아이콘 클릭 › 출력 장치 선택 화살표]를 눌러 모니터 모델명 대신 원래 쓰던 [Realtek Speakers / 헤드폰 / 맥북 내장 스피커]로 다시 클릭해 주면 1초 만에 소리가 돌아옵니다.'
				];
			} else {
				steps = [
					'주사율 60Hz 고정 해제: 바탕화면 우클릭 › 디스플레이 설정 › 고급 디스플레이에서 새로 고침 빈도를 [120Hz / 144Hz+]로 직접 변경해야 부드러워지며, C타입 멀티허브 경유 시 대역폭 한계(4K 30Hz 제한 허브 주의)가 없는지 직결 케이블과 비교하세요.',
					'노트북 덮개를 닫아도 외부 모니터가 안 꺼지게 하려면(클램쉘 모드): 노트북에 반드시 [충전 전원 어댑터]가 꽂혀 있어야 하며, 제어판 전원 옵션에서 [덮개를 닫을 때의 작동 → 아무것도 안 함]으로 변경하면 됩니다.'
				];
			}

			updateTop([
				pcType.split(' ')[0] + ' (' + cable.split(' ')[0] + ') 즉시 점검 루트 확정',
				sym.indexOf('신호 없음') >= 0 ? '1순위: 그래픽카드 하단 포트 확인 + 모니터 전원선 60초 방전 + Win+Ctrl+Shift+B' : '1순위: 작업표시줄 소리 출력장치를 모니터에서 기존 스피커로 원복',
				'복구 완료 후 A4 인쇄 또는 공유 링크로 사무실·집 세팅 북마크 가능'
			]);

			return [
				boxHead('[플로우 D · 3단계 복구표] ' + pcType.split(' (')[0] + ' 듀얼모니터·사운드 해결', '케이블: ' + cable + ' · 증상: ' + sym),
				stepList(steps)
			];
		}
	};

	if (!FLOWS[tool]) return;

	function render() {
		while (out.firstChild) out.removeChild(out.firstChild);
		FLOWS[tool]().forEach(function (n) { out.appendChild(n); });
	}

	function buildShareUrl() {
		var q = new URLSearchParams();
		fields.forEach(function (f) {
			var v = String(f.value || '').trim();
			if (v) q.set(f.name, v.slice(0, 800));
		});
		var qs = q.toString();
		return location.origin + location.pathname + (qs ? '?' + qs : '');
	}

	var initQ = new URLSearchParams(location.search);
	fields.forEach(function (f) {
		if (!initQ.has(f.name)) return;
		var v = initQ.get(f.name).slice(0, 800);
		if (f.tagName === 'SELECT') {
			var ok = Array.prototype.some.call(f.options, function (o) { return o.value === v; });
			if (ok) f.value = v;
		} else {
			f.value = v;
		}
	});

	form.addEventListener('input', render);
	form.addEventListener('change', render);
	form.addEventListener('submit', function (e) { e.preventDefault(); render(); });

	var shareBtn = document.getElementById('agy-w162-share');
	if (shareBtn) shareBtn.addEventListener('click', function () {
		var u = buildShareUrl();
		if (navigator.share) {
			navigator.share({ title: document.title, text: document.title + ' — 내 증상 진단 결과', url: u }).catch(function () {});
		} else if (navigator.clipboard && navigator.clipboard.writeText) {
			navigator.clipboard.writeText(u).then(function () { say('현재 진단 조건 링크를 복사했습니다. 카카오톡이나 메모장에 붙여 넣으세요.'); }, function () { say(u); });
		} else { say(u); }
	});

	var printBtn = document.getElementById('agy-w162-print');
	if (printBtn) printBtn.addEventListener('click', function () { window.print(); });

	render();
})();
