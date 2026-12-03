/**
 * Tool 493: 2026년 근로장려금 및 자녀장려금 계산기
 * Pure deterministic ESM module.
 *
 * 법적 근거:
 * - 자격 판정(부부합산 총소득): 조세특례제한법 제100조의3(근로장려금), 제100조의28(자녀장려금)
 *   · 총소득 = 근로·사업·종교인·이자·배당·연금·기타소득 합계
 * - 지급액 산정(총급여액 등): 조세특례제한법 제100조의5, 제100조의29 및
 *   조세특례제한법 시행령 [별표 11] 근로장려금 산정표 · [별표 11의2] 자녀장려금 산정표
 *   · 총급여액 등 = 근로·사업·종교인 소득 합계 (이자·배당·연금·기타소득 제외)
 */

export const EITC_LIMITS = {
  single: {
    incomeLimit: 22000000,
    maxAmount: 1650000,
    incThresh: 4000000,
    decThresh: 9000000,
    minEarned: 40000
  },
  singleEarner: {
    incomeLimit: 32000000,
    maxAmount: 2850000,
    incThresh: 7000000,
    decThresh: 14000000,
    minEarned: 40000
  },
  dualEarner: {
    incomeLimit: 44000000,
    maxAmount: 3300000,
    incThresh: 8000000,
    decThresh: 17000000,
    minEarned: 6000000
  }
};

export const CTC_INCOME_LIMIT = 70000000;          // 부부합산 총소득 7,000만 원 미만
export const CTC_MAX_PER_CHILD = 1000000;          // 자녀 1인당 최대 100만 원
export const ASSET_REDUCTION_MIN = 170000000;      // 1억 7,000만 원 이상 (50% 감액 시작)
export const ASSET_CUTOFF = 240000000;             // 2억 4,000만 원 이상 (지급 제외)
export const DUAL_EARNER_MIN_PER_SPOUSE = 3000000; // 맞벌이 가구 부부 각 총급여액 등 300만 원 이상
export const DUAL_EARNER_MIN_COMBINED_EARNED = 6000000;

export const ESTIMATE_NOTICE =
  '조특법 시행령 산정표 기준 모의 추정치(실제 지급액·신청요건은 국세청 홈택스·심사 확인)';
export const CALCULATION_BASIS =
  '조세특례제한법 시행령 별표 11(근로장려금 산정표) · 별표 11의2(자녀장려금 산정표)';

function ceilDiv(numerator, denominator) {
  return Math.floor((numerator + denominator - 1) / denominator);
}

/**
 * 조세특례제한법 시행령 [별표 11] 근로장려금 산정표(1,000원 단위) 조회
 * 입력: 가구 유형, 총급여액 등 (근로·사업·종교인 소득)
 */
export function calcEitcTableAmount(householdType, earnedIncomeForCalc) {
  const x = Math.floor(Math.max(0, Number(earnedIncomeForCalc) || 0));

  if (householdType === 'single') {
    if (x < 40000 || x >= 21881900) return 0;
    if (x < 70000) return 29000;
    if (x < 100000) return 42000;
    if (x >= 21800000) return 26000;
    if (x >= 21770000) return 30000;

    const bLo = Math.floor(x / 100000) * 100000;
    const bHi = bLo + 100000;
    if (bHi <= 4000000) {
      return ceilDiv(bHi * 1650, 4000000) * 1000;
    }
    if (bLo < 9000000) {
      return 1650000;
    }
    return (1650 - Math.floor(((bLo - 9000000) * 1650) / 13000000)) * 1000;
  }

  if (householdType === 'singleEarner') {
    if (x < 40000 || x >= 31905300) return 0;
    if (x < 70000) return 29000;
    if (x < 100000) return 42000;
    if (x >= 31900000) return 16000;
    if (x >= 31810600) return 30000;

    const bLo = Math.floor(x / 100000) * 100000;
    const bHi = bLo + 100000;
    if (bHi <= 4000000) {
      return ceilDiv(bHi * 1650, 4000000) * 1000;
    }
    if (bHi <= 7000000) {
      return ceilDiv(bHi * 2850, 7000000) * 1000;
    }
    if (bLo < 14000000) {
      return 2850000;
    }
    return (2850 - Math.floor(((bLo - 14000000) * 2850) / 18000000)) * 1000;
  }

  if (householdType === 'dualEarner') {
    if (x < 6000000 || x >= 43877300) return 0;
    if (x >= 43800000) return 25000;
    if (x >= 43754600) return 30000;
    // 별표 11 단독·홑벌이 상한 경계 세분 구간 일치
    if (x >= 21770000 && x < 21800000) return 2717000;
    if (x >= 21881900 && x < 21900000) return 2704000;
    if (x >= 31810600 && x < 31900000) return 1490000;

    const bLo = Math.floor(x / 100000) * 100000;
    const bHi = bLo + 100000;
    if (bHi <= 8000000) {
      return ceilDiv(bHi * 3300, 8000000) * 1000;
    }
    if (bLo < 17000000) {
      return 3300000;
    }
    return (3300 - Math.floor(((bLo - 17000000) * 3300) / 27000000)) * 1000;
  }

  return 0;
}

