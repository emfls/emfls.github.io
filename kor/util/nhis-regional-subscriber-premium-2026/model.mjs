/**
 * 2026년 국민건강보험 지역가입자 보험료 계산 및 임의계속가입 비교 모델
 * - 재산 보험료 점수: 국민건강보험법 시행령 별표 4 공식 60등급 구간표 적용
 * - 단수 처리: 국민건강보험법 제84조 10원 미만 절사
 */

const PROPERTY_BANDS_60 = [
  [450, 22], [900, 44], [1350, 66], [1800, 97], [2250, 122], [2700, 146],
  [3150, 171], [3600, 195], [4050, 219], [4500, 244], [5020, 268], [5590, 294],
  [6220, 320], [6930, 344], [7710, 365], [8590, 386], [9570, 412], [10700, 439],
  [11900, 465], [13300, 490], [14800, 516], [16400, 535], [18300, 559], [20400, 586],
  [22700, 611], [25300, 637], [28100, 659], [31300, 681], [34900, 706], [38800, 731],
  [43200, 757], [48100, 785], [53600, 812], [59700, 841], [66500, 881], [74000, 921],
  [82400, 961], [91800, 1001], [103000, 1041], [114000, 1091], [127000, 1141], [142000, 1191],
  [158000, 1241], [176000, 1291], [196000, 1341], [218000, 1391], [242000, 1451], [270000, 1511],
  [300000, 1571], [330000, 1641], [363000, 1711], [399300, 1781], [439230, 1851], [483153, 1921],
  [531468, 1991], [584615, 2061], [643077, 2131], [707385, 2201], [778124, 2271], [Infinity, 2341]
];

function truncate10(val) {
  return Math.floor(Math.max(0, val) / 10) * 10;
}

export function calculateRegionalNhis2026(params) {
  const annualBusinessIncome = Math.max(0, Number(params.annualBusinessIncome) || 0);   // 사업/기타소득 (100% 반영)
  const annualSalaryPensionIncome = Math.max(0, Number(params.annualSalaryPensionIncome) || 0); // 근로/공적연금소득 (50% 반영)
  const annualFinancialIncome = Math.max(0, Number(params.annualFinancialIncome) || 0); // 이자/배당소득 (1천만 초과 시 100%)
  const propertyTaxBase = Math.max(0, Number(params.propertyTaxBase) || 0);             // 주택/토지 재산세 과세표준 (원)
  const jeonseDeposit = Math.max(0, Number(params.jeonseDeposit) || 0);                 // 전월세 보증금 (원, 30% 반영)
  const previousWorkplacePremium = Math.max(0, Number(params.previousWorkplacePremium) || 0); // 이전 직장 건강보험료 (임의계속 비교용)

  // 1. 소득보험료 산정 (소득정률제 7.19%, 연 336만 원 이하 최저보험료 기준 반영)
  let financialCounted = 0;
  if (annualFinancialIncome > 10000000) {
    financialCounted = annualFinancialIncome;
  }

  const countedAnnualIncome = annualBusinessIncome + Math.floor(annualSalaryPensionIncome * 0.50) + financialCounted;
  const nhisRate = 0.0719; // 2026 확정 건보료율
  const minPremiumFloor = 19780; // 2026 지역 최저 건강보험료
  const maxPremiumCap = 4591740; // 월 상한액

  const rawIncomeNhis = countedAnnualIncome <= 3360000
    ? minPremiumFloor
    : (countedAnnualIncome / 12) * nhisRate;
  const isFloorApplied = countedAnnualIncome <= 3360000;
  const monthlyIncomeNhis = truncate10(rawIncomeNhis);

  // 2. 재산보험료 산정 (국민건강보험법 시행령 별표 4 공식 60등급 구간표, 2026년 점수당 211.5원)
  const jeonseTaxBase = Math.floor(jeonseDeposit * 0.30);
  const totalRawPropertyBase = propertyTaxBase + jeonseTaxBase;
  const netPropertyBase = Math.max(0, totalRawPropertyBase - 100000000);

  let propertyGrade = 0;
  let propertyPoints = 0;
  if (netPropertyBase > 0) {
    const bandIdx = PROPERTY_BANDS_60.findIndex(([limitMan]) => netPropertyBase <= limitMan * 10000);
    propertyGrade = bandIdx >= 0 ? bandIdx + 1 : 60;
    propertyPoints = PROPERTY_BANDS_60[propertyGrade - 1][1];
  }

  const pointRate = 211.5; // 2026년 확정 부과점수당 금액
  const rawPropertyNhis = propertyPoints * pointRate;
  const monthlyPropertyNhis = truncate10(rawPropertyNhis);

  // 3. 자동차 보험료: 0원 (2024년 2월 전면 폐지 확인)
  const monthlyCarNhis = 0;

  // 4. 월 건강보험료 합계(10원 미만 절사, 상·하한 적용) & 장기요양보험료(건보료의 13.14%, 10원 미만 절사)
  const uncappedHealth = rawIncomeNhis + rawPropertyNhis + monthlyCarNhis;
  const monthlyNhisSubtotal = truncate10(Math.min(maxPremiumCap, Math.max(minPremiumFloor, uncappedHealth)));
  const ltcRate = 0.1314; // 2026 장기요양보험료율 (0.9448% / 7.19%)
  const monthlyLtc = truncate10(monthlyNhisSubtotal * ltcRate);

  // 5. 월 총 건강보험료 (건보 + 장기요양)
  const monthlyTotalPremium = monthlyNhisSubtotal + monthlyLtc;
  const annualTotalPremium = monthlyTotalPremium * 12;

  // 6. 퇴직자 임의계속가입제도 비교 (최대 36개월)
  let monthlyVoluntarySaving = 0;
  let total36MonthSaving = 0;
  let isVoluntaryAdvantageous = false;

  if (previousWorkplacePremium > 0) {
    if (monthlyTotalPremium > previousWorkplacePremium) {
      isVoluntaryAdvantageous = true;
      monthlyVoluntarySaving = monthlyTotalPremium - previousWorkplacePremium;
      total36MonthSaving = monthlyVoluntarySaving * 36;
    }
  }

  return {
    annualBusinessIncome,
    annualSalaryPensionIncome,
    annualFinancialIncome,
    financialCounted,
    countedAnnualIncome,
    monthlyIncomeNhis,
    minPremiumFloor,
    isFloorApplied,
    propertyTaxBase,
    jeonseDeposit,
    jeonseTaxBase,
    totalRawPropertyBase,
    netPropertyBase,
    propertyGrade,
    propertyPoints,
    pointRate,
    monthlyPropertyNhis,
    monthlyCarNhis,
    monthlyNhisSubtotal,
    monthlyLtc,
    monthlyTotalPremium,
    annualTotalPremium,
    previousWorkplacePremium,
    isVoluntaryAdvantageous,
    monthlyVoluntarySaving,
    total36MonthSaving
  };
}
