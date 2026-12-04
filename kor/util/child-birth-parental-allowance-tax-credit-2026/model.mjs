/**
 * 2026~2030년 출산·양육 정부 지원금(첫만남이용권·부모급여·아동수당) 및
 * 연말정산 자녀세액공제 법정 한도 분리 산정 모델
 *
 * 주요 반영 법령:
 * - 소득세법 제59조의2 및 법률 제21548호 부칙 제2조 (일반 자녀세액공제 연령 단계 상향 및 2017년생 경과조치, 출산·입양 별도 공제)
 * - 아동수당법 제10조 및 법률 제21489호 개정 체계 (2026~2030년 지급 상한 연령 단계 확대 및 지역별 차등 단가·지역사랑상품권 가산)
 */

export const CHILD_ALLOWANCE_REGION_TIERS = Object.freeze({
  unknown: {
    key: "unknown",
    label: "지역 미확인 (거주지 시·군·구 선택 필요)",
    baseMonthly: null,
    allowsLocalVoucher: false,
  },
  metro_general: {
    key: "metro_general",
    label: "수도권·광역시 일반지역 (예: 서울·경기 일반)",
    baseMonthly: 100000,
    allowsLocalVoucher: false,
  },
  non_metro_general: {
    key: "non_metro_general",
    label: "비수도권 일반지역 (예: 충주 등 일반 시·군)",
    baseMonthly: 105000,
    allowsLocalVoucher: false,
  },
  depopulation_preferential: {
    key: "depopulation_preferential",
    label: "인구감소지역 우대지역 (행정안전부 지정 기준 확인)",
    baseMonthly: 110000,
    allowsLocalVoucher: true,
  },
  depopulation_special: {
    key: "depopulation_special",
    label: "인구감소지역 특별지원지역 (최고 구간)",
    baseMonthly: 120000,
    allowsLocalVoucher: true,
  },
});

const DAYCARE_VOUCHER_OFFSET_AGE0_MONTHLY = 540000;
const DAYCARE_VOUCHER_OFFSET_AGE1_MONTHLY = 500000;

/**
 * 연도별 아동수당 상한 만 나이('만 N세 미만')를 반환합니다.
 * @param {number} targetYear
 * @returns {number}
 */
export function getChildAllowanceAgeLimit(targetYear = 2026) {
  const y = Math.trunc(Number(targetYear)) || 2026;
  if (y <= 2025) return 8;
  if (y === 2026) return 9;
  if (y === 2027) return 10;
  if (y === 2028) return 11;
  if (y === 2029) return 12;
  return 13;
}

/**
 * 2026년 기준 지역 유형별 월 아동수당 단가(현금분·지역화폐 가산분)를 반환합니다.
 * 거주지 미확인("unknown")일 때는 추정 단가를 임의로 채우지 않고 null을 반환합니다.
 * @param {{regionTier?: string, useLocalVoucherBonus?: boolean}} params
 */
export function getChildAllowanceMonthlyRate2026({
  regionTier = "unknown",
  useLocalVoucherBonus = false,
} = {}) {
  const spec =
    CHILD_ALLOWANCE_REGION_TIERS[regionTier] ||
    CHILD_ALLOWANCE_REGION_TIERS.unknown;
  if (spec.baseMonthly === null) {
    return {
      status: "REVIEW_REGION_REQUIRED",
      regionTier: spec.key,
      regionLabel: spec.label,
      cashMonthly: null,
      voucherBonusMonthly: 0,
      totalMonthly: null,
    };
  }
  const voucherBonusMonthly =
    spec.allowsLocalVoucher && Boolean(useLocalVoucherBonus) ? 10000 : 0;
  return {
    status: "OK",
    regionTier: spec.key,
    regionLabel: spec.label,
    cashMonthly: spec.baseMonthly,
    voucherBonusMonthly,
    totalMonthly: spec.baseMonthly + voucherBonusMonthly,
  };
}

/**
 * 특정 연도(targetYear)에 출생(birthYear, birthMonth) 아동이 수령 가능한 아동수당 개월 수(0~12)를 계산합니다.
 * 2017년생은 아동수당법 경과 특례에 따라 2026~2029년 각 12개월, 2030년 만 13세 생일 전달까지 지급합니다.
 * @param {{targetYear?: number, birthYear: number, birthMonth?: number}} params
 * @returns {number}
 */
