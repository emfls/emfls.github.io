/**
 * Tool 501: 2026 맞벌이 부부 연말정산 최적화 시뮬레이터
 * Pure deterministic ESM module.
 */

// 2026 근로소득공제
export function calcEarnedIncomeDeduction(salary) {
  if (salary <= 0) return 0;
  if (salary <= 5000000) return salary * 0.7;
  if (salary <= 15000000) return 3500000 + (salary - 5000000) * 0.4;
  if (salary <= 45000000) return 7500000 + (salary - 15000000) * 0.15;
  if (salary <= 100000000) return 12000000 + (salary - 45000000) * 0.05;
  const ded = 14750000 + (salary - 100000000) * 0.02;
  return Math.min(20000000, ded);
}

// 2026 소득세 기본세율 (누진 과세표준)
export function calcIncomeTax(taxBase) {
  if (taxBase <= 0) return 0;
  let tax = 0;
  if (taxBase <= 14000000) {
    tax = taxBase * 0.06;
  } else if (taxBase <= 50000000) {
    tax = taxBase * 0.15 - 1260000;
  } else if (taxBase <= 88000000) {
    tax = taxBase * 0.24 - 5760000;
  } else if (taxBase <= 150000000) {
    tax = taxBase * 0.35 - 15440000;
  } else if (taxBase <= 300000000) {
    tax = taxBase * 0.38 - 19940000;
  } else if (taxBase <= 500000000) {
    tax = taxBase * 0.40 - 25940000;
  } else if (taxBase <= 1000000000) {
    tax = taxBase * 0.42 - 35940000;
  } else {
    tax = taxBase * 0.45 - 65940000;
  }
  return Math.max(0, Math.round(tax));
}

// 근로소득세액공제 (소득세법 제59조)
export function calcEarnedIncomeTaxCredit(calculatedTax, salary) {
  if (calculatedTax <= 0) return 0;
  let credit = 0;
  if (calculatedTax <= 1300000) {
    credit = calculatedTax * 0.55;
  } else {
    credit = 715000 + (calculatedTax - 1300000) * 0.30;
  }
  // 한도
  let limit = 740000;
  if (salary <= 33000000) {
    limit = 740000;
  } else if (salary <= 70000000) {
    limit = Math.max(660000, 740000 - (salary - 33000000) * 0.008);
  } else if (salary <= 120000000) {
    // 제59조②3호: 66만 원 - (총급여 - 7천만 원) × 1/2, 최저 50만 원
    limit = Math.max(500000, 660000 - (salary - 70000000) * 0.5);
  } else {
    // 제59조②4호: 50만 원 - (총급여 - 1.2억 원) × 1/2, 최저 20만 원
    limit = Math.max(200000, 500000 - (salary - 120000000) * 0.5);
  }
  return Math.min(credit, limit, calculatedTax);
}

// 자녀세액공제 (소득세법 제59조의2, 2025년 귀속~: 1명 25만, 2명 55만, 3명 이상 55만 + 2명 초과 1명당 40만)
export function calcChildTaxCredit(childCount) {
  if (childCount <= 0) return 0;
  if (childCount === 1) return 250000;
  if (childCount === 2) return 550000;
  return 550000 + (childCount - 2) * 400000;
}

// 의료비 세액공제 (총급여 3% 초과액의 15%, 한도 700만 원)
export function calcMedicalTaxCredit(salary, medicalExpense) {
  const threshold = salary * 0.03;
  if (medicalExpense <= threshold) return 0;
  const eligible = Math.min(7000000, medicalExpense - threshold);
  return Math.round(eligible * 0.15);
}

// 신용카드 소득공제 (총급여 25% 초과액의 15%~30% 블렌디드 약 20%, 한도 250만/300만)
export function calcCardDeduction(salary, cardSpend) {
  const threshold = salary * 0.25;
  if (cardSpend <= threshold) return 0;
  const eligible = cardSpend - threshold;
  const limit = salary <= 70000000 ? 3000000 : 2500000;
  return Math.min(limit, Math.round(eligible * 0.20));
}

