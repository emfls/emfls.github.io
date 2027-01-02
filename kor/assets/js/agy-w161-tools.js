/* Wave 161 AGY Pure DOM + Local HTML5 Canvas Engine (agy-w161-, innerHTML 0건, 서버 업로드 0바이트) */
(function () {
	'use strict';
	var form = document.getElementById('agy-w161-form');
	if (!form) return;
	var tool = form.getAttribute('data-tool');
	var out = document.getElementById('agy-w161-out');
	var msg = document.getElementById('agy-w161-msg');
	var topSummary = document.getElementById('agy-w161-top-summary');
	var fields = Array.prototype.slice.call(form.querySelectorAll('[name]'));

	var uploadedImg = null;
	var maskRects = [
		{ x: 0.44, y: 0.41, w: 0.44, h: 0.11 },
		{ x: 0.10, y: 0.59, w: 0.72, h: 0.11 }
	];
	var dragStart = null;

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
	function addMonths(d, m) {
		var r = new Date(d.getFullYear(), d.getMonth() + m, 1);
		var maxD = new Date(r.getFullYear(), r.getMonth() + 1, 0).getDate();
		r.setDate(Math.min(d.getDate(), maxD));
		return r;
	}
	function addDays(d, days) {
		return new Date(d.getTime() + days * 86400000);
	}
	function el(tag, cls, text) {
		var e = document.createElement(tag);
		if (cls) e.className = cls;
		if (text !== undefined && text !== null) e.textContent = String(text);
		return e;
	}
	function makeTable(rows, head) {
		var t = el('table', 'agy-w161-t');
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
		var box = el('div', 'agy-w161-doc-head');
		box.appendChild(el('div', 'agy-w161-doc-title', title));
		if (subtitle) box.appendChild(el('div', 'agy-w161-doc-sub', subtitle));
		return box;
	}
	function clauseList(items) {
		var ol = el('ol', 'agy-w161-clauses');
		items.forEach(function (it) { ol.appendChild(el('li', '', it)); });
		return ol;
	}
	function checkGrid(items) {
		return makeTable(items.map(function (x) { return ['□ 확인', x[0], x[1]]; }), ['점검', '항목', '확인 기준']);
	}
	function signBox(leftRole, leftName, rightRole, rightName, dateStr) {
		var wrap = el('div', 'agy-w161-sign');
		wrap.appendChild(el('p', 'agy-w161-date', '작성·확인일: ' + (dateStr || '2027년 __월 __일')));
		wrap.appendChild(makeTable([
			[leftRole, blank(leftName) + '   (서명 또는 인)'],
			[rightRole, blank(rightName) + '   (서명 또는 인)']
		]));
		return wrap;
	}
	function say(t) {
		if (msg) msg.textContent = t;
	}
	function updateTopSummary(vals) {
		if (!topSummary || !vals || !vals.length) return;
		var tds = topSummary.querySelectorAll('td[data-sum]');
		vals.forEach(function (val, idx) {
			if (tds[idx]) tds[idx].textContent = val;
		});
	}
	function downloadCanvas(cv, filename, mime, quality) {
		var dataUrl = cv.toDataURL(mime || 'image/jpeg', quality || 0.92);
		var a = document.createElement('a');
		a.href = dataUrl;
		a.download = filename;
		document.body.appendChild(a);
		a.click();
		document.body.removeChild(a);
		say(filename + ' 파일을 기기에 즉시 저장했습니다 (서버 전송 0바이트).');
	}

	var TOOLS = {
		/* (1) 증명사진·여권사진·반명함 규격(3.5x4.5cm) 자르기 & 4x6 인화판 즉시 생성기 */
		id_photo: function () {
			var preset = $('preset') || 'passport';
			var zoom = (num('zoom') || 110) / 100;
			var offX = snum('offx') || 0;
			var offY = snum('offy') || 0;
			var showGuide = $('guide') !== '숨김 (최종 저장·인쇄용 깔끔 화면)';

			var spec = preset === 'half'
				? { label: '반명함·이력서 (3.0×4.0cm)', w: 354, h: 472, cols: 4, rows: 2, headMin: 0.70, headMax: 0.80 }
				: (preset === 'usvisa'
					? { label: '미국비자 정사각 (5.1×5.1cm)', w: 600, h: 600, cols: 2, rows: 1, headMin: 0.50, headMax: 0.69 }
					: { label: '여권·주민등록증·운전면허 (3.5×4.5cm)', w: 413, h: 531, cols: 4, rows: 2, headMin: 3.2 / 4.5, headMax: 3.6 / 4.5 });

			// Single cropped photo canvas (clean without guide lines for export)
			var cleanCv = document.createElement('canvas');
			cleanCv.width = spec.w;
			cleanCv.height = spec.h;
			var cctx = cleanCv.getContext('2d');
			cctx.fillStyle = '#ffffff';
			cctx.fillRect(0, 0, spec.w, spec.h);

			if (uploadedImg) {
				var scale = Math.max(spec.w / uploadedImg.width, spec.h / uploadedImg.height) * zoom;
				var dw = uploadedImg.width * scale;
				var dh = uploadedImg.height * scale;
				var dx = (spec.w - dw) / 2 + (offX / 100) * spec.w * 0.5;
				var dy = (spec.h - dh) / 2 + (offY / 100) * spec.h * 0.5;
				cctx.drawImage(uploadedImg, dx, dy, dw, dh);
			} else {
				// Clean portrait silhouette sample
				cctx.fillStyle = '#f8fafc';
				cctx.fillRect(0, 0, spec.w, spec.h);
				cctx.fillStyle = '#cbd5e1';
				cctx.beginPath();
				cctx.ellipse(spec.w / 2 + offX, spec.h * 0.43 + offY, spec.w * 0.25 * zoom, spec.h * 0.29 * zoom, 0, 0, Math.PI * 2);
				cctx.fill();
				cctx.beginPath();
				cctx.ellipse(spec.w / 2 + offX, spec.h * 1.02 + offY, spec.w * 0.46 * zoom, spec.h * 0.30 * zoom, 0, Math.PI, 0);
				cctx.fill();
				cctx.fillStyle = '#475569';
				cctx.font = 'bold 18px system-ui, sans-serif';
				cctx.textAlign = 'center';
				cctx.fillText('내 사진 선택 시 즉시 반영', spec.w / 2, spec.h * 0.45);
			}

			// Preview canvas (shows optional crown-to-chin guide overlay)
			var prevCv = document.createElement('canvas');
			prevCv.width = spec.w;
			prevCv.height = spec.h;
			prevCv.className = 'agy-w161-canvas';
			prevCv.style.maxWidth = '210px';
			var pctx = prevCv.getContext('2d');
			pctx.drawImage(cleanCv, 0, 0);
			if (showGuide) {
				pctx.strokeStyle = '#16a34a';
				pctx.lineWidth = 2;
				pctx.setLineDash([6, 4]);
				var crownY = Math.round(spec.h * 0.10);
				var chinY = Math.round(crownY + spec.h * ((spec.headMin + spec.headMax) / 2));
				pctx.beginPath();
				pctx.moveTo(20, crownY); pctx.lineTo(spec.w - 20, crownY);
				pctx.moveTo(20, chinY); pctx.lineTo(spec.w - 20, chinY);
				pctx.moveTo(spec.w / 2, 10); pctx.lineTo(spec.w / 2, spec.h - 10);
				pctx.stroke();
				pctx.setLineDash([]);
				pctx.fillStyle = 'rgba(22,163,74,0.88)';
				pctx.font = 'bold 13px system-ui, sans-serif';
				pctx.fillText('정수리 상단 기준선', 24, crownY - 6);
				pctx.fillText('턱 끝 기준선 (3.2~3.6cm)', 24, chinY + 16);
			}

			// 4x6 inch @ 300dpi = 1800 x 1200 sheet canvas
			var sheetCv = document.createElement('canvas');
			sheetCv.width = 1800;
			sheetCv.height = 1200;
			var sctx = sheetCv.getContext('2d');
			sctx.fillStyle = '#ffffff';
			sctx.fillRect(0, 0, 1800, 1200);
			var gap = 24;
			var totalW = spec.cols * spec.w + (spec.cols - 1) * gap;
			var totalH = spec.rows * spec.h + (spec.rows - 1) * gap;
			var startX = Math.round((1800 - totalW) / 2);
			var startY = Math.round((1200 - totalH) / 2);
			sctx.strokeStyle = '#94a3b8';
			sctx.lineWidth = 1;
			for (var r = 0; r < spec.rows; r++) {
				for (var c = 0; c < spec.cols; c++) {
					var px = startX + c * (spec.w + gap);
					var py = startY + r * (spec.h + gap);
					sctx.drawImage(cleanCv, px, py);
					sctx.strokeRect(px - 1, py - 1, spec.w + 2, spec.h + 2);
				}
			}

			var countOnSheet = spec.cols * spec.rows;
			updateTopSummary([
				spec.label + ' (' + spec.w + '×' + spec.h + 'px · 300dpi)',
				'4×6인치(10×15cm) 인화판 1장에 총 ' + countOnSheet + '매 자동 배열',
				'100% 브라우저 로컬 처리 (사진 서버 업로드 0바이트)'
			]);

			var wrap = el('div', 'agy-w161-canvas-wrap');
			wrap.appendChild(prevCv);
			var bar = el('div', 'google-anno-skip agy-w161-bar agy-w161-noprint');
			var btnSingle = el('button', 'agy-w161-btn-dl', '온라인 제출용 단건 JPG 다운로드 (' + spec.w + '×' + spec.h + 'px)');
			btnSingle.type = 'button';
			btnSingle.addEventListener('click', function () {
				downloadCanvas(cleanCv, 'id-photo-' + spec.w + 'x' + spec.h + '.jpg', 'image/jpeg', 0.92);
			});
			var btnSheet = el('button', 'agy-w161-btn-dl', '편의점·키오스크 4×6인치 인화판(' + countOnSheet + '매) JPG 다운로드');
			btnSheet.type = 'button';
			btnSheet.addEventListener('click', function () {
				downloadCanvas(sheetCv, 'id-photo-4x6-sheet-' + countOnSheet + 'up.jpg', 'image/jpeg', 0.95);
			});
			bar.appendChild(btnSingle);
			bar.appendChild(btnSheet);

			return [
				docHeader(spec.label + ' 규격 재단 & 4×6 인화판 미리보기', '녹색 점선은 미리보기 전용이며 다운로드 파일에는 찍히지 않습니다.'),
				wrap,
				bar,
				makeTable([
					['온라인 파일 규격', spec.w + ' × ' + spec.h + ' 픽셀 (300dpi JPG · 외교부 온라인 여권 500KB 이하 적합)'],
					['4×6 인화지 배열', '1800 × 1200 픽셀 1장에 정배율 ' + countOnSheet + '매 + 회색 재단선 포함 (인화소에서 "페이퍼 풀/여백 없음" 선택)']
				])
			];
		},

		/* (2) 영수증·계약서·신분증 이미지 개인정보 모자이크/블러 마스킹 도구 */
		privacy_mask: function () {
			var mode = $('maskmode') || '완전 불투명 블랙박스 (복원 100% 불가능 · 관공서/금융 권장)';
			var strength = num('strength') || 18;
			var wmText = $('watermark');

			var cv = document.createElement('canvas');
			var cw = uploadedImg ? Math.min(1000, uploadedImg.width) : 680;
			var ch = uploadedImg ? Math.round(uploadedImg.height * (cw / uploadedImg.width)) : 420;
			cv.width = cw;
			cv.height = ch;
			cv.className = 'agy-w161-canvas';
			var ctx = cv.getContext('2d');

			if (uploadedImg) {
				ctx.drawImage(uploadedImg, 0, 0, cw, ch);
			} else {
				ctx.fillStyle = '#f8fafc';
				ctx.fillRect(0, 0, cw, ch);
				ctx.strokeStyle = '#64748b';
				ctx.lineWidth = 3;
				ctx.strokeRect(16, 16, cw - 32, ch - 32);
				ctx.fillStyle = '#0f172a';
				ctx.font = 'bold 26px system-ui, sans-serif';
				ctx.fillText('신분증 · 계약서 · 영수증 사본 (샘플 화면)', 42, 74);
				ctx.font = '20px system-ui, sans-serif';
				ctx.fillStyle = '#334155';
				ctx.fillText('성명: 홍길동 (화면에서 마우스/손가락 드래그로 가림 영역 추가)', 42, 135);
				ctx.fillText('주민등록번호: 900101 - 1234567', 42, 198);
				ctx.fillText('주소·계좌번호: 서울특별시 마포구 ○○로 123-45 (110-123-456789)', 42, 272);
				ctx.fillText('발급일자: 2027. 01. 02.', 42, 345);
			}

			// Apply each normalized mask rectangle
			maskRects.forEach(function (r) {
				var rx = Math.max(0, Math.round(r.x * cw));
				var ry = Math.max(0, Math.round(r.y * ch));
				var rw = Math.min(cw - rx, Math.max(8, Math.round(r.w * cw)));
				var rh = Math.min(ch - ry, Math.max(8, Math.round(r.h * ch)));
				if (mode.indexOf('블랙박스') >= 0) {
					ctx.fillStyle = '#0f172a';
					ctx.fillRect(rx, ry, rw, rh);
				} else if (mode.indexOf('모자이크') >= 0) {
					var blk = Math.max(6, strength);
					for (var y = ry; y < ry + rh; y += blk) {
						for (var x = rx; x < rx + rw; x += blk) {
							var d = ctx.getImageData(Math.min(cw - 1, x + 2), Math.min(ch - 1, y + 2), 1, 1).data;
							ctx.fillStyle = 'rgb(' + d[0] + ',' + d[1] + ',' + d[2] + ')';
							ctx.fillRect(x, y, Math.min(blk, rx + rw - x), Math.min(blk, ry + rh - y));
						}
					}
				} else {
					// Soft white-out / frosted blur bar
					ctx.save();
					if ('filter' in ctx) {
						var tmp = document.createElement('canvas');
						tmp.width = rw; tmp.height = rh;
						var tctx = tmp.getContext('2d');
						tctx.filter = 'blur(' + Math.max(6, Math.round(strength / 2)) + 'px)';
						tctx.drawImage(cv, rx, ry, rw, rh, 0, 0, rw, rh);
						ctx.drawImage(tmp, rx, ry);
					}
					ctx.fillStyle = 'rgba(203,213,225,0.55)';
					ctx.fillRect(rx, ry, rw, rh);
					ctx.restore();
				}
			});

			if (wmText) {
				ctx.save();
				ctx.translate(cw / 2, ch / 2);
				ctx.rotate(-Math.PI / 8);
				ctx.fillStyle = 'rgba(185, 28, 28, 0.24)';
				ctx.font = 'bold ' + Math.max(18, Math.round(cw / 24)) + 'px system-ui, sans-serif';
				ctx.textAlign = 'center';
				ctx.fillText(wmText, 0, -24);
				ctx.fillText(wmText, 0, 36);
				ctx.restore();
			}

			// Drag-to-add mask rectangle support (mouse & touch)
			function getNormPos(ev) {
				var rect = cv.getBoundingClientRect();
				return {
					x: Math.max(0, Math.min(1, (ev.clientX - rect.left) / rect.width)),
					y: Math.max(0, Math.min(1, (ev.clientY - rect.top) / rect.height))
				};
			}
			cv.addEventListener('pointerdown', function (ev) {
				dragStart = getNormPos(ev);
			});
			cv.addEventListener('pointerup', function (ev) {
				if (!dragStart) return;
				var end = getNormPos(ev);
				var x1 = Math.min(dragStart.x, end.x), y1 = Math.min(dragStart.y, end.y);
				var w = Math.max(0.06, Math.abs(end.x - dragStart.x));
				var h = Math.max(0.05, Math.abs(end.y - dragStart.y));
				maskRects.push({ x: x1, y: y1, w: w, h: h });
				dragStart = null;
				render();
			});

			updateTopSummary([
				'적용 마스킹 영역 ' + maskRects.length + '곳 · ' + mode.split(' ')[0],
				wmText ? ('재사용 방지 워터마크 삽입: "' + wmText.slice(0, 18) + '"') : '워터마크 미삽입 (문구 입력 시 대각선 스탬프 자동 표시)',
				'외부 서버 업로드 0바이트 (브라우저 메모리 단독 처리)'
			]);

			var wrap = el('div', 'agy-w161-canvas-wrap');
			wrap.appendChild(cv);
			var bar = el('div', 'google-anno-skip agy-w161-bar agy-w161-noprint');
			var undoBtn = el('button', 'agy-w161-btn-sub', '마지막 가림 영역 1개 되돌리기 (Undo)');
			undoBtn.type = 'button';
			undoBtn.addEventListener('click', function () { maskRects.pop(); render(); });
			var clearBtn = el('button', 'agy-w161-btn-sub', '가림 영역 전체 지우고 직접 드래그하기');
			clearBtn.type = 'button';
			clearBtn.addEventListener('click', function () { maskRects = []; render(); });
			var dlBtn = el('button', 'agy-w161-btn-dl', '개인정보 마스킹 완료 PNG 이미지 즉시 다운로드');
			dlBtn.type = 'button';
			dlBtn.addEventListener('click', function () { downloadCanvas(cv, 'masked-safe-document-2027.png', 'image/png'); });
			bar.appendChild(dlBtn);
			bar.appendChild(undoBtn);
			bar.appendChild(clearBtn);

			return [
				docHeader('신분증·계약서·영수증 로컬 마스킹 캔버스 (이미지 위를 드래그하면 즉시 가려집니다)', 'AI 복원 공격 방어를 위해 주민번호 뒷자리·면허번호는 [완전 불투명 블랙박스]를 권장합니다.'),
				wrap,
				bar
			];
		},

		/* (3) 경조사 맞춤 인사말 & 봉투 한자/한글 표기 미리보기 생성기 */
		envelope_maker: function () {
			var occasion = $('occasion') || '결혼 축의금 (祝結婚 · 축 결혼)';
			var scriptMode = $('scriptmode') || '정통 한자 표기 (권장 표준)';
			var relation = $('relation') || '직장 동료·선후배·일반 지인';
			var senderOrg = $('org') || '한빛컴퍼니';
			var senderName = $('sender') || '홍 길 동';

			var map = {
				'결혼 축의금 (祝結婚 · 축 결혼)': {
					hanja: '祝 結 婚', hangul: '축 결 혼', subHanja: '(신부 측 정중 표기: 祝 華 婚)',
					amtGuide: '미참석 5~10만 원 / 본인 참석(일반 식장) 10만 원 / 호텔 식장·각별한 사이 15~30만 원+',
					msgs: [
						'두 분의 아름다운 앞날과 새로운 출발을 진심으로 축하드립니다. 늘 건강과 행복이 가득한 가정 이루시길 바랍니다.',
						'결혼을 진심으로 축하드리며, 부득이 직접 자리해 축하드리지 못해 아쉬운 마음을 봉투에 담아 전합니다. 늘 행복하세요!',
						'서로 아끼고 존중하며 웃음꽃이 끊이지 않는 따뜻한 가정이 되기를 온 마음으로 응원합니다.'
					]
				},
				'장례 부의금 (賻儀 · 삼가 조의를 표합니다)': {
					hanja: '賻  儀', hangul: '부  의', subHanja: '(별도 표준: 謹 弔 · 追 慕)',
					amtGuide: '일반 지인·동료 5~10만 원 / 직속 팀·친밀한 지인 10~20만 원 / 홀수 금액(3·5·7·10만, 10만 이상 짝수 통용)',
					msgs: [
						'삼가 고인의 명복을 빌며, 큰 슬픔을 겪으신 유가족분들께 깊은 위로의 말씀을 올립니다.',
						'직접 찾아뵙고 조문드리지 못해 송구한 마음입니다. 부디 슬픔을 이겨내시고 평안을 찾으시길 기원합니다.',
						'뜻밖의 비보에 애통한 마음을 금할 길이 없습니다. 고인께서 평안히 영면하시기를 진심으로 기도합니다.'
					]
				},
				'설·추석 명절 부모님 용돈·감사': {
					hanja: '謹 賀', hangul: '늘 건강하세요', subHanja: '(한글 효도 문구: 사랑합니다 · 감사합니다)',
					amtGuide: '양가 부모님 각 20~50만 원 / 조부모님·어르신 10~30만 원 (양가 동일 금액 원칙 권장)',
					msgs: [
						'언제나 든든하게 지켜주시는 부모님 은혜에 깊이 감사드립니다. 올 한 해도 늘 건강하시고 웃는 날만 가득하세요!',
						'자주 찾아뵙지 못해도 마음만은 늘 부모님 곁에 있습니다. 맛있는 것 드시고 따뜻하고 풍성한 명절 보내세요.'
					]
				},
				'승진·영전·개업 축하 (祝昇進 · 祝發展)': {
					hanja: '祝 昇 進', hangul: '축 승 진', subHanja: '(개업·창업 표기: 祝 發 展 · 祝 開 業)',
					amtGuide: '화분·난 선물 5~10만 원 (공직자 등은 청탁금지법 화환·선물 한도 확인 필수)',
					msgs: [
						'그동안의 노고와 열정이 빛나는 결실로 이어진 승진을 진심으로 축하드립니다. 더 큰 도약과 건승을 기원합니다!',
						'새로운 출발과 개업을 진심으로 축하드리며, 번창과 무궁한 발전이 늘 함께하시기를 응원합니다.'
					]
				}
			};
			var cfg = map[occasion] || map['결혼 축의금 (祝結婚 · 축 결혼)'];
			var frontWord = scriptMode.indexOf('한자') >= 0 ? cfg.hanja : cfg.hangul;
			var isFuneral = occasion.indexOf('장례') >= 0;

			// Render clean front & back envelope preview on Canvas
			var cv = document.createElement('canvas');
			cv.width = 640;
			cv.height = 380;
			cv.className = 'agy-w161-canvas';
			var ctx = cv.getContext('2d');
			ctx.fillStyle = '#f1f5f9';
			ctx.fillRect(0, 0, 640, 380);

			function drawEnv(x, title, isFront) {
				ctx.fillStyle = '#ffffff';
				ctx.strokeStyle = isFuneral ? '#334155' : '#9a3412';
				ctx.lineWidth = 2;
				ctx.fillRect(x, 34, 240, 326);
				ctx.strokeRect(x, 34, 240, 326);
				ctx.fillStyle = '#475569';
				ctx.font = 'bold 14px system-ui, sans-serif';
				ctx.textAlign = 'center';
				ctx.fillText(title, x + 120, 22);
				if (isFront) {
					ctx.fillStyle = '#0f172a';
					var chars = frontWord.split(/\s+/);
					ctx.font = 'bold ' + (chars.length > 3 ? '24px' : '38px') + ' serif';
					chars.forEach(function (ch, i) {
						ctx.fillText(ch, x + 120, 120 + i * (chars.length > 3 ? 32 : 56));
					});
				} else {
					// Back flap + bottom-left vertical sender name
					ctx.strokeStyle = '#cbd5e1';
					ctx.beginPath();
					ctx.moveTo(x, 34); ctx.lineTo(x + 120, 110); ctx.lineTo(x + 240, 34);
					ctx.moveTo(x + 120, 110); ctx.lineTo(x + 120, 360);
					ctx.stroke();
					ctx.fillStyle = '#334155';
					ctx.font = '15px serif';
					var orgChars = senderOrg.replace(/\s+/g, '').slice(0, 8).split('');
					orgChars.forEach(function (ch, i) {
						ctx.fillText(ch, x + 46, 175 + i * 20);
					});
					ctx.fillStyle = '#0f172a';
					ctx.font = 'bold 22px serif';
					var nmChars = senderName.replace(/\s+/g, '').slice(0, 5).split('');
					nmChars.forEach(function (ch, i) {
						ctx.fillText(ch, x + 82, 215 + i * 32);
					});
				}
			}
			drawEnv(50, '[앞면 중앙 표기]', true);
			drawEnv(350, '[뒷면 좌측 하단 성명]', false);

			updateTopSummary([
				'봉투 앞면 정중앙: [' + frontWord + '] ' + cfg.subHanja,
				'뒷면 좌측 하단 세로 표기: ' + (senderOrg ? senderOrg + ' ' : '') + senderName,
				'관계별 통상 예우 기준: ' + cfg.amtGuide
			]);

			var wrap = el('div', 'agy-w161-canvas-wrap');
			wrap.appendChild(cv);
			var greetRows = cfg.msgs.map(function (m, i) { return ['문구 ' + (i + 1), m]; });
			var copyBar = el('div', 'google-anno-skip agy-w161-bar agy-w161-noprint');
			cfg.msgs.forEach(function (m, i) {
				var b = el('button', 'agy-w161-btn-dl', '인사말 ' + (i + 1) + '번 원클릭 복사하기');
				b.type = 'button';
				b.addEventListener('click', function () {
					if (navigator.clipboard) {
						navigator.clipboard.writeText(m).then(function () { say((i + 1) + '번 인사말을 복사했습니다. 카톡이나 문자에 바로 붙여 넣으세요.'); });
					} else { say(m); }
				});
				copyBar.appendChild(b);
			});

			return [
				docHeader(occasion + ' — 봉투 앞·뒷면 표준 표기 및 맞춤 인사말', '대상 관계: ' + relation),
				wrap,
				makeTable([['통상 금액·예절 참고', cfg.amtGuide]].concat(greetRows)),
				copyBar
			];
		},

		/* (4) 블로그 대표이미지·유튜브 썸네일·OG 이미지(1200x630) 텍스트 오버레이 즉시 생성기 */
		og_thumbnail: function () {
			var sizeCode = $('ogsize') || '1200x630';
			var theme = $('theme') || '딥네이비 비즈니스 (고신뢰 금융·IT)';
			var badge = $('badge') || '2027 최신 실전 가이드';
			var mainTitle = $('headline') || '프리랜서 원천징수 2.2% 계산법\n실수령액 1분 완벽 정리';
			var subTitle = $('subline') || '개정 소득세법 지급일 기준 · 홈택스 체크리스트';
			var dimPct = num('dim') || 55;

			var dims = sizeCode === '1080x1080' ? [1080, 1080] : (sizeCode === '1280x720' ? [1280, 720] : [1200, 630]);
			var cw = dims[0], ch = dims[1];

			var cv = document.createElement('canvas');
			cv.width = cw;
			cv.height = ch;
			cv.className = 'agy-w161-canvas';
			var ctx = cv.getContext('2d');

			var palettes = {
				'딥네이비 비즈니스 (고신뢰 금융·IT)': ['#0f172a', '#1e3a8a', '#38bdf8'],
				'에메랄드 세무·법무 (깔끔 가독성)': ['#064e3b', '#0f766e', '#34d399'],
				'선셋 코랄 라이프·여행 (고클릭 CTR)': ['#7c2d12', '#be123c', '#fbbf24'],
				'차콜 미니멀 화이트 (깔끔 블로그)': ['#18181b', '#3f3f46', '#a78bfa']
			};
			var pal = palettes[theme] || palettes['딥네이비 비즈니스 (고신뢰 금융·IT)'];

			if (uploadedImg) {
				var sc = Math.max(cw / uploadedImg.width, ch / uploadedImg.height);
				var dw = uploadedImg.width * sc, dh = uploadedImg.height * sc;
				ctx.drawImage(uploadedImg, (cw - dw) / 2, (ch - dh) / 2, dw, dh);
				ctx.fillStyle = 'rgba(15, 23, 42, ' + Math.min(0.9, dimPct / 100) + ')';
				ctx.fillRect(0, 0, cw, ch);
			} else {
				var grd = ctx.createLinearGradient(0, 0, cw, ch);
				grd.addColorStop(0, pal[0]);
				grd.addColorStop(1, pal[1]);
				ctx.fillStyle = grd;
				ctx.fillRect(0, 0, cw, ch);
			}

			// Accent frame & badge
			var pad = Math.round(cw * 0.07);
			ctx.fillStyle = pal[2];
			ctx.fillRect(pad, pad, 140, 8);
			ctx.font = 'bold ' + Math.round(cw * 0.028) + 'px system-ui, -apple-system, sans-serif';
			ctx.fillText(badge, pad, pad + Math.round(cw * 0.055));

			// Multi-line headline
			ctx.fillStyle = '#ffffff';
			var hFontSize = Math.round(cw * (sizeCode === '1080x1080' ? 0.068 : 0.058));
			ctx.font = '800 ' + hFontSize + 'px system-ui, -apple-system, sans-serif';
			var tLines = mainTitle.split('\n').slice(0, 3);
			var baseY = Math.round(ch * 0.44);
			tLines.forEach(function (ln, idx) {
				ctx.fillText(ln, pad, baseY + idx * Math.round(hFontSize * 1.28), cw - pad * 2);
			});

			// Subtitle
			ctx.fillStyle = '#e2e8f0';
			ctx.font = '600 ' + Math.round(cw * 0.026) + 'px system-ui, -apple-system, sans-serif';
			ctx.fillText(subTitle, pad, ch - pad, cw - pad * 2);

			updateTopSummary([
				'출력 규격: ' + cw + ' × ' + ch + 'px (' + (sizeCode === '1200x630' ? 'OG·티스토리 1.91:1 표준' : (sizeCode === '1080x1080' ? '네이버 블로그 1:1 대표썸네일' : '유튜브 16:9 풀HD')) + ')',
				'초경량 WebP 및 고화질 PNG 듀얼 저장 지원',
				'외부 폰트·서버 전송 없이 0.1초 로컬 렌더링'
			]);

			var wrap = el('div', 'agy-w161-canvas-wrap');
			wrap.appendChild(cv);
			var bar = el('div', 'google-anno-skip agy-w161-bar agy-w161-noprint');
			var btnWebp = el('button', 'agy-w161-btn-dl', 'SEO 초경량 WebP 다운로드 (' + cw + '×' + ch + ')');
			btnWebp.type = 'button';
			btnWebp.addEventListener('click', function () {
				downloadCanvas(cv, 'thumbnail-' + cw + 'x' + ch + '.webp', 'image/webp', 0.88);
			});
			var btnPng = el('button', 'agy-w161-btn-dl', '고화질 무손실 PNG 다운로드 (' + cw + '×' + ch + ')');
			btnPng.type = 'button';
			btnPng.addEventListener('click', function () {
				downloadCanvas(cv, 'thumbnail-' + cw + 'x' + ch + '.png', 'image/png');
			});
			bar.appendChild(btnWebp);
			bar.appendChild(btnPng);

			return [
				docHeader('썸네일·OG 대표이미지 실시간 미리보기 (' + cw + '×' + ch + 'px)', '배경 이미지를 직접 선택하면 반투명 암막 위에 가독성 높은 제목이 합성됩니다.'),
				wrap,
				bar
			];
		},

		/* (5) 상가 권리금 계약서·시설양도양수 목록표 & 권리금 회수기회 보호 체크리스트 */
		key_money: function () {
			var leaseEnd = day($('leaseend')) || day('2027-07-31');
			var keyTotal = num('keytotal') || 45000000;
			var downPay = num('downpay') || 4500000;
			var taxWay = $('taxway') || '기타소득 8.8% 원천징수 (60% 필요경비 공제 표준)';
			var handoverD = blank($('handover'), '2027-06-30');
			var facList = lines('facilities').filter(function (r) { return r[0]; });
			if (!facList.length) {
				facList = [
					['천장형 냉난방기 2대', '정상작동 확인', '포함'],
					['업소용 냉장·냉동 테이블 및 제빙기', '자체 소유(렌탈 아님)', '포함'],
					['POS 단말기·키오스크', '약정 승계 여부 확인', '별도승계']
				];
			}

			var protStart = addMonths(leaseEnd, -6);
			var claimExpire = addMonths(leaseEnd, 36); // 종료 후 3년 소멸시효
			var balance = Math.max(0, keyTotal - downPay);

			// 권리금 세금 계산: 기타소득은 총액의 60% 의제필요경비 제외 후 40% 과세표준에 22%(8.8% 총액대비) 원천징수 + 세금계산서 부가세 10%
			var vatAmt = Math.round(keyTotal * 0.10);
			var withhold88 = Math.floor(keyTotal * 0.088 / 10) * 10;
			var netTransfer = taxWay.indexOf('8.8%') >= 0
				? ('양수인이 부가세 ' + won(vatAmt) + ' 가산 지급하되 기타소득 원천징수 8.8%(' + won(withhold88) + ') 공제·신고')
				: '포괄양수도 요건 충족 여부 및 세무사 세금계산서 발행 기준 별도 확정';

			updateTopSummary([
				'권리금 보호기간(상임법 제10조의4): ' + fmtDate(protStart) + ' ~ ' + fmtDate(leaseEnd),
				'총 권리금 ' + won(keyTotal) + ' (계약금 ' + won(downPay) + ' / 잔금 ' + won(balance) + ')',
				'필수 특약: 건물주 신규 임대차 불성립 시 계약금 100% 즉시 반환 내장'
			]);

			return [
				docHeader('상가 영업·시설 권리금 양도양수 표준계약서 및 비품목록표', '점포 소재지: ' + blank($('addr'), '서울특별시 ○○구 ○○로 00, 1층 ○○호')),
				makeTable([
					['양도인 (기존 임차인·갑)', blank($('seller'), '김양도'), '양수인 (신규 임차인·을)', blank($('buyer'), '이양수')],
					['권리금 총액 (부가세 별도)', won(keyTotal), '계약금 / 잔금(' + handoverD + ')', won(downPay) + ' / ' + won(balance)],
					['임대차 만료 / 보호기간', fmtDate(leaseEnd) + ' (만료 6개월 전 ' + fmtDate(protStart) + '~)', '세무·원천징수 기준', netTransfer]
				]),
				makeTable(facList.map(function (r, i) { return [String(i + 1), r[0], r[1] || '정상', r[2] || '양도포함']; }), ['No', '양도 시설·집기 품목', '상태·소유권(렌탈유무)', '구분']),
				clauseList([
					'제1조(필수 해제조건 — 신규 임대차 연계 보호) 본 권리금 계약은 양수인(을)과 건물 임대인 간의 신규 상가임대차계약이 정상 체결되는 것을 효력 조건으로 한다. 양수인의 귀책 없이 임대인의 거절 또는 현저한 고액 차임 요구로 신규 임대차계약이 불성립할 경우 본 권리금 계약은 무효로 하고 갑은 수령한 계약금 ' + won(downPay) + '을 즉시 전액 반환한다.',
					'제2조(렌탈·할부 및 행정처분 고지) 갑은 위 시설 목록 중 정수기·포스기·간판 등 미완납 할부·렌탈 승계 품목과 영업정지 등 행정처분 승계 사유가 없음을 보증하며, 인도일(' + handoverD + ')까지의 공과금·관리비를 전액 정산한다.',
					'제3조(경업금지 및 권리금 보호 협조) 상법 제41조 취지 및 당사자 합의에 따라 갑은 동종 업종 인근 재개업 제한 약정을 준수하며, 임대인의 정당한 사유 없는 방해 시 상가건물 임대차보호법 제10조의4 손해배상 청구권(종료 후 3년 이내, ' + fmtDate(claimExpire) + '까지) 보전을 위한 증빙에 상호 협조한다.'
				]),
				signBox('양도인 (기존 임차인)', $('seller'), '양수인 (신규 임차인)', $('buyer'), fmtDate(new Date()))
			];
		},

		/* (6) 소규모 사업장 연차휴가 사용촉진 통보서·휴가신청서·사유서 통합 PDF */
		annual_leave: function () {
			var docKind = $('leavekind') || '1차 연차유급휴가 사용촉진 서면 통보서 (만료 6개월 전)';
			var expireD = day($('expiredate')) || day('2027-12-31');
			var totalLeave = num('totalleave') || 15;
			var usedLeave = num('usedleave') || 4.5;
			var reqPeriod = blank($('reqperiod'), '2027-08-02 ~ 2027-08-06 (5일간)');
			var reasonDetail = blank($('reason'), '하계 정기 연차 사용 (또는 업무 착오 경위 및 재발 방지 대책 보고)');

			var remainLeave = Math.max(0, +(totalLeave - usedLeave).toFixed(1));
			var stage1Start = addMonths(expireD, -6);
			stage1Start = addDays(stage1Start, 1); // 예: 12/31 만료 시 7/1 ~ 7/10
			var stage1End = addDays(stage1Start, 9);
			var stage2Deadline = addMonths(expireD, -2);

			updateTopSummary([
				'미사용 잔여 연차: ' + remainLeave + '일 (발생 ' + totalLeave + '일 - 기사용 ' + usedLeave + '일)',
				'1차 서면촉구 법정기간: ' + fmtDate(stage1Start) + ' ~ ' + fmtDate(stage1End) + ' (10일 이내)',
				'2차 직권지정 마지노선: ' + fmtDate(stage2Deadline) + '까지 서면 도달 필수'
			]);

			var nodes = [
				docHeader(docKind, '근로기준법 제60조·제61조(연차 유급휴가의 사용 촉진) 준수 서식'),
				makeTable([
					['대상 근로자 / 부서', blank($('emp'), '홍길동 대리') + ' / ' + blank($('dept'), '운영지원팀'), '사업장명', blank($('comp'), '(주)예시기업')],
					['연차 사용 만료기준일', fmtDate(expireD), '발생 / 사용 / 미사용 잔여', totalLeave + '일 / ' + usedLeave + '일 / ' + remainLeave + '일'],
					['1차 촉구 법정기한', fmtDate(stage1Start) + ' ~ ' + fmtDate(stage1End), '2차 사용시기 지정기한', fmtDate(stage2Deadline) + ' 이내'],
					['신청(지정) 일정 / 내용', reqPeriod, '세부 사유 · 비고', reasonDetail]
				])
			];

			if (docKind.indexOf('촉진') >= 0) {
				nodes.push(clauseList([
					'[1차 촉구 안내] 근로기준법 제61조 제1항 제1호에 따라 귀하의 미사용 연차유급휴가 일수(' + remainLeave + '일)를 서면 통지하오니, 본 통보를 받은 날로부터 10일 이내에 사용 예정 시기를 정하여 회사에 서면 제출해 주시기 바랍니다.',
					'[2차 시기 지정 및 수당 면제 고지] 기한 내 사용 시기를 통보하지 아니한 경우 회사가 만료 2개월 전(' + fmtDate(stage2Deadline) + ')까지 사용 시기를 지정·통보하며, 그럼에도 휴가를 사용하지 아니하면 미사용 연차휴가는 소멸하고 금전 보상 의무가 면제됩니다.',
					'[노무수령 거부 확인] 지정된 연차휴가일에 출근하더라도 회사는 명확한 노무수령 거부(퇴근 지시)를 시행함을 사전 안내드립니다.'
				]));
			} else {
				nodes.push(clauseList([
					'위 기재한 일정 및 사유로 [' + docKind + ']을(를) 제출하오며, 부재 중 긴급 연락망 유지 및 업무 대행 인수인계를 완료하였습니다.'
				]));
			}
			nodes.push(signBox('사업장 인사권자 확인', $('comp'), '대상 근로자 수령·신청 서명', $('emp'), fmtDate(new Date())));
			return nodes;
		},

		/* (7) 교통사고 경미접촉 합의서·주차뺑소니 목격자 제보요청서 즉시 PDF */
		accident_doc: function () {
			var mode = $('accmode') || '경미 접촉사고 미보험 개인 간 원만 합의서';
			var accWhen = blank($('accwhen'), '2027년 1월 2일 14시 30분경');
			var accWhere = blank($('accwhere'), '서울 ○○구 ○○아파트 지하 2층 B4구역 주차장');
			var carA = blank($('cara'), '123가 4567 (가해/보상 차량)');
			var carB = blank($('carb'), '345나 6789 (피해 차량)');
			var settleMoney = num('money') || 350000;
			var phone = blank($('phone'), '010-0000-0000');

			var isWitness = mode.indexOf('목격자') >= 0;
			updateTopSummary([
				mode,
				isWitness ? ('사례금 ' + won(settleMoney) + ' · 도로교통법 제54조① 물피도주 신고 병행') : ('현장 합의금 ' + won(settleMoney) + ' (물적할증 기준 200만 원 대비 보험 미접수 실익 구간)'),
				isWitness ? 'A4 인쇄 후 엘리베이터·주차 기둥 부착(관리사무소 승인 확인)' : '차후 추가 수리비·렌트비·대인접수 일체 청구 포기 조항 내장'
			]);

			if (isWitness) {
				return [
					docHeader('[제보 요청] 주차장 차량 파손 후 미조치(물피도주) 블랙박스·목격자를 찾습니다', '관리사무소 협조 및 관할 경찰서 교통조사계 접수 예정'),
					makeTable([
						['사고 발생 추정 일시', accWhen],
						['사고 발생 정확한 위치', accWhere],
						['피해 차량 번호 · 차종', carB + ' (파손 부위 확인)'],
						['제보 연락처 / 감사 사례', phone + ' / 결정적 영상 제보 시 사례금 ' + won(settleMoney)]
					]),
					clauseList([
						'위 시간대 인근에 주차하셨던 입주민·방문자 차량의 상시 블랙박스(주차 충격·모션 녹화) 메모리카드가 덮어쓰기 되기 전 확인을 간곡히 부탁드립니다.',
						'사고 당사자께서 직접 연락 주시면 보험 처리 또는 실비 합의로 원만히 종결하겠습니다(도로교통법 제54조 제1항 및 제156조 제10호에 따라 주·정차 차량 손괴 후 인적사항 미제공 시 20만 원 이하 벌금·범칙금 및 벌점 부과 대상).'
					])
				];
			}

			return [
				docHeader('교통사고(경미 접촉·물적 피해) 개인 간 민·형사 합의서', '사고 일시: ' + accWhen + ' · 장소: ' + accWhere),
				makeTable([
					['보상 당사자 (갑 · 차량번호)', blank($('namea'), '김갑수') + ' (' + carA + ')', '피해 당사자 (을 · 차량번호)', blank($('nameb'), '이을수') + ' (' + carB + ')'],
					['합의 보상 금액', won(settleMoney) + ' (계좌이체 영수 확인)', '합의 범위', '차량 수리비·미수선 수리비·대차료(렌트)·격락손해·대인 일체 포함']
				]),
				clauseList([
					'제1조(합의금 수령 및 종결) 을은 위 교통사고로 인한 차량 파손 및 일체의 손해배상금으로 갑으로부터 금 ' + won(settleMoney) + '을 계좌이체로 정히 수령하고 본 사고와 관련한 모든 분쟁을 원만히 종결한다.',
					'제2조(부제소 및 보험 추가접수 포기 특약) 을은 본 합의 이후 동일 사고를 원인으로 추가 수리비, 렌트비, 자동차보험 대물·대인 접수를 요구하거나 민·형사상 이의 및 경찰 신고를 제기하지 아니하기로 확약한다(단, 본 합의 당시 전혀 예견할 수 없었던 중대 후유장해 등 판례상 예외는 법령에 따름).'
				]),
				signBox('보상 지급인 (갑)', $('namea'), '합의금 수령인 (을)', $('nameb'), accWhen.slice(0, 13))
			];
		},

		/* (8) 프리랜서·강사·모델 초상권 사용동의서 & 개인정보 수집·이용 동의서 */
		portrait_consent: function () {
			var scope = $('scope') || '공식 홈페이지·유튜브·인스타그램·네이버 블로그 및 온라인 홍보';
			var period = $('period') || '콘텐츠 게시일로부터 3년 (만료 후 기존 게시물 아카이브 유지)';
			var feeNote = $('feenote') || '출연·강의 계약 대금에 포함 정산 완료';
			var retainInfo = $('retain') || '수집 목적 달성(정산·세무신고 법정보관 5년) 후 지체 없이 파기';
			var shootD = blank($('shootdate'), '2027-01-05');

			updateTopSummary([
				'초상권 활용 매체: ' + scope.slice(0, 26) + (scope.length > 26 ? '…' : ''),
				'이용 기간: ' + period.split(' (')[0],
				'개인정보보호법 제15조·제22조 필수 4대 고지 항목 100% 반영'
			]);

			return [
				docHeader('초상권(영상·사진·음성) 활용 동의서 및 개인정보 수집·이용 동의서', '촬영·행사일: ' + shootD + ' · 주관 기관/사업자: ' + blank($('org'), '(주)예시미디어')),
				makeTable([
					['동의자(모델·강사·참여자)', blank($('person'), '홍길동'), '콘텐츠·행사명', blank($('title'), '2027 브랜드 인터뷰 및 실무 강의 영상')],
					['초상권 허용 매체 범위', scope, '활용 기간 및 지역', period + ' · 국내외 온라인 채널'],
					['편집·2차 가공 허용 범위', '자막·썸네일·숏폼 하이라이트 재편집 허용 (명예훼손·왜곡 편집 금지)', '출연료·대가 조건', feeNote]
				]),
				makeTable([
					['1. 개인정보 수집·이용 목적', '출연·강사료 정산, 원천징수 세무신고, 초상권 동의 본인 확인 및 안내 연락'],
					['2. 수집하는 필수 항목', '성명, 연락처, 이메일 (유상 정산 시 원천세 신고용 식별정보·입금계좌 별도 적법 처리)'],
					['3. 보유 및 이용 기간', retainInfo],
					['4. 동의 거부 권리 및 불이익', '귀하는 개인정보 수집·이용 및 초상권 활용 동의를 거부할 권리가 있으며, 거부 시 촬영 참여 및 출연료 정산이 제한될 수 있습니다.']
				], ['개인정보보호법 제15조 법정 고지 항목', '세부 고지 내용']),
				clauseList([
					'본인은 위 초상권 활용 범위 및 개인정보 수집·이용 고지 사항을 충분히 읽고 이해하였으며, 이에 자발적으로 동의합니다. □ 초상권 활용 동의함   □ 개인정보 수집·이용 동의함'
				]),
				signBox('수집·활용 사업자', $('org'), '동의자 본인 (미성년자 시 법정대리인 병기)', $('person'), shootD)
			];
		},

		/* (9) 캠핑·차박 계절·인원별 필수 장비 & 인산철 파워뱅크 용량 견적 매칭기 */
		camping_matcher: function () {
			var style = $('campstyle') || 'SUV 차박·스텔스 미니멀 캠핑';
			var season = $('season') || '동계·간절기 영하 캠핑 (난방·일산화탄소 방어 필수)';
			var people = Math.max(1, num('people') || 2);
			var hasV2l = $('v2l') === '차량 V2L 보유 (전기차·하이브리드 220V 출력 가능)';
			var watts = num('watts') || 110; // 전기매트·무시동히터·냉장고 평균 소비전력 W
			var hours = num('hours') || 9; // 취침 시간

			// 인산철 파워뱅크 필요 용량 (인버터·방전 효율 85% 적용)
			var rawWh = watts * hours;
			var reqWh = hasV2l ? 0 : Math.ceil(rawWh / 0.82);
			var reqAh12v = Math.ceil(reqWh / 12.8);

			var baseTent = style.indexOf('차박') >= 0 ? 220000 : (people >= 4 ? 680000 : 390000);
			var sleepCost = people * (season.indexOf('동계') >= 0 ? 160000 : 75000);
			var powerCost = hasV2l ? 55000 : Math.round(reqWh * 680); // V2L은 릴선만, 인산철은 Wh당 약 680원 근사
			var tableChairCook = 180000 + people * 45000;
			var safetyCo = 45000; // KC인증 일산화탄소 경보기 2개

			var entryTotal = Math.round((baseTent + sleepCost + tableChairCook) * 0.72 + powerCost + safetyCo);
			var stdTotal = baseTent + sleepCost + powerCost + tableChairCook + safetyCo;
			var dupFailTotal = Math.round(stdTotal * 1.55); // 어중간한 장비 샀다 중복기변할 때 지출

			updateTopSummary([
				hasV2l ? ('V2L 보유 → 파워뱅크 구매 불필요 (총 ' + rawWh + 'Wh 차량 직결)') : ('권장 인산철 파워뱅크: 최소 ' + reqWh.toLocaleString('ko-KR') + 'Wh (' + reqAh12v + 'Ah급 이상)'),
				people + '인 ' + season.split(' ')[0] + ' 표준 풀세트: 약 ' + won(stdTotal),
				'중복기변 지출(' + won(dupFailTotal) + ') 대비 첫 세팅에서 ' + won(dupFailTotal - stdTotal) + ' 방어'
			]);

			return [
				docHeader(style + ' (' + people + '인 · ' + season.split(' ')[0] + ') 필수 장비 예산 & 전력 매칭표', '소비전력 ' + watts + 'W × ' + hours + '시간 = 실소비 ' + rawWh + 'Wh 기준'),
				makeTable([
					['텐트 / 도킹쉘터·자충매트', won(Math.round(baseTent * 0.75)), won(baseTent), style.indexOf('차박') >= 0 ? '평탄화 자충매트 두께 8cm+ 핵심' : '설치 15분 이내 원터치·터널형 추천'],
					['침낭·단열 매트 (' + people + '인)', won(Math.round(sleepCost * 0.7)), won(sleepCost), season.indexOf('동계') >= 0 ? '내한온도(Comfort) 영하 기준 + R-Value 4.0+ 매트' : '3계절 침낭 + 발포매트'],
					['전력 (파워뱅크 또는 V2L 릴선)', won(powerCost), won(powerCost), hasV2l ? 'V2L 접지 고용량 방수 릴선만 구비' : ('인산철(LiFePO4) ' + reqWh + 'Wh (' + reqAh12v + 'Ah) 안전마진 20% 반영')],
					['테이블·체어·버너·조명', won(Math.round(tableChairCook * 0.7)), won(tableChairCook), '트렁크 수납 폴딩 규격 먼저 실측'],
					['일산화탄소 경보기 (생명필수)', won(safetyCo), won(safetyCo), 'KC 소방검정 인증 경보기 상·하단 2개 필수'],
					['합계 예상 초기 예산', won(entryTotal), won(stdTotal), '첫 구매 전 유료 대여·캠핑카 체험 1회 권장']
				], ['장비 카테고리', '가성비 입문 구성', '중복방지 표준 구성', '오버스펙·사고 방어 기준'])
			];
		},

		/* (10) 러닝화·등산화·골프채·자전거 입문자 체형·예산별 장비 구매 매칭기 */
		sports_gear: function () {
			var sport = $('sport') || '러닝화·러닝 입문 (발볼·아치·체중 맞춤)';
			var budget = num('budget') || 350000;
			var bodyNote = $('bodytype') || '과체중·평발(과내전) 또는 무릎 보호 최우선 입문자';

			var map = {
				'러닝화·러닝 입문 (발볼·아치·체중 맞춤)': {
					mainShare: 0.55, safetyShare: 0.30, accShare: 0.15,
					avoid: '주의: 입문 첫 신발로 25만~35만 원짜리 카본 플레이트 레이싱화를 사면 발목·아킬레스건 부상 위험이 급증합니다!',
					rec: bodyNote.indexOf('평발') >= 0 ? '내전 지지 안정화(Stability) + 와이드(2E/4E) 발볼 모델' : '맥스쿠션 데일리 트레이너화 (5~10km 조깅 만능)',
					rows: [['주력 데일리 러닝화 1켤레', 0.55, '발 길이보다 +5~10mm 여유 및 2E 와이드 발볼 시착 필수'], ['기능성 러닝 양말·무릎/종아리 서포터·러닝벨트', 0.25, '면양말 물집 방지용 논슬립 러닝 전용 양말 3족'], ['야간 반사 기어·심박/페이스 측정', 0.20, '기존 스마트워치 활용 가능 시 해당 예산 전액 절약']]
				},
				'등산화·하이킹 입문 (당일 산행 vs 중장거리)': {
					mainShare: 0.60, safetyShare: 0.25, accShare: 0.15,
					avoid: '주의: 북한산·관악산 3~4시간 당일 산행에 무거운 중등산화(하이컷)를 사면 발목 피로로 신발장에 방치됩니다!',
					rec: '접지력 검증 아웃솔(릿지엣지/메가그립) 방수 미드컷 경등산화 + 두랄루민 등산스틱 1쌍',
					rows: [['방수·고접지 미드컷 경등산화', 0.60, '하산 시 발가락 쏠림 방지 위해 등산양말 신고 +5~10mm 선택'], ['충격분산 등산스틱 2개 1쌍 (무릎 하중 30% 감소)', 0.25, '1개가 아닌 양손 1쌍 사용이 하산 무릎 연골 보호 핵심'], ['배낭(20~25L)·기능성 베이스레이어', 0.15, '땀이 식어 저체온증 부르는 순면 티셔츠 착용 금지']]
				},
				'골프채 풀세트 입문 (관용성 중고 명기 vs 신품)': {
					mainShare: 0.68, safetyShare: 0.17, accShare: 0.15,
					avoid: '주의: 스윙이 굳기 전 수백만 원 신품 상급자 머슬백/투어 샤프트를 사면 중고 감가만 50% 발생합니다!',
					rec: '2~3년 내 출시된 고관용성(GI) 메이저 브랜드 S급 중고 아이언·드라이버(추후 재판매 감가 최소)',
					rows: [['고관용성 중고 명기 클럽 세트 (드라이버·우드·아이언·퍼터)', 0.68, '남성 표준 R/SR, 여성 L 샤프트 기준 시타 후 구매'], ['골프화(스파이크리스)·장갑 3매', 0.17, '연습장·필드 겸용 발 편한 보아(BOA) 골프화'], ['레슨·스크린 연습 예비비', 0.15, '비싼 새 채보다 초기 폼 교정 레슨 투자가 타수 단축 1위']]
				},
				'로드·하이브리드 자전거 입문 (헬멧·안전예산 필수 분리)': {
					mainShare: 0.75, safetyShare: 0.15, accShare: 0.10,
					avoid: '주의: 예산 100%를 자전거 차체에만 털어 넣고 헬멧·전조등·후미등 없이 도로에 나가면 치명적 사고로 이어집니다!',
					rec: '총예산의 75%만 자전거 본체에 배정하고 25%는 안전장비에 강제 분리 배정',
					rows: [['신장 맞춤 프레임 사이즈 자전거 본체', 0.75, '유압 디스크 브레이크 및 내 신장(인심) 정사이즈 프레임 필수'], ['KC인증 헬멧·고광량 전조등·후미등·장갑', 0.15, '야간 자전거도로 주행 필수 안전 생명 장비'], ['플로어 펌프·자물쇠·패드바지/안장커버', 0.10, '타이어 적정 공기압 유지로 펑크 80% 예방']]
				}
			};
			var cfg = map[sport] || map['러닝화·러닝 입문 (발볼·아치·체중 맞춤)'];

			updateTopSummary([
				'내 총예산 ' + won(budget) + ' → 메인 장비 상한 ' + won(budget * cfg.mainShare) + ' 이내 권장',
				'추천 스펙: ' + cfg.rec,
				cfg.avoid
			]);

			return [
				docHeader(sport + ' — 입문자 중복투자 0원 황금 예산 배분표', '총 가용 예산: ' + won(budget) + ' · 체형/성향: ' + bodyNote),
				makeTable(cfg.rows.map(function (r) {
					return [r[0], pct(r[1] * 100, 0), won(budget * r[1]), r[2]];
				}), ['구매 항목', '권장 비중', '적정 배정액', '실패 없는 구매 체크포인트']),
				makeTable([
					['오버스펙 방어 경고', cfg.avoid],
					['추천 매칭 결론', cfg.rec]
				])
			];
		},

		/* (11) 명절·기념일 부모님·거래처 선물 예산·관계별(청탁금지법 판정) 매칭기 */
		gift_matcher: function () {
			var target = $('target') || '공직자·교원·언론인·공공기관 거래처 (청탁금지법 적용)';
			var timing = $('timing') || '설·추석 명절 선물기간 (명절 전 24일 ~ 후 5일)';
			var unitBudget = num('unitbudget') || 150000;
			var qty = Math.max(1, num('qty') || 5);
			var giftCat = $('giftcat') || '한우·굴비·과일·홍삼 등 농축수산물(원료 50% 초과 가공품)';

			var isPublic = target.indexOf('청탁금지법') >= 0;
			var isHolidayWindow = timing.indexOf('명절') >= 0;
			var isAgri = giftCat.indexOf('농축수산') >= 0;
			var isVoucher = giftCat.indexOf('백화점·온누리') >= 0;

			var totalSpend = unitBudget * qty;
			var bulkSaveEst = qty >= 10 ? Math.round(totalSpend * 0.12) : (qty >= 5 ? Math.round(totalSpend * 0.06) : 0);

			var legalCap = 999999999, legalMsg = '사적 가족·일반 민간 거래처 간 선물로 청탁금지법 가액 상한 대상이 아닙니다(단, 민간 기업 자체 윤리규정 및 법인 기업업무추진비 건당 적격증빙 기준 준수).';
			if (isPublic) {
				if (isVoucher) {
					legalCap = 0;
					legalMsg = '법 위반 경보: 백화점상품권·온누리상품권·지역화폐·모바일 금액권 등 [유가증권·금액형 상품권]은 5만 원 이하라도 현금성 금품으로 분류되어 청탁금지법상 선물 허용 대상에서 전면 제외됩니다! (특정 물품 교환 기프티콘 또는 실물 농수산물로 변경 필수)';
				} else if (isAgri) {
					legalCap = isHolidayWindow ? 300000 : 150000;
					legalMsg = unitBudget <= legalCap
						? ('적법 범위(' + won(legalCap) + ' 이하): 농수산물·원료 50% 초과 가공품 ' + (isHolidayWindow ? '설·추석 명절기간 30만 원' : '평시 15만 원') + ' 한도 이내입니다(단, 인허가·평가·수사 등 직접 직무이해관계 시에는 가액 내라도 금지).')
						: ('한도 초과 경보: 현재 1인당 ' + won(unitBudget) + '으로 법정 상한(' + won(legalCap) + ')을 ' + won(unitBudget - legalCap) + ' 초과합니다! 즉시 단가를 낮추세요.');
				} else {
					legalCap = 50000;
					legalMsg = unitBudget <= 50000
						? '적법 범위(5만 원 이하): 일반 공산품·화장품·물품형 모바일 교환권은 명절 기간에도 상한이 5만 원입니다.'
						: ('한도 초과 경보: 농축수산물이 아닌 일반 선물은 명절에도 상한이 5만 원입니다(현재 ' + won(unitBudget) + ' → 초과!). 한우·과일·홍삼(원료 50% 초과) 등 농수산품으로 품목을 변경하거나 5만 원 이하로 조정하세요.');
				}
			}

			updateTopSummary([
				'1인당 ' + won(unitBudget) + ' × ' + qty + '곳 = 총예산 ' + won(totalSpend) + (bulkSaveEst ? ' (사전예약·대량 약 -' + won(bulkSaveEst) + ')' : ''),
				isPublic ? (unitBudget <= legalCap && legalCap > 0 ? '청탁금지법 가액 한도 적합 (' + won(legalCap) + ' 이내)' : '경보: 청탁금지법 가액/품목 위반 위험!') : '민간·가족 선물 (가액 제한 없음 · 실속 구성 추천)',
				'추천 품목군: ' + giftCat.split(' (')[0]
			]);

			return [
				docHeader(target.split(' (')[0] + ' 맞춤 선물 예산 & 청탁금지법 적법성 매칭표', timing + ' · 총 ' + qty + '세트 발송 기준'),
				makeTable([
					['청탁금지법(김영란법) 판정', legalMsg],
					['총 발송 예산 / 얼리버드 절감', '정가 합계 ' + won(totalSpend) + ' → 사전예약·카드할인 활용 시 예상 실결제 약 ' + won(totalSpend - bulkSaveEst)],
					['법인·사업자 세무 증빙 팁', target.indexOf('부모님') >= 0 ? '가계 지출 (부모님 용돈은 현금 봉투+소형 건강식품 조합 만족도 최상)' : '거래처 선물은 기업업무추진비 계정 — 건당 3만 원 초과 시 반드시 법인·사업자카드 또는 계산서/세금계산서 수취 필수']
				]),
				makeTable([
					['5만 원 이하 실속 구간', '프리미엄 사과·배 소포장, 곶감·견과 세트, 참기름·들기름 전통장 세트, 일반 물품 기프티콘'],
					['10만 ~ 15만 원 표준 구간', '한우 1등급 정육·불고기 세트, 6년근 홍삼정 스틱(원료 50%↑ 확인), 완도 활전복·법성포 굴비'],
					['20만 ~ 30만 원 프리미엄(명절)', '1++ 한우 구이용 등심·채끝 세트, 명품 과일 3종 혼합, 고함량 홍삼 농축액 (명절기간 농수산 30만 한도)']
				], ['예산 구간', '실패 확률 낮은 대표 추천 구성'])
			];
		},

		/* (12) 국내 기차(KTX·SRT)·고속버스·자가용 인원별 최저가 교통 매칭기 */
		route_transport: function () {
			var route = $('route') || '서울 ↔ 부산 (편도 약 400km)';
			var tripWay = $('tripway') || '왕복 (2회 이동)';
			var people = Math.max(1, num('people') || 2);
			var carType = $('cartype') || '일반 가솔린·하이브리드 승용차 (통행료 100%)';
			var fuelEff = Math.max(1, num('eff') || 13.5); // km/L 또는 전기차 km/kWh
			var fuelPrice = num('fuelprice') || 1680; // 원/L 또는 원/kWh
			var localExtra = num('localextra') || 35000; // 대중교통 선택 시 현지 택시/카셰어링 또는 자가용 선택 시 유료주차비 비교 입력 -> 분리하자!
			var trainTransit = num('trainlocal') || 40000; // 기차/버스 이용 시 현지 택시·렌트 추가비

			var presets = {
				'서울 ↔ 부산 (편도 약 400km)': { km: 400, toll: 20200, ktx: 59800, srt: 52600, bus: 39700, ktxMin: 165, carMin: 285, busMin: 255 },
				'서울 ↔ 강릉 (편도 약 230km)': { km: 230, toll: 11700, ktx: 27600, srt: 27600, bus: 22300, ktxMin: 115, carMin: 165, busMin: 170 },
				'서울 ↔ 여수 (편도 약 350km)': { km: 350, toll: 16900, ktx: 47500, srt: 43200, bus: 35400, ktxMin: 185, carMin: 250, busMin: 245 },
				'서울 ↔ 전주 (편도 약 215km)': { km: 215, toll: 10500, ktx: 34600, srt: 31200, bus: 21600, ktxMin: 100, carMin: 155, busMin: 160 }
			};
			var p = presets[route] || presets['서울 ↔ 부산 (편도 약 400km)'];
			var mult = tripWay.indexOf('왕복') >= 0 ? 2 : 1;

			var tollDisc = carType.indexOf('50% 감면') >= 0 ? 0.5 : 1.0;
			var carFuelCost = Math.round((p.km * mult / fuelEff) * fuelPrice);
			var carTollCost = Math.round(p.toll * mult * tollDisc);
			var carParkWear = num('carpark') || 20000; // 현지 주차비
			var carTotal = carFuelCost + carTollCost + carParkWear;

			var trainDiscPct = num('traindisc') || 0; // 다자녀·청춘·조기예매 할인 %
			var ktxTotal = Math.round(p.ktx * mult * people * (1 - trainDiscPct / 100)) + trainTransit;
			var srtTotal = Math.round(p.srt * mult * people * (1 - trainDiscPct / 100)) + trainTransit;
			var busTotal = Math.round(p.bus * mult * people) + trainTransit;

			var list = [
				{ name: '자가용 운전 (' + people + '인 동승 합계)', total: carTotal, per: Math.round(carTotal / people), time: Math.round(p.carMin * mult / 60 * 10) / 10 + '시간', note: '유류/충전 ' + won(carFuelCost) + ' + 통행료 ' + won(carTollCost) + ' + 주차 ' + won(carParkWear) },
				{ name: 'SRT 고속열차 + 현지이동', total: srtTotal, per: Math.round(srtTotal / people), time: Math.round(p.ktxMin * mult / 60 * 10) / 10 + '시간', note: '열차 ' + won(srtTotal - trainTransit) + ' + 현지교통 ' + won(trainTransit) },
				{ name: 'KTX 고속열차 + 현지이동', total: ktxTotal, per: Math.round(ktxTotal / people), time: Math.round(p.ktxMin * mult / 60 * 10) / 10 + '시간', note: '열차 ' + won(ktxTotal - trainTransit) + ' + 현지교통 ' + won(trainTransit) },
				{ name: '우등 고속버스 + 현지이동', total: busTotal, per: Math.round(busTotal / people), time: Math.round(p.busMin * mult / 60 * 10) / 10 + '시간', note: '버스전용차로 정체 완화 · 승차권 ' + won(busTotal - trainTransit) }
			].sort(function (a, b) { return a.total - b.total; });

			updateTopSummary([
				route.split(' (')[0] + ' ' + tripWay.split(' ')[0] + ' · ' + people + '명 동행 총비용 비교',
				'1위 최저 총액: ' + list[0].name.split(' (')[0] + ' (총 ' + won(list[0].total) + ' · 1인당 ' + won(list[0].per) + ')',
				'2위(' + list[1].name.split(' ')[0] + ') 대비 총 ' + won(list[1].total - list[0].total) + ' 절약'
			]);

			return [
				docHeader(route.split(' (')[0] + ' ' + tripWay.split(' ')[0] + ' (' + people + '인) 교통수단별 도어투도어 총비용 순위', '자가용 연비 ' + fuelEff + ' (단가 ' + won(fuelPrice) + ') · 대중교통 현지 이동비 ' + won(trainTransit) + ' 포함'),
				makeTable(list.map(function (x, i) {
					return [(i + 1) + '위', x.name, won(x.total), won(x.per), x.time, x.note];
				}), ['순위', '교통수단', '일행 총비용', '1인당 부담', '순수 탑승시간', '세부 내역']),
				makeTable([
					['인원별 손익분기 핵심 법칙', '1인 단독 이동은 고속버스·SRT가 자가용보다 저렴하고 피로도가 없지만, 2~4인이 함께 타면 자가용(특히 하이브리드·전기차·경차 통행료 감면 차량)이 도어투도어 총비용에서 압도적으로 역전합니다.'],
					['숨은 감가·피로도 체크', '연휴 고속도로 극심 정체 예상일에는 자가용 실주행 시간이 1.8배 늘고 연비가 하락하므로 버스전용차로 우등버스나 KTX·SRT+역세권 카셰어링 조합을 함께 고려하세요.']
				])
			];
		}
	};

	if (!TOOLS[tool]) return;

	function render() {
		while (out.firstChild) out.removeChild(out.firstChild);
		TOOLS[tool]().forEach(function (node) { out.appendChild(node); });
	}

	// File upload listener for local Canvas tools (zero network transmission)
	var fileInput = form.querySelector('input[type="file"]');
	if (fileInput) {
		fileInput.addEventListener('change', function () {
			var f = fileInput.files && fileInput.files[0];
			if (!f) return;
			var reader = new FileReader();
			reader.onload = function (ev) {
				var img = new Image();
				img.onload = function () {
					uploadedImg = img;
					render();
					say('이미지를 브라우저 메모리에 안전하게 불러왔습니다 (외부 서버 전송 0바이트).');
				};
				img.src = ev.target.result;
			};
			reader.readAsDataURL(f);
		});
	}

	function buildShareLink() {
		var q = new URLSearchParams();
		fields.forEach(function (f) {
			if (f.hasAttribute('data-private') || f.type === 'file') return;
			var val = f.type === 'checkbox' ? (f.checked ? '1' : '0') : String(f.value || '').trim();
			if (!val) return;
			q.set(f.name, val.slice(0, 1500));
		});
		var qs = q.toString();
		return location.origin + location.pathname + (qs ? '?' + qs : '');
	}

	function shareResult() {
		var url = buildShareLink();
		var shareData = { title: document.title, text: document.title + ' — 내 입력 조건·결과 바로 보기', url: url };
		if (navigator.share) {
			navigator.share(shareData).then(function () {
				say('공유 창을 열었습니다. (업로드한 사진과 개인 식별란은 링크에 절대 포함되지 않습니다)');
			}).catch(function () {});
		} else if (navigator.clipboard && navigator.clipboard.writeText) {
			navigator.clipboard.writeText(url).then(function () {
				say('내 결과 링크를 복사했습니다. 카카오톡이나 메신저에 붙여 넣으세요. (사진·개인정보 제외)');
			}, function () {
				say('공유 링크: ' + url);
			});
		} else {
			say('공유 링크: ' + url);
		}
	}

	var initQ = new URLSearchParams(location.search);
	fields.forEach(function (f) {
		if (f.hasAttribute('data-private') || f.type === 'file' || !initQ.has(f.name)) return;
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

	var shareBtn = document.getElementById('agy-w161-share');
	if (shareBtn) shareBtn.addEventListener('click', shareResult);

	var printBtn = document.getElementById('agy-w161-print');
	if (printBtn) printBtn.addEventListener('click', function () { window.print(); });

	var resetBtn = document.getElementById('agy-w161-reset');
	if (resetBtn) resetBtn.addEventListener('click', function () {
		fields.forEach(function (f) {
			if (f.hasAttribute('data-default')) {
				f.value = f.getAttribute('data-default').replace(/\\n/g, '\n');
			}
		});
		render();
		say('표준 예시 조건으로 초기화했습니다.');
	});

	render();
})();
