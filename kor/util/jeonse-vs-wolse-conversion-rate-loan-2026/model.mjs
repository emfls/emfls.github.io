/**
 * 2026년 전세 vs 월세 전환율 및 순주거비 비교 모델
 * 주택임대차보호법 제7조의2 · 시행령 제9조 (min(10%, 한국은행 기준금리 + 2.00%p))
 */

export const CURRENT_BOK_RATE_PCT = 3.25;
export const CURRENT_BOK_RATE_BPS = 325;
export const CURRENT_BOK_EFFECTIVE_DATE = "2026-11-26";
export const STATUTORY_SPREAD_BPS = 200;
export const STATUTORY_MAX_BPS = 1000;

function parseStrictIsoDate(iso) {
  if (typeof iso !== "string") return null;
  const trimmed = iso.trim();
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(trimmed);
  if (!m) return null;
  const y = Number(m[1]);
  const mo = Number(m[2]);
  const d = Number(m[3]);
  const ms = Date.UTC(y, mo - 1, d);
  const dt = new Date(ms);
  if (
    Number.isNaN(ms) ||
    dt.getUTCFullYear() !== y ||
    dt.getUTCMonth() !== mo - 1 ||
    dt.getUTCDate() !== d
  ) {
    return null;
  }
  return trimmed;
}