// 단일 근로자 결정세액 산출
export function calcPersonTax({
  salary,
  dependentCount = 0,
  cardSpend = 0,
  medicalExpense = 0,
  educationExpense = 0,
  childCount = 0
}) {
  const earnedDed = calcEarnedIncomeDeduction(salary);
  const earnedIncome = Math.max(0, salary - earnedDed);

  // 인적공제: 본인(150만) + 부양가족(1인당 150만)
  const personalDed = 1500000 + dependentCount * 1500000;

  // 신용카드 소득공제
  const cardDed = calcCardDeduction(salary, cardSpend);

  // 과세표준
  const taxBase = Math.max(0, earnedIncome - personalDed - cardDed);

  // 산출세액
  const calcTax = calcIncomeTax(taxBase);

  // 세액공제: 근로소득세액공제 + 자녀세액공제 + 의료비(15%) + 교육비(15%)
  const earnedCredit = calcEarnedIncomeTaxCredit(calcTax, salary);
  const childCredit = calcChildTaxCredit(childCount);
  const medCredit = calcMedicalTaxCredit(salary, medicalExpense);
  const eduCredit = Math.round(Math.min(9000000, educationExpense) * 0.15);

  const totalCredits = earnedCredit + childCredit + medCredit + eduCredit;
  const finalTax = Math.max(0, calcTax - totalCredits);
  const finalTaxWithLocal = Math.round(finalTax * 1.1); // 지방소득세 10% 포함

  return {
    salary,
    earnedIncome,
    personalDed,
    cardDed,
    taxBase,
    calcTax,
    earnedCredit,
    childCredit,
    medCredit,
    eduCredit,
    totalCredits,
    finalTax,
    finalTaxWithLocal
  };
}

const VALID_PAYERS = new Set(["husband", "wife", "unknown"]);
const VALID_BENEFICIARIES = new Set(["spouse_own", "child_dependent", "parent_dependent", "unknown"]);
const VALID_CLAIMANTS = new Set(["husband", "wife", "auto"]);
const MODEL_SCOPE_NOTE = "현 단순모델 내 비교 기준이며 실제 연말정산 신고·환급액을 보장하지 않습니다.";

function spouseLabel(role) {
  return role === "husband" ? "남편" : "아내";
}

function buildPlan({
  name,
  salaryHusband,
  salaryWife,
  children,
  parents,
  cardHusband,
  cardWife,
  educationTotal,
  medicalTotal,
  depOwner,
  medOwner,
  eduOwner = depOwner,
  eligible = true,
  excluded = false,
  isComparisonBaseline = false,
  reason = ""
}) {
  const totalDependents = children + parents;
  const h = calcPersonTax({
    salary: salaryHusband,
    dependentCount: depOwner === "husband" ? totalDependents : 0,
    cardSpend: cardHusband,
    medicalExpense: medOwner === "husband" ? medicalTotal : 0,
    educationExpense: eduOwner === "husband" ? educationTotal : 0,
    childCount: depOwner === "husband" ? children : 0
  });
  const w = calcPersonTax({
    salary: salaryWife,
    dependentCount: depOwner === "wife" ? totalDependents : 0,
    cardSpend: cardWife,
    medicalExpense: medOwner === "wife" ? medicalTotal : 0,
    educationExpense: eduOwner === "wife" ? educationTotal : 0,
    childCount: depOwner === "wife" ? children : 0
  });
  return {
    name,
    eligible,
    excluded,
    isComparisonBaseline,
    dependentClaimant: totalDependents > 0 ? depOwner : "none",
    medicalClaimant: medicalTotal > 0 ? medOwner : "none",
    taxHusband: h.finalTaxWithLocal,
    taxWife: w.finalTaxWithLocal,
    totalTax: h.finalTaxWithLocal + w.finalTaxWithLocal,
    medicalCreditHusband: h.medCredit,
    medicalCreditWife: w.medCredit,
    reason
  };
}

function buildExcludedPlan(name, reason, referenceTax = null) {
  return {
    name,
    eligible: false,
    excluded: true,
    isComparisonBaseline: false,
    dependentClaimant: "none",
    medicalClaimant: "none",
    taxHusband: null,
    taxWife: null,
    totalTax: null,
    referenceTotalTax: referenceTax,
    medicalCreditHusband: 0,
    medicalCreditWife: 0,
    reason
  };
}