export function calculateChildAllowanceMonths({
  targetYear = 2026,
  birthYear,
  birthMonth = 1,
}) {
  const y = Math.trunc(Number(targetYear)) || 2026;
  const by = Math.trunc(Number(birthYear));
  const bm = Math.max(1, Math.min(12, Math.trunc(Number(birthMonth)) || 1));
  if (!Number.isFinite(by) || y < by) return 0;

  if (by === 2017 && y >= 2026 && y <= 2029) {
    return 12;
  }
  if (by === 2017 && y === 2030) {
    return Math.max(0, bm - 1);
  }
  if (by === 2017 && y > 2030) {
    return 0;
  }

  const limitAge = getChildAllowanceAgeLimit(y);
  let months = 0;
  for (let m = 1; m <= 12; m += 1) {
    if (y === by && m < bm) continue;
    const ageInMonth = m >= bm ? y - by : y - by - 1;
    if (ageInMonth >= 0 && ageInMonth < limitAge) {
      months += 1;
    }
  }
  return months;
}

/**
 * 소득세법 제59조의2 및 법률 제21548호 부칙 제2조 기준 대상 자녀의 일반 자녀세액공제 적격 여부를 판정합니다.
 * 2026~2029년 귀속은 연말 연령 단계 상향과 함께 2017년생이 경과조치 비적용(제외)으로 구분되며, 2030년(만 13세) 합류합니다.
 * @param {{taxYear?: number, childBirthYear: number, isBasicDeduction?: boolean}} params
 * @returns {boolean}
 */
export function isTargetChildEligibleForGeneralTaxCredit({
  taxYear = 2026,
  childBirthYear,
  isBasicDeduction = true,
}) {
  if (!isBasicDeduction) return false;
  const ty = Math.trunc(Number(taxYear)) || 2026;
  const by = Math.trunc(Number(childBirthYear));
  if (!Number.isFinite(by) || by > ty) return false;
  const minBirthYear = ty - 20; // 연말 기준 만 20세 이하 기본공제 연령 상한
  if (by < minBirthYear) return false;

  if (ty <= 2025) {
    return by <= ty - 8;
  }
  if (ty >= 2026 && ty <= 2029) {
    return by <= 2016;
  }
  return by <= ty - 13;
}

/**
 * 일반 자녀세액공제 적격 자녀 수(0명 포함)에 따른 산출세액 차감 법정 한도를 반환합니다.
 * 0명: 0원 / 1명: 25만 / 2명: 55만 / 3명+: 95만 + (N-3)*40만
 * @param {number} eligibleCount
 * @returns {number}
 */
export function calculateGeneralChildTaxCredit(eligibleCount) {
  const n = Math.max(0, Math.trunc(Number(eligibleCount) || 0));
  if (n <= 0) return 0;
  if (n === 1) return 250000;
  if (n === 2) return 550000;
  return 950000 + (n - 3) * 400000;
}

/**
 * 해당 귀속 연도 출생·입양 자녀 출생 순위별 추가 세액공제 한도를 반환합니다.
 * @param {{isBirthYear: boolean, childRank: number}} params
 * @returns {number}
 */
export function calculateBirthBonusTaxCredit({ isBirthYear, childRank }) {
  if (!isBirthYear) return 0;
  const rank = Math.max(1, Math.min(4, Math.trunc(Number(childRank) || 1)));
  if (rank === 1) return 300000;
  if (rank === 2) return 500000;
  return 700000;
}

/**
 * 특정 귀속 연도의 부모급여(0세 월 100만, 1세 월 50만) 현금/보육료 바우처 분리를 산정합니다.
 * @param {{targetYear: number, birthYear: number, birthMonth: number, useDaycare: boolean}} params
 */