/**
 * 조세특례제한법 시행령 [별표 11의2] 자녀장려금 산정표(자녀 1명당, 1,000원 단위) 조회
 * 입력: 가구 유형, 총급여액 등 (근로·사업·종교인 소득)
 */
export function calcCtcTableAmountPerChild(householdType, earnedIncomeForCalc) {
  const x = Math.floor(Math.max(0, Number(earnedIncomeForCalc) || 0));

  if (householdType === 'singleEarner') {
    if (x < 40000 || x >= CTC_INCOME_LIMIT) return 0;
    if (x < 21500000) return CTC_MAX_PER_CHILD;
    const bLo = Math.floor(x / 500000) * 500000;
    return (1000 - Math.floor(((bLo - 21000000) * 500) / 49000000)) * 1000;
  }

  if (householdType === 'dualEarner') {
    if (x < 6000000 || x >= CTC_INCOME_LIMIT) return 0;
    if (x < 25500000) return CTC_MAX_PER_CHILD;
    const bLo = Math.floor(x / 500000) * 500000;
    return (1000 - Math.floor(((bLo - 25000000) * 500) / 45000000)) * 1000;
  }

  return 0;
}

/**
 * 근로장려금 산정액 계산
 * - 자격 상한 판정: totalIncome (부부합산 총소득) < 가구유형별 상한 (2,200만 / 3,200만 / 4,400만 원)
 * - 지급액 산정: earnedIncomeForCalc (총급여액 등) 기준 별표 11 산정표 적용
 */
export function calcEitcAmount(householdType, earnedIncomeForCalc, totalIncome = earnedIncomeForCalc) {
  const conf = EITC_LIMITS[householdType];
  const eligibilityIncome = Math.max(0, Number(totalIncome) || 0);
  const calcEarned = Math.max(0, Number(earnedIncomeForCalc) || 0);
  if (!conf || calcEarned <= 0 || eligibilityIncome >= conf.incomeLimit) return 0;

  return calcEitcTableAmount(householdType, calcEarned);
}

/**
 * 자녀장려금 산정액 계산
 * - 자격 상한 판정: totalIncome (부부합산 총소득) < 7,000만 원, 단독가구 제외
 * - 지급액 산정: earnedIncomeForCalc (총급여액 등) 기준 별표 11의2 산정표 × 자녀 수
 */
export function calcCtcAmount(householdType, earnedIncomeForCalc, childCount, totalIncome = earnedIncomeForCalc) {
  const children = Math.floor(Math.max(0, Number(childCount) || 0));
  const eligibilityIncome = Math.max(0, Number(totalIncome) || 0);
  const calcEarned = Math.max(0, Number(earnedIncomeForCalc) || 0);

  if (children <= 0 || householdType === 'single' || calcEarned <= 0 || eligibilityIncome >= CTC_INCOME_LIMIT) {
    return 0;
  }
  return calcCtcTableAmountPerChild(householdType, calcEarned) * children;
}

