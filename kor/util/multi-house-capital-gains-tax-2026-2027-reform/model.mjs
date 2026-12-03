/**
 * 2026~2027년 다주택자 양도소득세 중과(공포법령) vs 세제개편안(정부안) 비교 모델
 * - 비조정대상지역: 현행 소득세법 제95조·제104조상 중과 비대상 -> 일반 과세(기본세율 + 일반 장특공)
 *   및 조정대상지역 중과완화 정부안(B·C) · 소급 환급 비적용(N/A)
 * - 조정대상지역: 공포법령(유예/법정 중과) vs 2026.8 세제개편안(정부안·미확정) 비교
 */

export function calculateBasicIncomeTax(taxableBase) {
  if (taxableBase <= 0) return 0;
  if (taxableBase <= 14000000) {
    return Math.floor(taxableBase * 0.06);
  } else if (taxableBase <= 50000000) {
    return Math.floor(taxableBase * 0.15) - 1260000;
  } else if (taxableBase <= 88000000) {
    return Math.floor(taxableBase * 0.24) - 5760000;
  } else if (taxableBase <= 150000000) {
    return Math.floor(taxableBase * 0.35) - 15440000;
  } else if (taxableBase <= 300000000) {
    return Math.floor(taxableBase * 0.38) - 19940000;
  } else if (taxableBase <= 500000000) {
    return Math.floor(taxableBase * 0.40) - 25940000;
  } else if (taxableBase <= 1000000000) {
    return Math.floor(taxableBase * 0.42) - 35940000;
  } else {
    return Math.floor(taxableBase * 0.45) - 65940000;
  }
}

const LEGAL_BASIS_NOTICE =
  "공포법령(현행 소득세법 제95조·제104조)과 정부안(2026.8 세제개편안·입법 미확정)을 구분해 확인하세요. " +
  "2027·2028년 중과완화(B·C)와 소급 환급은 조정대상지역 주택을 전제로 한 정부안 가정치이며, 실제 시행일·부칙·2026년 거래 전환 규칙은 국회 의결 후 공포 법령을 확인해야 합니다.";

const SCOPE_NOTICE =
  "본 모델은 입력한 금액·보유기간·주택 수·조정대상지역 여부만 반영합니다. " +
  "양도일(잔금청산일·등기접수일), 실제 세대 주택 수 산정(분양권·입주권·상속·혼인·일시적 2주택 등), " +
  "중과 배제 사유(소득세법 시행령 제167조의3·제167조의10), 일반 장기보유특별공제 요건 및 기타 조세특례는 모델 범위 외이므로 별도 검토가 필요합니다.";

function parseRequiredNonNegative(value) {
  if (value === undefined || value === null || value === "" || typeof value === "boolean") {
    return { ok: false, value: null };
  }
  const num = Number(value);
  if (!Number.isFinite(num) || num < 0) {
    return { ok: false, value: null };
  }
  return { ok: true, value: num };
}

function parseOptionalNonNegative(value, defaultValue) {
  if (value === undefined) {
    return { ok: true, value: defaultValue };
  }
  return parseRequiredNonNegative(value);
}

function buildReviewResult(reviewReasons) {
  const note = "필수 입력값이 누락되었거나 유효하지 않아 계산 전 확인(REVIEW)이 필요합니다.";
  return {
    status: "REVIEW",
    reviewNeeded: true,
    reviewReasons,
    areaRegime: null,
    sellingPrice: null,
    acquisitionPrice: null,
    necessaryExpenses: null,
    holdingYears: null,
    houseCount: null,
    isAdjustedArea: null,
    capitalGain: null,
    holdingDeductionRate: null,
    scenarioA: {
      name: "현행 일반 과세(기본세율+일반 장특공)",
      applicable: false,
      status: "REVIEW",
      totalTax: null,
      rateSurcharge: null,
      note
    },
    scenarioB: {
      name: "2027년 개편안(정부안·미확정)",
      applicable: false,
      status: "REVIEW",
      totalTax: null,
      rateSurcharge: null,
      note
    },
    scenarioC: {
      name: "2028년 개편안(정부안·미확정)",
      applicable: false,
      status: "REVIEW",
      totalTax: null,
      rateSurcharge: null,
      note
    },
    scenarioD: {
      name: "현행 일반 / 법정 중과",
      applicable: false,
      status: "REVIEW",
      isSurchargeApplied: false,
      totalTax: null,
      rateSurcharge: null,
      note
    },
    refundDiff: null,
    suspensionDiff: null,
    legalBasisNotice: LEGAL_BASIS_NOTICE,
    scopeNotice: SCOPE_NOTICE
  };
}

