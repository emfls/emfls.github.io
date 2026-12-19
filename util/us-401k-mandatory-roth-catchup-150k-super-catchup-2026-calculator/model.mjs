export const LIMITS_BY_YEAR = Object.freeze({
  2026: Object.freeze({
    baseDeferral: 24_500,
    standardCatchUp: 8_000,
    superCatchUp: 11_250,
    annualAdditions: 72_000,
    rothWageThreshold: 150_000,
    priorYear: 2025,
  }),
  2027: Object.freeze({
    baseDeferral: 25_500,
    standardCatchUp: 8_500,
    superCatchUp: 11_750,
    annualAdditions: 75_000,
    rothWageThreshold: 155_000,
    priorYear: 2026,
  }),
});

export const LIMITS = LIMITS_BY_YEAR[2026];

export const PAY_PERIODS = Object.freeze([12, 24, 26, 52]);

function checkRange(value, min, max, label, whole = false) {
  if (!Number.isFinite(value) || value < min || value > max || (whole && !Number.isInteger(value))) {
    throw new RangeError(`${label} must be ${whole ? 'a whole number ' : ''}from ${min} to ${max}.`);
  }
}

export function calculateCatchUp({
  year = 2026,
  age,
  wages,
  employment,
  base,
  catchUp,
  currentRate,
  retirementRate,
  years,
  annualReturn,
  gainsRate,
  payPeriods,
}) {
  const taxYear = Number(year);
  const limits = LIMITS_BY_YEAR[taxYear];
  if (!limits) {
    throw new RangeError('Select tax year 2026 or 2027.');
  }

  checkRange(age, 18, 100, 'Year-end age', true);
  if (!['same', 'new', 'self'].includes(employment)) {
    throw new RangeError(`Select a ${limits.priorYear} employer wage situation.`);
  }
  const employerWages = employment === 'same' ? wages : 0;
  checkRange(employerWages, 0, 1_000_000_000, `${limits.priorYear} employer wages`);
  checkRange(base, 0, 1_000_000_000, 'Planned base deferral');
  checkRange(catchUp, 0, 1_000_000_000, 'Planned catch-up');
  checkRange(currentRate, 0, 100, 'Current income tax rate');
  checkRange(retirementRate, 0, 100, 'Retirement income tax rate');
  checkRange(years, 1, 40, 'Years to retirement', true);
  checkRange(annualReturn, -100, 100, 'Annual return');
  checkRange(gainsRate, 0, 100, 'Tax rate on brokerage gains');
  if (!PAY_PERIODS.includes(payPeriods)) throw new RangeError('Select a pay frequency.');

  const catchUpLimit = age < 50 ? 0
    : age >= 60 && age <= 63 ? limits.superCatchUp : limits.standardCatchUp;
  const mandatoryRoth = catchUpLimit > 0 && employerWages > limits.rothWageThreshold;
  const verdict = catchUpLimit === 0 ? 'CATCH-UP UNAVAILABLE'
    : mandatoryRoth ? 'MANDATORY ROTH' : 'CHOICE AVAILABLE';

  // This scenario treats the regular elective limit as the only catch-up trigger.
  const baseCents = Math.round(base * 100);
  const catchUpCents = Math.round(catchUp * 100);
  const plannedCents = baseCents + catchUpCents;
  const appliedBaseCents = Math.min(plannedCents, limits.baseDeferral * 100);
  const appliedCatchUpCents = Math.min(plannedCents - appliedBaseCents, catchUpLimit * 100);
  const appliedBase = appliedBaseCents / 100;
  const appliedCatchUp = appliedCatchUpCents / 100;
  const maxEmployee = limits.baseDeferral + catchUpLimit;
  const taxDifference = appliedCatchUp * currentRate / 100;
  const growth = (1 + annualReturn / 100) ** years;
  const rothValue = appliedCatchUp * growth;
  const pretaxPlanValue = rothValue * (1 - retirementRate / 100);
  const brokerageValue = taxDifference * growth;
  const brokerageTax = Math.max(0, brokerageValue - taxDifference) * gainsRate / 100;
  const netTaxSavingsValue = brokerageValue - brokerageTax;
  const pretaxTotalValue = pretaxPlanValue + netTaxSavingsValue;
  // Compare the values at the same cent precision shown in the results.
  const wealthDifference = (Math.round(rothValue * 100) - Math.round(pretaxTotalValue * 100)) / 100;
  const winner = appliedCatchUp === 0 ? 'No catch-up to compare'
    : wealthDifference > 0 ? 'Roth'
    : wealthDifference < 0 ? 'Pre-tax + invested savings' : 'Tie';

  return {
    year: taxYear,
    priorYear: limits.priorYear,
    rothWageThreshold: limits.rothWageThreshold,
    baseDeferralLimit: limits.baseDeferral,
    annualAdditionsLimit: limits.annualAdditions,
    verdict,
    mandatoryRoth,
    employerWages,
    catchUpLimit,
    maxEmployee,
    maxWithEmployer: limits.annualAdditions + catchUpLimit,
    appliedBase,
    appliedCatchUp,
    appliedTotal: (appliedBaseCents + appliedCatchUpCents) / 100,
    reclassified: appliedBaseCents > baseCents || appliedCatchUpCents > catchUpCents,
    excess: Math.max(0, plannedCents - maxEmployee * 100) / 100,
    taxDifference,
    paycheckChange: taxDifference === 0 ? 0 : -taxDifference / payPeriods,
    rothValue,
    pretaxPlanValue,
    netTaxSavingsValue,
    pretaxTotalValue,
    wealthDifference,
    winner,
  };
}
