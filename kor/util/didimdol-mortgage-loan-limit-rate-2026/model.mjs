/**
 * Tool 478: 2026년 내집마련 디딤돌대출 예상 한도·자격 점검 & 예시 월 상환액 계산기
 * Pure deterministic ESM module.
 * - 신혼가구 10/19 소득 예외 경로 (부부합산 8,500만 초과 시 매수인·신혼요건 충족 & 신청인 본인 6,000만 이하)
 * - 신청 가구 유형(일반·생애최초·신혼·2자녀 이상)과 생애최초 여부(isFirstHome) 독립 입력 및 지역별 LTV 분기
 *   (수도권/규제 70%, 비수도권·비규제 80%, 지역 또는 생애최초 여부 미확인 시 70/80 시나리오 REVIEW)
 * - 2자녀 이상 일반 기준(7,000만) 분리 및 예시 가정 금리 명시
 */

export const MAX_NET_ASSET_LIMIT = 511000000; // 2026년 디딤돌 순자산 기준: 5억 1,100만 원 이하
export const NEWLYWED_EXCEPTION_SELF_INCOME_CAP = 60000000; // 10/19 예외 신청인 본인 연소득 6,000만 원 이하
export const FIRST_HOME_NON_METRO_UNREGULATED_LTV = 0.80; // 생애최초 비수도권·비규제지역 LTV 80% 상한

export const CRITERIA = {
  general: {
    name: '일반 무주택가구',
    maxLoanLimit: 200000000,     // 최대 2억 원
    maxAnnualIncome: 60000000,   // 부부합산 연소득 6,000만 원 이하
    maxHousePrice: 500000000,    // 주택가격 5억 원 이하
    defaultLtv: 0.70,
    assumedRatePercent: 3.15     // 시뮬레이션 예시 가정 금리 (공시·실제 금리 아님)
  },
  first_home: {
    name: '생애최초 주택구입자',
    maxLoanLimit: 240000000,     // 최대 2.4억 원
    maxAnnualIncome: 70000000,   // 부부합산 연소득 7,000만 원 이하
    maxHousePrice: 500000000,    // 주택가격 5억 원 이하
    defaultLtv: 0.70,
    nonMetroUnregulatedLtv: 0.80,
    assumedRatePercent: 2.85     // 시뮬레이션 예시 가정 금리 (공시·실제 금리 아님)
  },
  newlywed: {
    name: '신혼가구 (혼인 7년 이내·3개월 내 결혼예정)',
    maxLoanLimit: 320000000,     // 최대 3.2억 원
    maxAnnualIncome: 85000000,   // 부부합산 연소득 8,500만 원 이하 (초과 시 10/19 예외 심사 경로)
    maxHousePrice: 600000000,    // 주택가격 6억 원 이하
    defaultLtv: 0.70,
    assumedRatePercent: 2.45     // 시뮬레이션 예시 가정 금리 (공시·실제 금리 아님)
  },
  multi_child: {
    name: '2자녀 이상 가구 (일반 다자녀)',
    maxLoanLimit: 320000000,     // 최대 3.2억 원
    maxAnnualIncome: 70000000,   // 공식 일반 2자녀 이상 부부합산 연소득 7,000만 원 이하
    maxHousePrice: 600000000,    // 주택가격 6억 원 이하
    defaultLtv: 0.70,
    assumedRatePercent: 2.45     // 시뮬레이션 예시 가정 금리 (공시·실제 금리 아님)
  }
};

export const ILLUSTRATIVE_COMMERCIAL_RATE_PERCENT = 4.50; // 비교용 예시 가정 금리 (연 4.50%)

function normalizeTriBool(val) {
  if (val === true || val === 'true' || val === 'yes') return true;
  if (val === false || val === 'false' || val === 'no') return false;
  return 'unknown';
}

function normalizeRegionType(val) {
  if (val === 'metro_or_regulated' || val === 'non_metro_unregulated') return val;
  return 'unknown';
}