/**
 * 통합 근로장려금 & 자녀장려금 계산기
 *
 * 권장 파라미터:
 * - totalIncome: 부부합산 연간 총소득 (자격 판정용: 근로+사업+종교인+이자·배당·연금·기타)
 * - earnedIncomeForCalc: 총급여액 등 (지급액 산정용: 근로·사업·종교인 소득)
 *
 * 하위 호환:
 * - legacy `params.income`만 전달된 경우 양쪽에 동일 값을 적용하되
 *   `needsIncomeSeparationReview: true`를 반환하여 분리 입력 검토 필요를 표시한다.
 */
export function calcEarnedIncomeChildTaxCredit(params = {}) {
  const householdType = EITC_LIMITS[params.householdType] ? params.householdType : 'dualEarner';
  const conf = EITC_LIMITS[householdType];

  const hasTotalIncome =
    params.totalIncome !== undefined && params.totalIncome !== null && params.totalIncome !== '';
  const hasEarnedIncome =
    params.earnedIncomeForCalc !== undefined &&
    params.earnedIncomeForCalc !== null &&
    params.earnedIncomeForCalc !== '';

  const needsIncomeSeparationReview = !(hasTotalIncome && hasEarnedIncome);
  const legacyIncome = Math.max(0, Number(params.income) || 0);

  const totalIncome = hasTotalIncome
    ? Math.max(0, Number(params.totalIncome) || 0)
    : hasEarnedIncome
      ? Math.max(0, Number(params.earnedIncomeForCalc) || 0)
      : legacyIncome;

  const earnedIncomeForCalc = hasEarnedIncome
    ? Math.max(0, Number(params.earnedIncomeForCalc) || 0)
    : hasTotalIncome
      ? totalIncome
      : legacyIncome;

  const totalAssets = Math.max(0, Number(params.totalAssets) || 0);
  const childCount = Math.floor(Math.max(0, Number(params.childCount) || 0));

  // 1. 소득 자격 판정 (부부합산 총소득 기준) 및 맞벌이 최소 총급여액 등 확인
  const isEitcTotalIncomeWithinLimit = totalIncome < conf.incomeLimit;
  const isCtcTotalIncomeWithinLimit = householdType !== 'single' && childCount > 0 && totalIncome < CTC_INCOME_LIMIT;
  const dualEarnerMinEarnedMet =
    householdType !== 'dualEarner' || earnedIncomeForCalc >= DUAL_EARNER_MIN_COMBINED_EARNED;
  const hasIncomeInconsistency = totalIncome < earnedIncomeForCalc;

  // 2. 기초 산정액 (총급여액 등 기준 별표 11 · 별표 11의2 산정표)
  const rawEitc = calcEitcAmount(householdType, earnedIncomeForCalc, totalIncome);
  const rawCtc = calcCtcAmount(householdType, earnedIncomeForCalc, childCount, totalIncome);

  // 3. 재산 기준 판정 (1억 7,000만 원 이상 50% 감액, 2억 4,000만 원 이상 제외)
  let assetMultiplier = 1.0;
  let assetStatus = 'NORMAL'; // NORMAL, REDUCED_50, INELIGIBLE

  if (totalAssets >= ASSET_CUTOFF) {
    assetMultiplier = 0.0;
    assetStatus = 'INELIGIBLE';
  } else if (totalAssets >= ASSET_REDUCTION_MIN) {
    assetMultiplier = 0.5;
    assetStatus = 'REDUCED_50';
  }

  // 4. 최종 모의 추정 지급액
  const finalEitc = Math.round(rawEitc * assetMultiplier);
  const finalCtc = Math.round(rawCtc * assetMultiplier);
  const totalPayment = finalEitc + finalCtc;

  // 5. 자격 상태
  const isEitcEligible = finalEitc > 0;
  const isCtcEligible = finalCtc > 0;

  return {
    householdType,
    income: totalIncome,
    totalIncome,
    earnedIncomeForCalc,
    needsIncomeSeparationReview,
    hasIncomeInconsistency,
    dualEarnerMinEarnedMet,
    isEitcTotalIncomeWithinLimit,
    isCtcTotalIncomeWithinLimit,
    totalAssets,
    childCount,
    rawEitc,
    rawCtc,
    assetMultiplier,
    assetStatus,
    finalEitc,
    finalCtc,
    totalPayment,
    isEitcEligible,
    isCtcEligible,
    estimateNotice: ESTIMATE_NOTICE,
    calculationBasis: CALCULATION_BASIS
  };
}
