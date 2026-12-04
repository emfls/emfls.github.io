import { calculateChildSupport2026 } from "./model.mjs";

function formatManWon(amount) {
  if (amount === null || amount === undefined || !Number.isFinite(amount)) {
    return "확인 필요";
  }
  const man = amount / 10000;
  const manStr = Number.isInteger(man)
    ? man.toLocaleString("ko-KR")
    : man.toLocaleString("ko-KR", { maximumFractionDigits: 1 });
  return `${manStr}만 원 (${amount.toLocaleString("ko-KR")}원)`;
}

function formatManShort(amount) {
  if (amount === null || amount === undefined || !Number.isFinite(amount)) {
    return "미확인";
  }
  const man = amount / 10000;
  const manStr = Number.isInteger(man)
    ? man.toLocaleString("ko-KR")
    : man.toLocaleString("ko-KR", { maximumFractionDigits: 1 });
  return `${manStr}만`;
}

document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("child-support-form");
  if (!form) return;

  const taxYearEl = document.getElementById("taxYear");
  const birthYearEl = document.getElementById("childBirthYear");
  const birthMonthEl = document.getElementById("childBirthMonth");
  const childRankEl = document.getElementById("childRank");
  const otherEligibleEl = document.getElementById("otherEligibleTaxCreditChildren");
  const regionTierEl = document.getElementById("regionTier");
  const localVoucherEl = document.getElementById("useLocalVoucherBonus");
  const isBirthYearEl = document.getElementById("isBirthYear");
  const useDaycareEl = document.getElementById("useDaycare");
  const isBasicDeductionEl = document.getElementById("isBasicDeduction");

  function syncBirthYearCheckbox() {
    const ty = Number(taxYearEl.value) || 2026;
    const by = Number(birthYearEl.value) || 2026;
    isBirthYearEl.checked = by === ty;
  }

  taxYearEl.addEventListener("change", syncBirthYearCheckbox);
  birthYearEl.addEventListener("change", syncBirthYearCheckbox);

  function update() {
    const taxYear = Number(taxYearEl.value) || 2026;
    const childBirthYear = Number(birthYearEl.value) || 2026;
    const childBirthMonth = Number(birthMonthEl.value) || 1;
    const childRank = Number(childRankEl.value) || 1;
    const otherEligibleTaxCreditChildren = Math.max(
      0,
      Number(otherEligibleEl.value) || 0
    );
    const regionTier = regionTierEl.value || "metro_general";

    const allowsLocalVoucher =
      regionTier === "depopulation_preferential" ||
      regionTier === "depopulation_special";
    localVoucherEl.disabled = !allowsLocalVoucher;
    if (!allowsLocalVoucher && localVoucherEl.checked) {
      localVoucherEl.checked = false;
    }

    const res = calculateChildSupport2026({
      taxYear,
      childBirthYear,
      childBirthMonth,
      childRank,
      otherEligibleTaxCreditChildren,
      regionTier,
      useLocalVoucherBonus: localVoucherEl.checked,
      isBirthYear: isBirthYearEl.checked,
      useDaycare: useDaycareEl.checked,
      isBasicDeduction: isBasicDeductionEl.checked,
    });

    const combinedEl = document.getElementById("res-combined-total");
    const combinedDescEl = document.getElementById("res-combined-desc");
    const cashEl = document.getElementById("res-cash-total");
    const cashDescEl = document.getElementById("res-cash-desc");
    const voucherEl = document.getElementById("res-voucher-total");
    const voucherDescEl = document.getElementById("res-voucher-desc");
    const allowEl = document.getElementById("res-child-allowance");
    const allowDescEl = document.getElementById("res-allowance-desc");
    const parentalEl = document.getElementById("res-parental");
    const parentalDescEl = document.getElementById("res-parental-desc");
    const taxEl = document.getElementById("res-tax-credit");
    const taxDescEl = document.getElementById("res-tax-desc");
    const bannerEl = document.getElementById("res-status-banner");

    const regionUnknown = res.totals.status === "REVIEW_REGION_REQUIRED";

    if (regionUnknown) {
      combinedEl.textContent = "지역 선택 후 확인 (아동수당 미확정)";
      combinedDescEl.textContent =
        "거주지 시·군·구 유형을 모르면 수도권 단가(10만 원)로 단정하지 않습니다. 지역 유형을 먼저 선택해 주세요.";
      cashEl.textContent = "지역 확인 필요 (부모급여만 확정)";
      cashDescEl.textContent = `부모급여 현금 ${formatManWon(
        res.parentalAllowance.cashTotal
      )} + 아동수당(지역 미확인)`;
      voucherEl.textContent = "지역 확인 필요";
      voucherDescEl.textContent = `첫만남이용권 ${formatManShort(
        res.firstMeetingVoucher
      )} · 보육료 바우처 ${formatManShort(
        res.parentalAllowance.daycareVoucherOffsetTotal
      )} + 지역사랑상품권(미확인)`;
      allowEl.textContent = `지급 개월 ${res.childAllowance.months}개월 / 단가 미확인`;
      allowDescEl.textContent = `${res.taxYear}년 기준 만 ${res.childAllowance.ageLimitUnder}세 미만 대상`;
    } else {
      combinedEl.textContent = formatManWon(res.totals.combinedIllustrativeTotal);
      combinedDescEl.textContent = `현금 ${formatManShort(
        res.totals.cashTotalYear
      )} + 바우처·지역화폐 ${formatManShort(
        res.totals.voucherTotalYear
      )} + 세액공제 한도 ${formatManShort(res.totals.taxCreditCapYear)}`;

      cashEl.textContent = formatManWon(res.totals.cashTotalYear);
      cashDescEl.textContent = `부모급여 현금 ${formatManShort(
        res.parentalAllowance.cashTotal
      )} + 아동수당 현금 ${formatManShort(res.childAllowance.cashYear)}`;

      voucherEl.textContent = formatManWon(res.totals.voucherTotalYear);
      voucherDescEl.textContent = `첫만남 ${formatManShort(
        res.firstMeetingVoucher
      )} · 보육료 대체 ${formatManShort(
        res.parentalAllowance.daycareVoucherOffsetTotal
      )} · 지역화폐 ${formatManShort(res.childAllowance.voucherYear)}`;

      const sch = res.childAllowance.schedule2026To2030.byYear;
      const monthLabel =
        res.childAllowance.months > 0
          ? `${res.childAllowance.months}개월 (${res.taxYear}년)`
          : "0원 (연령 초과)";
      allowEl.textContent =
        res.childAllowance.months > 0
          ? `연 ${formatManWon(res.childAllowance.annualTotal)}`
          : "0원 (지급 종료)";
      allowDescEl.textContent = `월 ${formatManShort(
        res.childAllowance.monthlyTotal
      )} × ${monthLabel} | 12개월 연환산 참고 ${formatManShort(
        res.childAllowance.hypothetical12MonthReference
      )} | 2026~2030 예정 월수: ${sch[2026]}/${sch[2027]}/${sch[2028]}/${sch[2029]}/${sch[2030]}개월`;
    }

    // 부모급여 카드
    if (res.parentalAllowance.totalMonths === 0) {
      parentalEl.textContent = "0원 (만 2세 이상)";
      parentalDescEl.textContent = "생후 0~23개월 구간이 지나 부모급여 대상이 아닙니다.";
    } else if (res.useDaycare) {
      parentalEl.textContent = `현금 ${formatManWon(res.parentalAllowance.cashTotal)}`;
      parentalDescEl.textContent = `총액 ${formatManShort(
        res.parentalAllowance.grossTotal
      )} 중 보육료 바우처 ${formatManShort(
        res.parentalAllowance.daycareVoucherOffsetTotal
      )} 차감 후 현금 (${res.parentalAllowance.age0Months}개월 0세 · ${
        res.parentalAllowance.age1Months
      }개월 1세)`;
    } else {
      parentalEl.textContent = `현금 ${formatManWon(res.parentalAllowance.cashTotal)}`;
      parentalDescEl.textContent = `가정양육 전액 현금 (0세 ${res.parentalAllowance.age0Months}개월 · 1세 ${res.parentalAllowance.age1Months}개월)`;
    }

    // 자녀세액공제 한도 카드
    taxEl.textContent = `${formatManWon(
      res.taxCredit.totalYearEndTaxCreditCap
    )} (소득세 한도)`;
    const ageRuleMsg = res.taxCredit.targetChildGeneralEligible
      ? "대상 자녀 일반공제 적격"
      : res.childBirthYear === 2017 &&
          res.taxYear >= 2026 &&
          res.taxYear <= 2029
        ? "2017년생 경과규정 비적용(0원)"
        : "대상 자녀 일반공제 미적용(0원)";
    taxDescEl.textContent = `일반 ${formatManShort(
      res.taxCredit.generalChildTaxCredit
    )} (적격 ${res.taxCredit.eligibleGeneralChildrenCount}명·${ageRuleMsg}) + 출생·입양 ${formatManShort(
      res.taxCredit.birthYearBonusCredit
    )} · 현금 직접 환급 아님(산출세액 한도 내 절감, 지방소득세 10% 별도)`;

    // 상태·주의 배너
    const notes = [];
    if (regionUnknown) {
      notes.push(
        "거주지 유형이 '지역 미확인'으로 설정되어 아동수당과 총합을 확정하지 않았습니다. 2026년 아동수당은 수도권 일반 10만 원, 비수도권 일반 10.5만 원, 인구감소 우대 11만 원, 특별지원 12만 원(+선택 시 지역화폐 1만 원)으로 차등 적용됩니다."
      );
    }
    if (res.childBirthYear === 2017 && res.taxYear >= 2026 && res.taxYear <= 2029) {
      notes.push(
        "2017년생은 아동수당법 특례로 2026~2029년 매년 12개월·2030년 만 13세 생일 전달까지 아동수당을 받지만, 소득세법 법률 제21548호 부칙 제2조에 따라 2026~2029년 귀속 일반 자녀세액공제에서는 제외(0원)됩니다."
      );
    }
    if (res.childBirthMonth > 1 && res.childBirthYear === res.taxYear) {
      notes.push(
        `${res.childBirthYear}년 ${res.childBirthMonth}월생은 ${res.taxYear}년 달력연도 실수령 예상 개월 수가 ${res.childAllowance.months}개월입니다. 표 안의 12개월 금액은 1월 출생·연간 만기 가정 참고 예시입니다.`
      );
    } else {
      notes.push(
        "12개월 기준 합계는 1월 출생·연간 수령 가정 예시이며, 출생월·어린이집 이용·산출세액 잔액에 따라 실제 수령액과 세 부담 감소액은 달라집니다."
      );
    }
    bannerEl.textContent = notes.join(" ");

    // SVG Bar Chart (정확한 비율; 미확정/0원은 너비 0)
    const allowForBar = regionUnknown ? 0 : res.childAllowance.annualTotal || 0;
    const chartTotal =
      res.firstMeetingVoucher +
      res.parentalAllowance.grossTotal +
      allowForBar +
      res.taxCredit.totalYearEndTaxCreditCap;
    const denom = Math.max(chartTotal, 1);
    const scaleBar = (val) =>
      val <= 0 ? 0 : Math.max(6, Math.min(260, Math.round((val / denom) * 260)));

    const bVoucher = document.getElementById("bar-voucher");
    const bParental = document.getElementById("bar-parental");
    const bAllow = document.getElementById("bar-allow");
    const bTax = document.getElementById("bar-tax");

    if (bVoucher) bVoucher.setAttribute("width", String(scaleBar(res.firstMeetingVoucher)));
    if (bParental) bParental.setAttribute("width", String(scaleBar(res.parentalAllowance.grossTotal)));
    if (bAllow) bAllow.setAttribute("width", String(scaleBar(allowForBar)));
    if (bTax) bTax.setAttribute("width", String(scaleBar(res.taxCredit.totalYearEndTaxCreditCap)));
  }

  form.addEventListener("input", update);
  form.addEventListener("change", update);
  update();
});