function normalizeFirstHome(categoryKey, val) {
  if (categoryKey === 'first_home') return true;
  if (val === undefined || val === null || val === '') return false; // legacy caller backward-compat
  return normalizeTriBool(val);
}

function calcMonthlyEqualPayment(principal, annualRatePct, termMonths) {
  const r = (annualRatePct / 100) / 12;
  if (principal <= 0 || termMonths <= 0) {
    return { monthly: 0, totalInterest: 0 };
  }
  if (r <= 0) {
    return { monthly: principal / termMonths, totalInterest: 0 };
  }
  const factor = Math.pow(1 + r, termMonths);
  const monthly = principal * (r * factor) / (factor - 1);
  return { monthly, totalInterest: (monthly * termMonths) - principal };
}

/**
 * 디딤돌대출 자격 경로 판정 및 LTV 기준 예상 상한 산출 (실제 심사·승인 확약 아님)
 * @param {Object} params
 */
export function calcDidimdolLoan(params = {}) {
  const categoryKey = params.category && CRITERIA[params.category] ? params.category : 'general';
  const cfg = CRITERIA[categoryKey];

  const annualIncome = Math.max(0, Number(params.annualIncome) || 0);
  const housePrice = Math.max(0, Number(params.housePrice) || 0);
  const netAsset = Math.max(0, Number(params.netAsset) || 0);
  const desiredLoanAmount = Math.max(0, Number(params.desiredLoanAmount) || 0);
  const termYears = Math.max(10, Math.min(30, parseInt(params.termYears, 10) || 30));
  const termMonths = termYears * 12;

  const rawAppIncome = params.applicantIncome;
  const hasApplicantIncome = rawAppIncome !== undefined && rawAppIncome !== null && rawAppIncome !== '' && Number.isFinite(Number(rawAppIncome));
  const applicantIncome = hasApplicantIncome ? Math.max(0, Number(rawAppIncome)) : null;
  const isBuyerOnContract = normalizeTriBool(params.isBuyerOnContract);
  const isNewlywedVerified = normalizeTriBool(params.isNewlywedVerified);
  const effectiveFirstHome = normalizeFirstHome(categoryKey, params.isFirstHome);
  const isCompositeFirstHome = categoryKey !== 'first_home' && effectiveFirstHome !== false;
  const regionType = normalizeRegionType(params.regionType);

  const appliedRatePercent = Number.isFinite(Number(params.assumedRatePercent)) && Number(params.assumedRatePercent) > 0
    ? Number(params.assumedRatePercent)
    : cfg.assumedRatePercent;
  const commercialRatePercent = Number.isFinite(Number(params.commercialRatePercent)) && Number(params.commercialRatePercent) > 0
    ? Number(params.commercialRatePercent)
    : ILLUSTRATIVE_COMMERCIAL_RATE_PERCENT;

  // 1. 주택가격·순자산(부부합산 공통)
  const isHousePriceEligible = housePrice <= cfg.maxHousePrice;
  const isNetAssetEligible = netAsset <= MAX_NET_ASSET_LIMIT;

  // 2. 소득 경로 판정 (신혼 10/19 예외 포함)
  let isIncomeEligible = annualIncome <= cfg.maxAnnualIncome;
  let incomePath = isIncomeEligible ? 'standard' : 'ineligible';
  let isExceptionPath = false;
  let needsExceptionReview = false;
  let incomeNote = isIncomeEligible
    ? '기본 부부합산 소득 기준 충족'
    : '부부합산 연소득 기준 초과';

  if (categoryKey === 'newlywed') {
    if (annualIncome <= cfg.maxAnnualIncome) {
      isIncomeEligible = true;
      incomePath = 'newlywed_standard';
      incomeNote = '신혼가구 기본 부부합산 8,500만 원 이하 충족';
    } else {
      if (!hasApplicantIncome) {
        isIncomeEligible = false;
        incomePath = 'newlywed_exception_check_needed';
        needsExceptionReview = true;
        incomeNote = '부부합산 8,500만 원 초과: 10/19 예외(신청인 본인 6,000만 이하·매수인·혼인요건) 확인 필요(REVIEW)';
      } else if (applicantIncome <= NEWLYWED_EXCEPTION_SELF_INCOME_CAP) {
        if (isBuyerOnContract === true && isNewlywedVerified === true) {
          isIncomeEligible = true;
          incomePath = 'newlywed_1019_exception';
          isExceptionPath = true;
          incomeNote = '10/19 신혼 소득 예외 경로 (합산 초과·매수인·신혼요건 충족·신청인 6,000만 이하 · 가산금리·1인 DTI 심사 필요)';
        } else if (isBuyerOnContract === false || isNewlywedVerified === false) {
          isIncomeEligible = false;
          incomePath = 'ineligible_exception_condition';
          incomeNote = '매매계약 매수인 본인 또는 혼인요건(7년 이내·3개월 내 예정) 미충족으로 예외 해당 없음';
        } else {
          isIncomeEligible = false;
          incomePath = 'newlywed_exception_unverified';
          needsExceptionReview = true;
          incomeNote = '신청인 6,000만 원 이하이나 매수인·혼인요건 미확인(REVIEW · 예외 적용 가능성 확인 필요)';
        }
      } else {
        isIncomeEligible = false;
        incomePath = 'ineligible';
        incomeNote = '부부합산 8,500만 원 및 신청인 본인 6,000만 원 모두 초과 (예외 해당 없음)';
      }
    }
  } else if (categoryKey === 'multi_child' && !isIncomeEligible) {
    incomeNote = '일반 2자녀 이상 부부합산 7,000만 원 초과 (신혼 요건 중첩 시 신혼가구에서 8,500만·예외 별도 확인)';
  }

  // 3. 생애최초 여부(독립 조건) 및 지역별 LTV 분기
  let ltvRatio = cfg.defaultLtv;
  let ltvReviewRequired = false;
  let ltvScenarios = null;
  let ltvNote = '일반 기본 LTV 최대 70% 기준 적용';

  const buildLtvScenarios = () => ({
    metroOrRegulated70: Math.round(Math.min(desiredLoanAmount, cfg.maxLoanLimit, housePrice * cfg.defaultLtv)),
    nonMetroUnregulated80: Math.round(Math.min(desiredLoanAmount, cfg.maxLoanLimit, housePrice * FIRST_HOME_NON_METRO_UNREGULATED_LTV))
  });

  if (effectiveFirstHome === true) {
    if (regionType === 'non_metro_unregulated') {
      ltvRatio = FIRST_HOME_NON_METRO_UNREGULATED_LTV;
      ltvNote = isCompositeFirstHome
        ? `${cfg.name} + 생애최초(비수도권·비규제) LTV 80% 기준 산출 (상품 한도·지역 LTV 동시 적용 여부 및 DTI·방공제·보증은 기금/공사 심사 필요)`
        : '생애최초 비수도권·비규제지역 LTV 최대 80% 기준 적용';
    } else if (regionType === 'metro_or_regulated') {
      ltvRatio = cfg.defaultLtv;
      ltvNote = isCompositeFirstHome
        ? `${cfg.name} + 생애최초(수도권·규제지역) LTV 70% 기준 적용`
        : '생애최초 수도권·규제지역 LTV 최대 70% 기준 적용';
    } else {
      ltvRatio = null;
      ltvReviewRequired = true;
      ltvScenarios = buildLtvScenarios();
      ltvNote = isCompositeFirstHome
        ? `${cfg.name} + 생애최초 소재 지역 미확인(REVIEW · 수도권·규제 70% vs 비수도권·비규제 80% 시나리오 병기, 동시 적용·DTI·방공제·보증 심사 필요)`
        : '생애최초 소재 지역 미확인(REVIEW · 수도권·규제 70% vs 비수도권·비규제 80% 시나리오 병기)';
    }
  } else if (effectiveFirstHome === 'unknown') {
    ltvRatio = null;
    ltvReviewRequired = true;
    ltvScenarios = buildLtvScenarios();
    ltvNote = `${cfg.name} · 생애최초 주택구입 여부 미확인(REVIEW · 일반/수도권·규제 70% vs 비수도권·비규제 생애최초 80% 시나리오 병기, 기금/공사 심사 필요)`;
  }

  // 4. 종합 판정 및 LTV 기준 예상 상한 (실제 승인 결과 아님)
  let eligibilityStatus = 'INELIGIBLE';
  let isAllEligible = false;
  let estimatedMaxLoanAmount = 0;

  if (!isHousePriceEligible || !isNetAssetEligible) {
    eligibilityStatus = 'INELIGIBLE';
    isAllEligible = false;
    estimatedMaxLoanAmount = 0;
  } else if (incomePath === 'newlywed_1019_exception') {
    eligibilityStatus = 'EXCEPTION_REVIEW';
    isAllEligible = true;
    estimatedMaxLoanAmount = ltvReviewRequired
      ? ltvScenarios.metroOrRegulated70
      : Math.min(desiredLoanAmount, cfg.maxLoanLimit, housePrice * ltvRatio);
  } else if (needsExceptionReview) {
    eligibilityStatus = 'REVIEW_NEEDED';
    isAllEligible = false;
    estimatedMaxLoanAmount = 0;
  } else if (!isIncomeEligible) {
    eligibilityStatus = 'INELIGIBLE';
    isAllEligible = false;
    estimatedMaxLoanAmount = 0;
  } else if (ltvReviewRequired) {
    eligibilityStatus = 'REVIEW_NEEDED';
    isAllEligible = true; // 소득·가격·자산 충족, 생애최초/지역 확인에 따른 70/80% 분기
    estimatedMaxLoanAmount = ltvScenarios.metroOrRegulated70;
  } else {
    eligibilityStatus = 'ELIGIBLE';
    isAllEligible = true;
    estimatedMaxLoanAmount = Math.min(desiredLoanAmount, cfg.maxLoanLimit, housePrice * ltvRatio);
  }

  const roundedLoan = Math.round(estimatedMaxLoanAmount);
  const didimPay = calcMonthlyEqualPayment(roundedLoan, appliedRatePercent, termMonths);
  const commPay = calcMonthlyEqualPayment(roundedLoan, commercialRatePercent, termMonths);
  const monthlySavings = Math.max(0, commPay.monthly - didimPay.monthly);
  const totalInterestSavings = Math.max(0, commPay.totalInterest - didimPay.totalInterest);

  return {
    categoryKey,
    categoryName: cfg.name,
    isFirstHome: effectiveFirstHome,
    isCompositeFirstHome,
    isIncomeEligible,
    isHousePriceEligible,
    isNetAssetEligible,
    isAllEligible,
    eligibilityStatus,
    incomePath,
    isExceptionPath,
    needsExceptionReview,
    incomeNote,
    regionType,
    ltvRatio,
    ltvReviewRequired,
    ltvScenarios,
    ltvNote,
    cfgMaxLimit: cfg.maxLoanLimit,
    estimatedMaxLoanAmount: roundedLoan,
    approvedLoanAmount: roundedLoan, // backward-compat alias; UI labels as LTV 기준 예상 상한
    appliedRatePercent,
    commercialRatePercent,
    isIllustrativeRateAssumption: true,
    rateDisclaimer: '표시 금리는 상환액 비교용 예시 가정값이며 실제 공시·적용 금리(가산·우대 포함)는 주택도시기금·수탁은행에서 확인하세요.',
    limitDisclaimer: 'LTV 기준 예상 상한(실제 승인 확정 아님)이며 가구별 상품 한도와 생애최초 지역 LTV 동시 적용 여부, DTI 60% 이내·담보평가·선순위·방공제(소액임차보증금)·공사 보증 심사에 따라 달라집니다.',
    termYears,
    monthlyDidimdolPayment: Math.round(didimPay.monthly),
    totalDidimdolInterest: Math.round(didimPay.totalInterest),
    monthlyCommercialPayment: Math.round(commPay.monthly),
    monthlySavings: Math.round(monthlySavings),
    totalInterestSavings: Math.round(totalInterestSavings)
  };
}