// 맞벌이 가구 최적화 시뮬레이션 (소득세법 제59조·제59조의2·제59조의4 의료비 귀속 반영)
export function simulateDualIncome({
  salaryHusband = 0,
  salaryWife = 0,
  children = 0,
  parents = 0,
  medicalTotal = 0,
  cardHusband = 0,
  cardWife = 0,
  educationTotal = 0,
  medicalPayer = "unknown",
  medicalBeneficiary = "unknown",
  dependentClaimant = "auto"
}) {
  const safeSalaryH = Math.max(0, Number(salaryHusband) || 0);
  const safeSalaryW = Math.max(0, Number(salaryWife) || 0);
  const safeChildren = Math.max(0, Math.floor(Number(children) || 0));
  const safeParents = Math.max(0, Math.floor(Number(parents) || 0));
  const safeMedical = Math.max(0, Number(medicalTotal) || 0);
  const safeCardH = Math.max(0, Number(cardHusband) || 0);
  const safeCardW = Math.max(0, Number(cardWife) || 0);
  const safeEdu = Math.max(0, Number(educationTotal) || 0);

  const payer = VALID_PAYERS.has(medicalPayer) ? medicalPayer : "unknown";
  const beneficiary = VALID_BENEFICIARIES.has(medicalBeneficiary) ? medicalBeneficiary : "unknown";
  const claimant = VALID_CLAIMANTS.has(dependentClaimant) ? dependentClaimant : "auto";

  const higher = safeSalaryH >= safeSalaryW ? "husband" : "wife";
  const lower = higher === "husband" ? "wife" : "husband";
  const totalDependents = safeChildren + safeParents;

  const baseArgs = {
    salaryHusband: safeSalaryH,
    salaryWife: safeSalaryW,
    children: safeChildren,
    parents: safeParents,
    cardHusband: safeCardH,
    cardWife: safeCardW,
    educationTotal: safeEdu,
    medicalTotal: safeMedical
  };

  // 1) 의료비 0원: 의료비 귀속 충돌 없음 → 양쪽 후보 모두 적격
  if (safeMedical === 0) {
    const depOwner = claimant === "auto" ? higher : claimant;
    const plan1 = buildPlan({
      ...baseArgs,
      name: `${spouseLabel(depOwner)} 기본공제 귀속 (의료비 0원)`,
      depOwner,
      medOwner: "none",
      eligible: true,
      reason: "의료비 지출이 0원이므로 의료비 귀속 제약이 발생하지 않습니다."
    });
    const plan2 = buildPlan({
      ...baseArgs,
      name: "의료비 분산 비교 (의료비 0원 동률)",
      depOwner,
      medOwner: "none",
      eligible: true,
      reason: "의료비 지출이 0원이므로 전략 A와 전략 B의 단순모델 세액이 동일합니다."
    });
    return {
      status: "OK",
      reviewNeeded: false,
      attributionMismatch: false,
      higherEarner: higher,
      medicalAttribution: {
        payer,
        beneficiary,
        dependentClaimant: claimant,
        rule: "NO_MEDICAL_EXPENSE"
      },
      modelScopeNote: MODEL_SCOPE_NOTE,
      attributionNote: "의료비 지출이 0원이므로 두 전략의 단순모델 비교 세액이 동일합니다.",
      plan1,
      plan2,
      verifiedCandidates: [plan1, plan2],
      bestPlan: "PLAN_1_CONCENTRATE",
      minTax: plan1.totalTax,
      taxSavings: 0
    };
  }

  // 2) 의료비 > 0 이면서 지출자 또는 수혜 대상 미확인(unknown) → REVIEW (교차 분산 추천 금지)
  if (beneficiary === "unknown" || payer === "unknown") {
    const refPlan1 = buildPlan({
      ...baseArgs,
      name: "고소득자 일괄 귀속 (귀속 미확인 · 참고치)",
      depOwner: claimant === "auto" ? higher : claimant,
      medOwner: higher,
      eligible: false,
      isComparisonBaseline: true,
      reason: "의료비 실제 지출자와 수혜 대상(배우자 본인 vs 부양자녀·부모)이 확인되지 않아 적격 판정을 보류합니다."
    });
    const refPlan2 = buildExcludedPlan(
      "저소득자 의료비 분산 (귀속 미확인 · 추천 불가)",
      "실제 지출자와 수혜 대상·기본공제 귀속 확인 없이 저소득자 분산을 최적으로 추천할 수 없습니다(소득세법 제59조의4)."
    );
    return {
      status: "REVIEW",
      reviewNeeded: true,
      attributionMismatch: false,
      higherEarner: higher,
      medicalAttribution: {
        payer,
        beneficiary,
        dependentClaimant: claimant,
        rule: "UNVERIFIED_ATTRIBUTION"
      },
      modelScopeNote: MODEL_SCOPE_NOTE,
      attributionNote: "의료비 실제 지출자와 수혜 대상(배우자 본인 vs 부양자녀·부모)을 선택해야 소득세법 제59조의4상 가능한 조합만 비교할 수 있습니다.",
      plan1: refPlan1,
      plan2: refPlan2,
      verifiedCandidates: [],
      bestPlan: "REVIEW_REQUIRED",
      minTax: null,
      taxSavings: 0
    };
  }

  // 3) 부양자녀·부양부모 의료비인데 해당 부양가족 수가 0명인 입력 모순 → REVIEW
  if (
    (beneficiary === "child_dependent" && safeChildren === 0) ||
    (beneficiary === "parent_dependent" && safeParents === 0)
  ) {
    const missingLabel = beneficiary === "child_dependent" ? "부양자녀" : "부양부모";
    const plan1 = buildExcludedPlan(
      "고소득자 일괄 귀속 (입력 확인 필요)",
      `의료비 수혜 대상을 ${missingLabel}로 선택했으나 ${missingLabel} 수가 0명입니다.`
    );
    const plan2 = buildExcludedPlan(
      "저소득자 의료비 분산 (입력 확인 필요)",
      `의료비 수혜 대상을 ${missingLabel}로 선택했으나 ${missingLabel} 수가 0명입니다.`
    );
    return {
      status: "REVIEW",
      reviewNeeded: true,
      attributionMismatch: false,
      higherEarner: higher,
      medicalAttribution: {
        payer,
        beneficiary,
        dependentClaimant: claimant,
        rule: "MISSING_DEPENDENT_COUNT"
      },
      modelScopeNote: MODEL_SCOPE_NOTE,
      attributionNote: `${missingLabel} 의료비를 선택했지만 ${missingLabel} 수가 0명입니다. 부양가족 수 또는 수혜 대상을 다시 확인해 주세요.`,
      plan1,
      plan2,
      verifiedCandidates: [],
      bestPlan: "REVIEW_REQUIRED",
      minTax: null,
      taxSavings: 0
    };
  }

  // 4) 배우자 본인 의료비 (소득세법 제59조의4②: 소득 요건 배제, 실제 지출자 공제 허용)
  if (beneficiary === "spouse_own") {
    const depOwner = claimant === "auto" ? higher : claimant;
    if (payer === lower) {
      const plan1 = buildPlan({
        ...baseArgs,
        name: "비교 기준: 고소득자 지출 가정 (단순모델 참고)",
        depOwner,
        medOwner: higher,
        eligible: false,
        isComparisonBaseline: true,
        reason: `실제 지출자는 ${spouseLabel(lower)}이므로 고소득자가 지출했다고 가정한 단순모델 비교 기준치입니다.`
      });
      const plan2 = buildPlan({
        ...baseArgs,
        name: `배우자 본인 의료비 ${spouseLabel(lower)} 공제 (적격)`,
        depOwner,
        medOwner: lower,
        eligible: true,
        reason: `배우자 본인 의료비는 소득세법 제59조의4②에 따라 소득 요건과 무관하게 실제 지출한 ${spouseLabel(lower)}가 공제받을 수 있습니다.`
      });
      const savingsVsHigherPaying = Math.max(0, plan1.totalTax - plan2.totalTax);
      return {
        status: "OK",
        reviewNeeded: false,
        attributionMismatch: false,
        higherEarner: higher,
        medicalAttribution: {
          payer,
          beneficiary,
          dependentClaimant: claimant,
          rule: "SPOUSE_OWN_LOWER_PAYER_ELIGIBLE"
        },
        modelScopeNote: MODEL_SCOPE_NOTE,
        attributionNote: `배우자 본인 의료비는 부양자녀·부모 의료비와 달리 기본공제 귀속과 분리해 실제 지출한 ${spouseLabel(lower)}가 세액공제를 적용받을 수 있습니다(소득세법 제59조의4②).`,
        plan1,
        plan2,
        verifiedCandidates: [plan2],
        bestPlan: "PLAN_2_SPLIT",
        minTax: plan2.totalTax,
        taxSavings: savingsVsHigherPaying
      };
    }

    // payer === higher for spouse_own
    const plan1 = buildPlan({
      ...baseArgs,
      name: `배우자 본인 의료비 ${spouseLabel(higher)} 공제 (적격)`,
      depOwner,
      medOwner: higher,
      eligible: true,
      reason: `실제 지출한 ${spouseLabel(higher)}만 해당 배우자 본인 의료비를 공제받을 수 있습니다.`
    });
    const refLowerPaid = buildPlan({
      ...baseArgs,
      name: "저소득자 직접 지출 시 참고치",
      depOwner,
      medOwner: lower,
      eligible: false,
      isComparisonBaseline: true
    });
    const plan2 = buildExcludedPlan(
      `저소득자(${spouseLabel(lower)}) 이전 불가 (이미 ${spouseLabel(higher)} 지출)`,
      `배우자 본인 의료비는 저소득 배우자가 직접 지출한 경우에만 분산 공제가 가능합니다. 이미 ${spouseLabel(higher)}가 지출한 금액은 ${spouseLabel(lower)}로 이전할 수 없습니다.`,
      refLowerPaid.totalTax
    );
    return {
      status: "OK",
      reviewNeeded: false,
      attributionMismatch: false,
      higherEarner: higher,
      medicalAttribution: {
        payer,
        beneficiary,
        dependentClaimant: claimant,
        rule: "SPOUSE_OWN_HIGHER_PAYER_ONLY"
      },
      modelScopeNote: MODEL_SCOPE_NOTE,
      attributionNote: `배우자 본인 의료비는 소득 요건 제한은 없으나 실제 지출자(${spouseLabel(higher)})만 공제 가능합니다. 이미 지출된 금액을 ${spouseLabel(lower)}로 옮길 수 없으며, 향후 지출분부터 직접 결제해야 합니다.`,
      plan1,
      plan2,
      verifiedCandidates: [plan1],
      bestPlan: "PLAN_1_CONCENTRATE",
      minTax: plan1.totalTax,
      taxSavings: 0
    };
  }

  // 5) 부양자녀·부양부모 의료비 (소득세법 제59조의4: 기본공제 귀속자 === 실제 지출자일 때만 공제 가능)
  const depLabel = beneficiary === "child_dependent" ? "자녀" : "부모";

  // 5A) 기본공제 귀속자가 명시되어 있고 실제 지출자와 불일치 (예: 아내 지출 + 남편 기본공제)
  if (claimant !== "auto" && claimant !== payer) {
    const plan1 = buildPlan({
      ...baseArgs,
      name: `${spouseLabel(claimant)} 기본공제 귀속 (${depLabel} 의료비 양측 0원)`,
      depOwner: claimant,
      medOwner: "none",
      eligible: true,
      reason: `${depLabel} 기본공제 귀속자(${spouseLabel(claimant)})와 실제 지출자(${spouseLabel(payer)})가 달라 두 배우자 모두 해당 ${depLabel} 의료비를 공제받을 수 없습니다(공제액 0원).`
    });
    const plan2 = buildExcludedPlan(
      `교차 이전 불가 (${spouseLabel(payer)} ${depLabel} 의료비 공제 0원)`,
      `소득세법 제59조의4에 따라 ${spouseLabel(claimant)}가 기본공제를 받은 ${depLabel}의 의료비는 ${spouseLabel(payer)}가 지출했더라도 ${spouseLabel(payer)}가 공제받을 수 없으며(0원), 지출하지 않은 ${spouseLabel(claimant)}도 공제받을 수 없습니다(0원).`
    );
    return {
      status: "OK",
      reviewNeeded: false,
      attributionMismatch: true,
      higherEarner: higher,
      medicalAttribution: {
        payer,
        beneficiary,
        dependentClaimant: claimant,
        rule: "DEPENDENT_PAYER_CLAIMANT_MISMATCH"
      },
      modelScopeNote: MODEL_SCOPE_NOTE,
      attributionNote: `${depLabel} 기본공제 귀속자(${spouseLabel(claimant)})와 실제 지출자(${spouseLabel(payer)})가 일치하지 않아 해당 ${depLabel} 의료비는 부부 모두 공제액이 0원입니다. 지출자(${spouseLabel(payer)})가 기본공제까지 함께 귀속하는 경우에만 공제 가능 여부를 별도로 비교할 수 있습니다.`,
      plan1,
      plan2,
      verifiedCandidates: [plan1],
      bestPlan: "PLAN_1_CONCENTRATE",
      minTax: plan1.totalTax,
      taxSavings: 0
    };
  }

  // 5B) 고소득자가 지출 (+ 고소득자 기본공제 또는 auto) → Plan 1만 적격, 저소득자 의료비 이전(Plan 2) 제외
  if (payer === higher) {
    const plan1 = buildPlan({
      ...baseArgs,
      name: `전략 A: ${spouseLabel(higher)} 일괄 귀속 (기본공제+의료비)`,
      depOwner: higher,
      medOwner: higher,
      eligible: true,
      reason: `${spouseLabel(higher)}가 ${depLabel} 기본공제와 실제 지출 요건을 모두 충족하여 단순모델 내 적격 후보입니다.`
    });
    const plan2 = buildExcludedPlan(
      `전략 B 제외: ${depLabel} 기본공제·의료비 교차 분리 불가`,
      `소득세법 제59조의4에 따라 ${spouseLabel(higher)}가 기본공제·지출한 ${depLabel} 의료비를 ${spouseLabel(lower)}에게 이전할 수 없어 후보에서 제외했습니다.`
    );
    return {
      status: "OK",
      reviewNeeded: false,
      attributionMismatch: false,
      higherEarner: higher,
      medicalAttribution: {
        payer,
        beneficiary,
        dependentClaimant: claimant,
        rule: "DEPENDENT_HIGHER_PAYER_ONLY"
      },
      modelScopeNote: MODEL_SCOPE_NOTE,
      attributionNote: `${spouseLabel(higher)}가 ${depLabel} 기본공제를 받고 의료비도 직접 지출한 경우, 같은 ${depLabel}의 의료비만 ${spouseLabel(lower)}로 옮기는 조합은 법령상 불가능해 전략 A만 적격 후보로 남습니다.`,
      plan1,
      plan2,
      verifiedCandidates: [plan1],
      bestPlan: "PLAN_1_CONCENTRATE",
      minTax: plan1.totalTax,
      taxSavings: 0
    };
  }

  // 5C) 저소득자가 지출 (+ 저소득자 기본공제 또는 auto) → 검증된 두 후보만 비교:
  //     후보 1: 고소득자가 기본공제 귀속 (지출자 불일치로 해당 부양가족 의료비 양측 0원)
  //     후보 2: 저소득자(지출자)가 기본공제 + 해당 부양가족 의료비를 함께 귀속
  const plan1 = buildPlan({
    ...baseArgs,
    name: `전략 A: ${spouseLabel(higher)} 기본공제 귀속 (${depLabel} 의료비 0원)`,
    depOwner: higher,
    medOwner: "none",
    eligible: true,
    reason: `${spouseLabel(higher)}가 ${depLabel} 기본공제를 가져가면 ${spouseLabel(lower)}가 지출한 ${depLabel} 의료비는 부부 모두 공제액이 0원입니다.`
  });
  const plan2 = buildPlan({
    ...baseArgs,
    name: `전략 B: ${spouseLabel(lower)} 기본공제+의료비 일괄 귀속`,
    depOwner: lower,
    medOwner: lower,
    eligible: true,
    reason: `실제 지출자인 ${spouseLabel(lower)}가 ${depLabel} 기본공제까지 함께 귀속해야만 해당 ${depLabel} 의료비 공제를 적법하게 받을 수 있습니다.`
  });
  const bestPlan = plan2.totalTax < plan1.totalTax ? "PLAN_2_PAYER_CLAIMS_DEPENDENT" : "PLAN_1_CONCENTRATE";
  const minTax = Math.min(plan1.totalTax, plan2.totalTax);
  const taxSavings = Math.abs(plan1.totalTax - plan2.totalTax);

  return {
    status: "OK",
    reviewNeeded: false,
    attributionMismatch: false,
    higherEarner: higher,
    medicalAttribution: {
      payer,
      beneficiary,
      dependentClaimant: claimant,
      rule: "DEPENDENT_LOWER_PAYER_VERIFIED_COMPARE"
    },
    modelScopeNote: MODEL_SCOPE_NOTE,
    attributionNote: `${spouseLabel(lower)}가 ${depLabel} 의료비를 직접 지출한 경우, 기본공제를 ${spouseLabel(higher)}에게 두면서 의료비만 ${spouseLabel(lower)}가 공제할 수 없습니다. ${spouseLabel(higher)} 기본공제(${depLabel} 의료비 0원)와 ${spouseLabel(lower)} 기본공제+의료비 일괄 귀속 두 검증 후보만 비교합니다.`,
    plan1,
    plan2,
    verifiedCandidates: [plan1, plan2],
    bestPlan,
    minTax,
    taxSavings
  };
}