export function calculateJeonseVsWolse(params = {}) {
  const jeonseDeposit = Math.max(0, Math.round(Number(params.jeonseDeposit) || 0));
  const jeonseOwnFunds = Math.max(0, Math.round(Number(params.jeonseOwnFunds) || 0));
  const jeonseLoanRate = Math.max(0, Number(params.jeonseLoanRate) || 0);
  const opportunityRate = Math.max(
    0,
    params.opportunityRate !== undefined && params.opportunityRate !== null && params.opportunityRate !== ""
      ? Number(params.opportunityRate)
      : 3.2
  );
  const guaranteeFeeRate = Math.max(
    0,
    params.guaranteeFeeRate !== undefined && params.guaranteeFeeRate !== null && params.guaranteeFeeRate !== ""
      ? Number(params.guaranteeFeeRate)
      : 0.128
  );

  const wolseDeposit = Math.max(0, Math.round(Number(params.wolseDeposit) || 0));
  const monthlyRent = Math.max(0, Math.round(Number(params.monthlyRent) || 0));
  const existingMonthlyRent = Math.max(0, Math.round(Number(params.existingMonthlyRent) || 0));
  const totalSalary = Math.max(0, Math.round(Number(params.totalSalary) || 0));
  const isHomelessHead = Boolean(params.isHomelessHead);
  const isEligibleHouse = Boolean(params.isEligibleHouse);

  const conversionType = params.conversionType || "existing_residential_conversion";
  const conversionDate = parseStrictIsoDate(
    params.conversionDate !== undefined ? params.conversionDate : "2026-12-04"
  );
  const hasExplicitBok =
    params.bokBaseRate !== undefined && params.bokBaseRate !== null && params.bokBaseRate !== "";
  const rawBokRate = hasExplicitBok ? Number(params.bokBaseRate) : CURRENT_BOK_RATE_PCT;
  const bokRateValid = !Number.isNaN(rawBokRate) && Number.isFinite(rawBokRate) && rawBokRate >= 0;
  const bokBaseRate = bokRateValid ? rawBokRate : CURRENT_BOK_RATE_PCT;

  const isHistoricalDate = Boolean(conversionDate && conversionDate < CURRENT_BOK_EFFECTIVE_DATE);
  const pastRateConfirmed = isHistoricalDate
    ? hasExplicitBok && params.bokRateConfirmed === true
    : params.bokRateConfirmed !== false;

  const depositDelta = jeonseDeposit - wolseDeposit;
  const depositDiff = Math.max(0, depositDelta);
  const actualRentIncrease = monthlyRent - existingMonthlyRent;

  // 1. 주택임대차보호법 제7조의2 · 시행령 제9조 적용 가능성 및 정수 BigInt 경계 판정
  let statutoryStatus = "APPLICABLE";
  let statutoryVerdict = "WITHIN_CAP";
  let reviewReason = "";

  if (conversionType !== "existing_residential_conversion") {
    statutoryStatus = "REVIEW";
    statutoryVerdict = "REVIEW";
    reviewReason =
      conversionType === "reverse_conversion"
        ? "월세에서 보증금으로 올리는 역전환에는 제7조의2 전환율 상한이 직접 적용되지 않아 일반 주거비 비교만 표시합니다."
        : "신규 계약·두 매물 단순 비교 또는 계약 성격 불명 상태는 제7조의2 적용 대상 여부가 확정되지 않아 법정 판정을 보류(REVIEW)하고 일반 비용 비교만 표시합니다.";
  } else if (!conversionDate) {
    statutoryStatus = "REVIEW";
    statutoryVerdict = "REVIEW";
    reviewReason = "전환(합의) 기준일이 확인되지 않아 당시 기준금리 및 법정 상한 적용을 보류(REVIEW)합니다.";
  } else if (!bokRateValid || (isHistoricalDate && !pastRateConfirmed)) {
    statutoryStatus = "REVIEW";
    statutoryVerdict = "REVIEW";
    reviewReason = `기준일(${conversionDate})은 2026-11-26 한국은행 3.25% 결정 이전 시점입니다. 당시 한국은행 기준금리를 직접 확인·체크해 주세요.`;
  } else if (depositDelta <= 0 || actualRentIncrease < 0) {
    statutoryStatus = "NOT_APPLICABLE";
    statutoryVerdict = "NOT_APPLICABLE";
    reviewReason =
      depositDelta <= 0
        ? "보증금 감소분(전세 보증금 - 월세 보증금)이 0원 이하이므로 보증금의 월세 전환 상한 산정 대상이 아닙니다."
        : "신규 약정 월세가 기존 월세보다 낮아 월세 증액 상한 초과 여부를 적용할 수 없습니다.";
  }

  let bokBps = CURRENT_BOK_RATE_BPS;
  let limitBps = Math.min(STATUTORY_MAX_BPS, CURRENT_BOK_RATE_BPS + STATUTORY_SPREAD_BPS);
  let legalConversionRate = null;
  let legalMaxMonthlyRent = null;
  let actualConversionRate = null;
  let isLegalRateExceeded = null;
  let monthlyExcessAmount = 0;
  let statutorySummaryText = reviewReason;

  if (statutoryStatus === "APPLICABLE") {
    bokBps = Math.round(bokBaseRate * 100);
    limitBps = Math.min(STATUTORY_MAX_BPS, bokBps + STATUTORY_SPREAD_BPS);
    legalConversionRate = limitBps / 100;

    // 반올림 오차 없는 순수 정수 비교: actualRentIncrease * 120000 > depositDelta * limitBps
    const lhs = BigInt(actualRentIncrease) * 120000n;
    const rhs = BigInt(depositDelta) * BigInt(limitBps);
    isLegalRateExceeded = lhs > rhs;
    legalMaxMonthlyRent = Number((BigInt(depositDelta) * BigInt(limitBps)) / 120000n);
    monthlyExcessAmount = isLegalRateExceeded ? actualRentIncrease - legalMaxMonthlyRent : 0;
    actualConversionRate = (actualRentIncrease * 12 * 100) / depositDelta;
    statutoryVerdict = isLegalRateExceeded ? "EXCEEDED" : "WITHIN_CAP";
    statutorySummaryText = isLegalRateExceeded
      ? `입력한 전환 조건 기준 법정 월세 증액 상한(${legalMaxMonthlyRent.toLocaleString()}원)을 월 ${monthlyExcessAmount.toLocaleString()}원 초과했습니다. 초과 청구분 반환 여부 외 계약 전체의 적법성은 별도 법률 검토가 필요합니다.`
      : `이 항목의 법정 전환 상한(${legalConversionRate.toFixed(2)}%, 월 ${legalMaxMonthlyRent.toLocaleString()}원) 이내입니다. (개별 계약 전체의 적법성을 보증하지 않습니다.)`;
  }

  // 2. 전세(Plan A) 일반 주거비용 분석
  const jeonseLoanAmount = Math.max(0, jeonseDeposit - jeonseOwnFunds);
  const monthlyJeonseLoanInterest = Math.round((jeonseLoanAmount * (jeonseLoanRate / 100)) / 12);
  const monthlyJeonseOpportunity = Math.round((jeonseOwnFunds * (opportunityRate / 100)) / 12);
  const monthlyGuaranteeFee = Math.round((jeonseDeposit * (guaranteeFeeRate / 100)) / 12);
  const totalMonthlyJeonseCost = monthlyJeonseLoanInterest + monthlyJeonseOpportunity + monthlyGuaranteeFee;

  // 3. 월세(Plan B) 세액공제 분석 (2026 조특법 제95조의2)
  let taxDeductionRate = 0;
  if (isHomelessHead && isEligibleHouse) {
    if (totalSalary <= 55000000) {
      taxDeductionRate = 0.17;
    } else if (totalSalary <= 80000000) {
      taxDeductionRate = 0.15;
    }
  }

  const annualRentTotal = monthlyRent * 12;
  const eligibleRentForDeduction = Math.min(annualRentTotal, 10000000);
  const annualTaxRefund = Math.round(eligibleRentForDeduction * taxDeductionRate);
  const monthlyEffectiveTaxRefund = Math.round(annualTaxRefund / 12);

  const monthlyWolseDepositOpportunity = Math.round((wolseDeposit * (opportunityRate / 100)) / 12);
  const remainingFunds = Math.max(0, jeonseOwnFunds - wolseDeposit);
  const monthlyRemainingFundsYield = Math.round((remainingFunds * (opportunityRate / 100)) / 12);
  const totalMonthlyWolseCost = Math.round(
    monthlyRent - monthlyEffectiveTaxRefund + monthlyWolseDepositOpportunity - monthlyRemainingFundsYield
  );

  // 4. 전세 vs 월세 비교 판정
  const monthlyDifference = Math.abs(totalMonthlyJeonseCost - totalMonthlyWolseCost);
  const twoYearDifference = monthlyDifference * 24;
  const recommendedPlan = totalMonthlyJeonseCost < totalMonthlyWolseCost ? "JEONSE" : "WOLSE";

  return {
    currentBokRatePct: CURRENT_BOK_RATE_PCT,
    currentBokEffectiveDate: CURRENT_BOK_EFFECTIVE_DATE,
    conversionType,
    conversionDate,
    bokBaseRate,
    bokBps,
    limitBps,
    statutoryStatus,
    statutoryVerdict,
    reviewReason,
    statutorySummaryText,
    legalConversionRate,
    depositDelta,
    depositDiff,
    actualRentIncrease,
    legalMaxMonthlyRent,
    monthlyExcessAmount,
    actualConversionRate,
    isLegalRateExceeded,
    jeonseLoanAmount,
    monthlyJeonseLoanInterest,
    monthlyJeonseOpportunity,
    monthlyGuaranteeFee,
    totalMonthlyJeonseCost,
    taxDeductionRate,
    annualTaxRefund,
    monthlyEffectiveTaxRefund,
    monthlyWolseDepositOpportunity,
    monthlyRemainingFundsYield,
    totalMonthlyWolseCost,
    monthlyDifference,
    twoYearDifference,
    recommendedPlan
  };
}