export function calculateParentalAllowanceYear({
  targetYear,
  birthYear,
  birthMonth,
  useDaycare,
}) {
  const y = Math.trunc(Number(targetYear)) || 2026;
  const by = Math.trunc(Number(birthYear));
  const bm = Math.max(1, Math.min(12, Math.trunc(Number(birthMonth)) || 1));

  let age0Months = 0;
  let age1Months = 0;
  let grossTotal = 0;
  let cashTotal = 0;
  let daycareVoucherOffsetTotal = 0;

  if (Number.isFinite(by) && y >= by) {
    for (let m = 1; m <= 12; m += 1) {
      const monthsSinceBirth = (y - by) * 12 + (m - bm);
      if (monthsSinceBirth >= 0 && monthsSinceBirth <= 11) {
        age0Months += 1;
        grossTotal += 1000000;
        if (useDaycare) {
          daycareVoucherOffsetTotal += DAYCARE_VOUCHER_OFFSET_AGE0_MONTHLY;
          cashTotal += 1000000 - DAYCARE_VOUCHER_OFFSET_AGE0_MONTHLY;
        } else {
          cashTotal += 1000000;
        }
      } else if (monthsSinceBirth >= 12 && monthsSinceBirth <= 23) {
        age1Months += 1;
        grossTotal += 500000;
        if (useDaycare) {
          daycareVoucherOffsetTotal += DAYCARE_VOUCHER_OFFSET_AGE1_MONTHLY;
        } else {
          cashTotal += 500000;
        }
      }
    }
  }

  return {
    age0Months,
    age1Months,
    totalMonths: age0Months + age1Months,
    grossTotal,
    cashTotal,
    daycareVoucherOffsetTotal,
  };
}

/**
 * 2026~2030년 5개년 아동수당 지급 개월 수 타임라인을 반환합니다.
 * @param {{birthYear: number, birthMonth: number}} params
 */
export function calculateChildAllowanceSchedule2026To2030({
  birthYear,
  birthMonth,
}) {
  const years = [2026, 2027, 2028, 2029, 2030];
  const byYear = {};
  let fiveYearMonths = 0;
  for (const yr of years) {
    const m = calculateChildAllowanceMonths({
      targetYear: yr,
      birthYear,
      birthMonth,
    });
    byYear[yr] = m;
    fiveYearMonths += m;
  }
  return { byYear, fiveYearMonths };
}

/**
 * 통합 출산·양육 지원금 및 자녀세액공제 분리 계산기 진입 함수
 * 현금 지급 / 바우처·지역화폐 / 연말정산 세액공제 한도를 분리해 과대·혼동 집계를 방지합니다.
 * @param {Record<string, any>} params
 */