export function calculateMultiHouseTax2026(params) {
  if (!params || typeof params !== "object") {
    return buildReviewResult(["입력 객체가 누락되었습니다."]);
  }

  const reviewReasons = [];
  const sellingParsed = parseRequiredNonNegative(params.sellingPrice);
  if (!sellingParsed.ok) {
    reviewReasons.push("양도가액(sellingPrice)은 0 이상의 숫자여야 합니다.");
  }

  const acquisitionParsed = parseRequiredNonNegative(params.acquisitionPrice);
  if (!acquisitionParsed.ok) {
    reviewReasons.push("취득가액(acquisitionPrice)은 0 이상의 숫자여야 합니다.");
  }

  const expensesParsed = parseOptionalNonNegative(params.necessaryExpenses, 0);
  if (!expensesParsed.ok) {
    reviewReasons.push("필요경비(necessaryExpenses)는 0 이상의 숫자여야 합니다.");
  }

  const holdingParsed = parseRequiredNonNegative(params.holdingYears);
  if (!holdingParsed.ok) {
    reviewReasons.push("보유기간(holdingYears)은 0 이상의 숫자여야 합니다.");
  }

  let houseCount = 2;
  if (params.houseCount !== undefined) {
    const houseParsed = parseRequiredNonNegative(params.houseCount);
    if (!houseParsed.ok || houseParsed.value < 2) {
      reviewReasons.push("세대 주택 수(houseCount)는 2주택 이상이어야 합니다. 1세대 1주택은 별도 비과세·장특공 기준을 검토하세요.");
    } else {
      houseCount = houseParsed.value >= 3 ? 3 : 2;
    }
  }

  let isAdjustedArea = true;
  if (params.isAdjustedArea !== undefined) {
    if (typeof params.isAdjustedArea !== "boolean") {
      reviewReasons.push("조정대상지역 여부(isAdjustedArea)는 true 또는 false로 지정해야 합니다.");
    } else {
      isAdjustedArea = params.isAdjustedArea;
    }
  }

  if (reviewReasons.length > 0) {
    return buildReviewResult(reviewReasons);
  }

  const sellingPrice = sellingParsed.value;
  const acquisitionPrice = acquisitionParsed.value;
  const necessaryExpenses = expensesParsed.value;
  const holdingYears = holdingParsed.value;

  // 양도차익
  const capitalGain = Math.max(0, sellingPrice - acquisitionPrice - necessaryExpenses);

  // 일반 장기보유특별공제 (소득세법 제95조: 보유 3년 이상 연 2%, 최대 30%, 3년 미만 0%)
  const completedHoldingYears = Math.floor(holdingYears);
  const holdingDeductionRate =
    completedHoldingYears >= 3 ? Math.min(0.30, completedHoldingYears * 0.02) : 0;
  const deductionA = Math.floor(capitalGain * holdingDeductionRate);
  const baseA = Math.max(0, capitalGain - deductionA - 2500000);
  const basicTaxA = calculateBasicIncomeTax(baseA);
  const totalTaxA = Math.floor(basicTaxA * 1.1); // 지방소득세 10% 포함

  // 비조정대상지역 분기: 중과 비대상 -> 현행 일반 과세(기본세율 + 일반 장특공), B·C 정부안 및 환급 비적용(N/A)
  if (!isAdjustedArea) {
    const naNote = "조정대상지역 주택에만 해당 (비조정지역 중과완화 정부안 비적용)";
    return {
      status: "OK",
      reviewNeeded: false,
      reviewReasons: [],
      areaRegime: "NON_ADJUSTED",
      sellingPrice,
      acquisitionPrice,
      necessaryExpenses,
      holdingYears,
      houseCount,
      isAdjustedArea: false,
      capitalGain,
      holdingDeductionRate,
      scenarioA: {
        name: "현행 일반 과세(기본세율+일반 장특공)",
        applicable: true,
        status: "APPLICABLE",
        lawStatus: "공포법령(현행 소득세법 제95조·제104조)",
        totalTax: totalTaxA,
        rateSurcharge: 0,
        holdingDeductionRate,
        note: "비조정대상지역 주택은 중과 비대상이며 일반 장특공 요건 충족 시 기본세율과 일반 장기보유특별공제(3년 이상 연 2%, 최대 30%)가 적용됩니다."
      },
      scenarioB: {
        name: "2027년 개편안(정부안·조정대상지역만 해당)",
        applicable: false,
        status: "N/A",
        lawStatus: "정부안(2026.8 세제개편안·미확정)",
        totalTax: null,
        rateSurcharge: null,
        note: naNote
      },
      scenarioC: {
        name: "2028년 개편안(정부안·조정대상지역만 해당)",
        applicable: false,
        status: "N/A",
        lawStatus: "정부안(2026.8 세제개편안·미확정)",
        totalTax: null,
        rateSurcharge: null,
        note: naNote
      },
      scenarioD: {
        name: "현행 일반 과세(비조정·중과 비대상)",
        applicable: true,
        status: "APPLICABLE",
        lawStatus: "공포법령(현행 소득세법 제95조·제104조)",
        isSurchargeApplied: false,
        rateSurcharge: 0,
        holdingDeductionRate,
        totalTax: totalTaxA,
        note: "비조정대상지역 주택은 다주택 중과 비대상이므로 현행 일반 과세(기본세율+일반 장특공)가 적용됩니다."
      },
      refundDiff: null,
      suspensionDiff: 0,
      legalBasisNotice: LEGAL_BASIS_NOTICE,
      scopeNotice: SCOPE_NOTICE
    };
  }

  // 조정대상지역 분기: 공포법령(유예 A / 법정 중과 D) vs 2026.8 세제개편안 정부안(B·C)
  const baseSurcharge = Math.max(0, capitalGain - 2500000);
  const basicTaxNoDeduction = calculateBasicIncomeTax(baseSurcharge);

  // 2. 시나리오 B: 2026.8 세제개편안 정부안 (2027년 완화: 2주택 +5%p, 3주택+ +10%p, 장특공 배제)
  const rateSurchargeB = houseCount === 2 ? 0.05 : 0.10;
  const surchargeTaxB = Math.floor(baseSurcharge * rateSurchargeB);
  const totalTaxB = Math.floor((basicTaxNoDeduction + surchargeTaxB) * 1.1);

  // 3. 시나리오 C: 2026.8 세제개편안 정부안 (2028년 완화: 2주택 +10%p, 3주택+ +15%p, 장특공 배제)
  const rateSurchargeC = houseCount === 2 ? 0.10 : 0.15;
  const surchargeTaxC = Math.floor(baseSurcharge * rateSurchargeC);
  const totalTaxC = Math.floor((basicTaxNoDeduction + surchargeTaxC) * 1.1);

  // 4. 시나리오 D: 공포법령 기준 법정 중과 (2주택 +20%p, 3주택+ +30%p, 장특공 배제)
  const rateSurchargeD = houseCount === 2 ? 0.20 : 0.30;
  const surchargeTaxD = Math.floor(baseSurcharge * rateSurchargeD);
  const totalTaxD = Math.floor((basicTaxNoDeduction + surchargeTaxD) * 1.1);

  // 소급 환급 예상액 (법정 중과 대비 2027년 정부안 세액 차이; 정부안 미확정 가정치)
  const refundDiff = Math.max(0, totalTaxD - totalTaxB);
  const suspensionDiff = Math.max(0, totalTaxD - totalTaxA);

  return {
    status: "OK",
    reviewNeeded: false,
    reviewReasons: [],
    areaRegime: "ADJUSTED",
    sellingPrice,
    acquisitionPrice,
    necessaryExpenses,
    holdingYears,
    houseCount,
    isAdjustedArea: true,
    capitalGain,
    holdingDeductionRate,
    scenarioA: {
      name: "중과유예(기본세율+일반 장특공)",
      applicable: true,
      status: "APPLICABLE",
      lawStatus: "공포법령(중과 한시 유예·배제 적용 시)",
      totalTax: totalTaxA,
      rateSurcharge: 0,
      holdingDeductionRate,
      note: "조정대상지역 중과 한시 유예 기간 또는 중과 배제 사유 충족 시 기본세율과 일반 장특공(3년 이상 연 2%, 최대 30%)이 적용됩니다."
    },
    scenarioB: {
      name: "2027년 개편안(정부안 +5%/10%p)",
      applicable: true,
      status: "PROPOSAL",
      lawStatus: "정부안(2026.8 세제개편안·입법 미확정)",
      totalTax: totalTaxB,
      rateSurcharge: rateSurchargeB,
      holdingDeductionRate: 0,
      note: "조정대상지역 주택에 대한 2026.8 세제개편안(정부안) 가정치이며 공포된 확정 법률이 아닙니다."
    },
    scenarioC: {
      name: "2028년 개편안(정부안 +10%/15%p)",
      applicable: true,
      status: "PROPOSAL",
      lawStatus: "정부안(2026.8 세제개편안·입법 미확정)",
      totalTax: totalTaxC,
      rateSurcharge: rateSurchargeC,
      holdingDeductionRate: 0,
      note: "조정대상지역 주택에 대한 2026.8 세제개편안(정부안) 가정치이며 공포된 확정 법률이 아닙니다."
    },
    scenarioD: {
      name: "법정 중과(공포법령 +20%/30%p)",
      applicable: true,
      status: "APPLICABLE",
      lawStatus: "공포법령(현행 소득세법 제104조·제95조, 유예 종료 시)",
      isSurchargeApplied: true,
      rateSurcharge: rateSurchargeD,
      holdingDeductionRate: 0,
      totalTax: totalTaxD,
      note: "조정대상지역 중과유예 종료 및 중과 배제 사유 미해당 시 공포법령 기준 법정 중과(+20%p/+30%p, 장특공 0%) 세액입니다."
    },
    refundDiff,
    suspensionDiff,
    legalBasisNotice: LEGAL_BASIS_NOTICE,
    scopeNotice: SCOPE_NOTICE
  };
}
