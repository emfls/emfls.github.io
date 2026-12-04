import { CURRENT_BOK_EFFECTIVE_DATE, CURRENT_BOK_RATE_PCT, calculateJeonseVsWolse } from "./model.mjs";

document.addEventListener("DOMContentLoaded", () => {
  const form = document.getElementById("jw-form");
  if (!form) return;

  const conversionDateInput = document.getElementById("conversionDate");
  const pastRateWrap = document.getElementById("pastRateConfirmWrap");
  const bokRateConfirmedInput = document.getElementById("bokRateConfirmed");

  function syncHistoricalRateToggle() {
    if (!conversionDateInput || !pastRateWrap) return;
    const d = (conversionDateInput.value || "").trim();
    const isHist = Boolean(d && d < CURRENT_BOK_EFFECTIVE_DATE);
    pastRateWrap.hidden = !isHist;
  }

  function formatActualRate(rate, isExceeded, cap) {
    if (rate === null || rate === undefined) return "산정 보류";
    if (isExceeded && cap !== null && rate - cap > 0 && rate - cap < 0.01) {
      return rate.toFixed(5) + "%";
    }
    return rate.toFixed(2) + "%";
  }

  function update() {
    syncHistoricalRateToggle();

    const bokEl = document.getElementById("bokBaseRate");
    const bokValRaw = bokEl ? bokEl.value.trim() : "";
    const convDateVal = conversionDateInput ? conversionDateInput.value : "2026-12-04";
    const isHist = Boolean(convDateVal && convDateVal < CURRENT_BOK_EFFECTIVE_DATE);

    const params = {
      jeonseDeposit: Number(document.getElementById("jeonseDeposit").value) || 0,
      jeonseOwnFunds: Number(document.getElementById("jeonseOwnFunds").value) || 0,
      jeonseLoanRate: Number(document.getElementById("jeonseLoanRate").value) || 0,
      bokBaseRate: bokValRaw === "" ? CURRENT_BOK_RATE_PCT : Number(bokValRaw),
      opportunityRate: Number(document.getElementById("opportunityRate").value) || 0,
      guaranteeFeeRate: Number(document.getElementById("guaranteeFeeRate").value) || 0,
      wolseDeposit: Number(document.getElementById("wolseDeposit").value) || 0,
      monthlyRent: Number(document.getElementById("monthlyRent").value) || 0,
      existingMonthlyRent: Number(document.getElementById("existingMonthlyRent")?.value || 0),
      totalSalary: Number(document.getElementById("totalSalary").value) || 0,
      isHomelessHead: document.getElementById("isHomelessHead").checked,
      isEligibleHouse: document.getElementById("isEligibleHouse").checked,
      conversionType: document.getElementById("conversionType")?.value || "existing_residential_conversion",
      conversionDate: convDateVal,
      bokRateConfirmed: isHist ? Boolean(bokRateConfirmedInput?.checked) : true
    };

    const res = calculateJeonseVsWolse(params);

    const recBadge = document.getElementById("res-rec-badge");
    const recSummary = document.getElementById("res-rec-summary");
    const monthlyJeonseCost = document.getElementById("res-monthly-jeonse-cost");
    const monthlyWolseCost = document.getElementById("res-monthly-wolse-cost");
    const monthlyDiff = document.getElementById("res-monthly-diff");
    const twoYearDiff = document.getElementById("res-two-year-diff");
    const legalRateVal = document.getElementById("res-legal-rate");
    const legalRateNote = document.getElementById("res-legal-rate-note");
    const legalMaxRentVal = document.getElementById("res-legal-max-rent");
    const actualRateVal = document.getElementById("res-actual-rate");
    const taxRefundVal = document.getElementById("res-tax-refund");
    const statusBanner = document.getElementById("legal-rate-alert");

    if (res.statutoryStatus === "APPLICABLE") {
      legalRateVal.textContent = res.legalConversionRate.toFixed(2) + "%";
      if (legalRateNote) {
        legalRateNote.textContent = ` (기준금리 ${res.bokBaseRate.toFixed(2)}% + 2.00%p · 상한 10.00%)`;
      }
      legalMaxRentVal.textContent =
        res.legalMaxMonthlyRent.toLocaleString() + "원 / 월 (총 월세 기준 " + (params.existingMonthlyRent + res.legalMaxMonthlyRent).toLocaleString() + "원)";
      actualRateVal.textContent = formatActualRate(
        res.actualConversionRate,
        res.isLegalRateExceeded,
        res.legalConversionRate
      );

      statusBanner.style.display = "block";
      if (res.isLegalRateExceeded) {
        statusBanner.className = "loss-aversion-box status-danger";
        statusBanner.textContent =
          `법정 전월세 전환율 상한 초과: ${res.statutorySummaryText} (실제 전환율 ${actualRateVal.textContent} > 법정 상한 ${res.legalConversionRate.toFixed(2)}%)`;
      } else {
        statusBanner.className = "loss-aversion-box status-ok";
        statusBanner.textContent = `이 항목의 상한 이내: ${res.statutorySummaryText}`;
      }
    } else if (res.statutoryStatus === "REVIEW") {
      legalRateVal.textContent = "보류 (REVIEW)";
      if (legalRateNote) legalRateNote.textContent = "";
      legalMaxRentVal.textContent = "적용 사실·기준일 확인 필요";
      actualRateVal.textContent = "판정 보류";
      statusBanner.style.display = "block";
      statusBanner.className = "loss-aversion-box status-review";
      statusBanner.textContent = `검토 필요 (REVIEW): ${res.reviewReason}`;
    } else {
      legalRateVal.textContent = "적용 불가";
      if (legalRateNote) legalRateNote.textContent = "";
      legalMaxRentVal.textContent = "보증금 차액 0원 이하";
      actualRateVal.textContent = "적용 불가";
      statusBanner.style.display = "block";
      statusBanner.className = "loss-aversion-box status-review";
      statusBanner.textContent = `상한 산정 미적용: ${res.reviewReason}`;
    }

    taxRefundVal.textContent = Math.round(res.annualTaxRefund).toLocaleString() + "원 / 연";
    monthlyJeonseCost.textContent = Math.round(res.totalMonthlyJeonseCost).toLocaleString() + "원 / 월";
    monthlyWolseCost.textContent = Math.round(res.totalMonthlyWolseCost).toLocaleString() + "원 / 월";

    if (res.recommendedPlan === "JEONSE") {
      recBadge.textContent = "전세 유리 (일반 주거비 비교)";
      recBadge.className = "badge badge-jeonse";
      recSummary.textContent = `일반 비용 비교 기준 전세 선택 시 월 ${Math.round(res.monthlyDifference).toLocaleString()}원, 2년(24개월) 총 ${Math.round(res.twoYearDifference).toLocaleString()}원의 순주거비 차이가 발생합니다.`;
    } else {
      recBadge.textContent = "월세 유리 (일반 주거비 비교)";
      recBadge.className = "badge badge-wolse";
      recSummary.textContent = `일반 비용 비교 기준 월세 선택 시(세액공제 및 잉여자금 운용 반영) 월 ${Math.round(res.monthlyDifference).toLocaleString()}원, 2년(24개월) 총 ${Math.round(res.twoYearDifference).toLocaleString()}원의 순주거비 차이가 발생합니다.`;
    }

    monthlyDiff.textContent = Math.round(res.monthlyDifference).toLocaleString() + "원";
    twoYearDiff.textContent = Math.round(res.twoYearDifference).toLocaleString() + "원";
  }

  form.addEventListener("input", update);
  form.addEventListener("change", update);
  update();
});