export function calculateChildSupport2026(params = {}) {
  const taxYear = Math.max(
    2025,
    Math.min(2030, Math.trunc(Number(params.taxYear ?? 2026)) || 2026)
  );
  const childBirthYear =
    params.childBirthYear !== undefined
      ? Math.trunc(Number(params.childBirthYear))
      : taxYear;
  const childBirthMonth = Math.max(
    1,
    Math.min(12, Math.trunc(Number(params.childBirthMonth ?? 1)) || 1)
  );
  const childRank = Math.max(
    1,
    Math.min(4, Math.trunc(Number(params.childRank ?? 1)) || 1)
  );
  const otherEligibleTaxCreditChildren = Math.max(
    0,
    Math.min(
      5,
      Math.trunc(Number(params.otherEligibleTaxCreditChildren ?? 0)) || 0
    )
  );
  const regionTier = params.regionTier ?? "unknown";
  const isBirthYear =
    params.isBirthYear !== undefined
      ? Boolean(params.isBirthYear)
      : childBirthYear === taxYear;
  const useLocalVoucherBonus = Boolean(params.useLocalVoucherBonus);
  const useDaycare = Boolean(params.useDaycare);
  const isBasicDeduction =
    params.isBasicDeduction !== undefined
      ? Boolean(params.isBasicDeduction)
      : true;

  // 1. 첫만남이용권 바우처 (당해 연도 출생 신생아 기준; 입양 등 당해 출생이 아닌 경우 별도 확인)
  const isVoucherNewborn = isBirthYear && childBirthYear === taxYear;
  const firstMeetingVoucher = isVoucherNewborn
    ? childRank === 1
      ? 2000000
      : 3000000
    : 0;

  // 2. 부모급여 (연령 0~23개월 기준, 어린이집 보육료 바우처 차액 반영)
  const parentalAllowance = calculateParentalAllowanceYear({
    targetYear: taxYear,
    birthYear: childBirthYear,
    birthMonth: childBirthMonth,
    useDaycare,
  });

  // 3. 아동수당 (연령 상한 2026~2030 + 2017년생 특례 + 지역 차등 단가)
  const allowanceRate = getChildAllowanceMonthlyRate2026({
    regionTier,
    useLocalVoucherBonus,
  });
  const childAllowanceMonths = calculateChildAllowanceMonths({
    targetYear: taxYear,
    birthYear: childBirthYear,
    birthMonth: childBirthMonth,
  });
  const childAllowanceAgeLimit = getChildAllowanceAgeLimit(taxYear);
  const schedule2026To2030 = calculateChildAllowanceSchedule2026To2030({
    birthYear: childBirthYear,
    birthMonth: childBirthMonth,
  });

  const allowanceKnown = allowanceRate.status === "OK";
  const childAllowanceCashYear = allowanceKnown
    ? childAllowanceMonths * allowanceRate.cashMonthly
    : null;
  const childAllowanceVoucherYear = allowanceKnown
    ? childAllowanceMonths * allowanceRate.voucherBonusMonthly
    : null;
  const childAllowanceTotalYear = allowanceKnown
    ? childAllowanceMonths * allowanceRate.totalMonthly
    : null;
  const childAllowanceHypothetical12mTotal = allowanceKnown
    ? 12 * allowanceRate.totalMonthly
    : null;

  // 4. 연말정산 자녀세액공제 법정 한도 (일반 자녀세액공제 + 출생·입양 추가공제 분리)
  const targetChildGeneralTaxCreditEligible =
    isTargetChildEligibleForGeneralTaxCredit({
      taxYear,
      childBirthYear,
      isBasicDeduction,
    });
  const eligibleGeneralTaxCreditChildren =
    (targetChildGeneralTaxCreditEligible ? 1 : 0) +
    otherEligibleTaxCreditChildren;
  const generalChildTaxCredit = calculateGeneralChildTaxCredit(
    eligibleGeneralTaxCreditChildren
  );
  const birthYearBonusCredit = calculateBirthBonusTaxCredit({
    isBirthYear,
    childRank,
  });
  const totalYearEndTaxCreditCap = generalChildTaxCredit + birthYearBonusCredit;

  // 5. 성격별 분리 집계 (현금 / 바우처·지역화폐 / 세액공제 한도 / 통합 참고값)
  const cashTotalYear = allowanceKnown
    ? parentalAllowance.cashTotal + childAllowanceCashYear
    : null;
  const voucherTotalYear = allowanceKnown
    ? firstMeetingVoucher +
      parentalAllowance.daycareVoucherOffsetTotal +
      childAllowanceVoucherYear
    : null;
  const taxCreditCapYear = totalYearEndTaxCreditCap;
  const combinedIllustrativeTotal = allowanceKnown
    ? cashTotalYear + voucherTotalYear + taxCreditCapYear
    : null;

  return {
    taxYear,
    childBirthYear,
    childBirthMonth,
    childRank,
    otherEligibleTaxCreditChildren,
    regionTier: allowanceRate.regionTier,
    regionLabel: allowanceRate.regionLabel,
    isBirthYear,
    useLocalVoucherBonus,
    useDaycare,
    isBasicDeduction,

    firstMeetingVoucher,
    parentalAllowance,

    childAllowance: {
      status: allowanceRate.status,
      ageLimitUnder: childAllowanceAgeLimit,
      months: childAllowanceMonths,
      monthlyCash: allowanceRate.cashMonthly,
      monthlyVoucherBonus: allowanceRate.voucherBonusMonthly,
      monthlyTotal: allowanceRate.totalMonthly,
      cashYear: childAllowanceCashYear,
      voucherYear: childAllowanceVoucherYear,
      annualTotal: childAllowanceTotalYear,
      hypothetical12MonthReference: childAllowanceHypothetical12mTotal,
      schedule2026To2030,
    },

    taxCredit: {
      targetChildGeneralEligible: targetChildGeneralTaxCreditEligible,
      eligibleGeneralChildrenCount: eligibleGeneralTaxCreditChildren,
      generalChildTaxCredit,
      birthYearBonusCredit,
      totalYearEndTaxCreditCap,
    },

    totals: {
      status: allowanceKnown ? "OK" : "REVIEW_REGION_REQUIRED",
      cashTotalYear,
      voucherTotalYear,
      taxCreditCapYear,
      combinedIllustrativeTotal,
    },
  };
}
