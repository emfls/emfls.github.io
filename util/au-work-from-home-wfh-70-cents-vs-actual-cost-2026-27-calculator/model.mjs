export const FIXED_RATE = 0.70;
export const STANDARD_DEDUCTION_MAX = 1000;

const BANDS = [
  [18_200, 45_000, 0.15],
  [45_000, 135_000, 0.30],
  [135_000, 190_000, 0.37],
  [190_000, Infinity, 0.45],
];

function amount(value, label, max = Number.MAX_SAFE_INTEGER / 100) {
  if (!Number.isFinite(value) || value < 0 || value > max) {
    throw new RangeError(`Enter a valid ${label}.`);
  }
  return value;
}

function cents(value) {
  return Math.round(value * 100 + 1e-8) / 100;
}

function share(total, percent, label) {
  return amount(total, label) * amount(percent, `${label} work-use percentage`, 100) / 100;
}

export function assetDeduction({ cost, workPercent, life, days, openingValue, immediate = false }) {
  amount(cost, 'asset cost');
  const workShare = amount(workPercent, 'asset work-use percentage', 100) / 100;
  amount(days, 'asset days held', 365);
  if (!Number.isInteger(days)) throw new RangeError('Enter whole days for each asset.');
  if (immediate && (cost > 300 || workShare <= 0.5 || openingValue != null || days === 0)) {
    throw new RangeError('Immediate deduction requires an eligible current-year item costing A$300 or less and over 50% work use.');
  }
  if (immediate) return cents(cost * workShare);
  if (!Number.isFinite(life) || life <= 0) throw new RangeError('Enter a positive asset effective life.');
  const remaining = openingValue == null ? cost : amount(openingValue, 'asset opening adjustable value', cost);
  return cents(Math.min(remaining, cost * (days / 365) / life) * workShare);
}

function incomeTax(income) {
  return BANDS.reduce((tax, [lower, upper, rate]) =>
    tax + Math.max(0, Math.min(income, upper) - lower) * rate, 0);
}

export function residentTax(income) {
  return cents(incomeTax(amount(income, 'taxable income')));
}

export function taxSaving(income, deduction, levyRate = 0) {
  amount(income, 'taxable income');
  amount(deduction, 'deduction');
  amount(levyRate, 'Medicare levy rate', 0.02);
  const taxableAfter = Math.max(0, income - deduction);
  return cents(incomeTax(income) - incomeTax(taxableAfter) + (income - taxableAfter) * levyRate);
}

export function compareMethods({
  daysPerWeek = 0, hoursPerDay = 0, weeks = 0, loggedHours, income = 0, levyRate = 0,
  fixedEligible = 'not_sure',
  baselineMode = 'unconfirmed', eligibleLabourIncome = 0, otherCoveredClaims = 0,
  energy = { method: 'share' }, internet = 0, internetPercent = 0, phone = 0, phonePercent = 0,
  supplies = 0, dedicatedOffice = false, cleaning = 0, repairs = 0, assets = [],
} = {}) {
  if (!['yes', 'no', 'not_sure'].includes(fixedEligible)) {
    throw new RangeError('Select whether you incurred eligible additional WFH running expenses with required records.');
  }
  if (!['unconfirmed', 'standard_eligible', 'ineligible'].includes(baselineMode)) {
    throw new RangeError('Select a valid 2026–27 standard-deduction baseline mode.');
  }
  const hours = loggedHours == null
    ? amount(daysPerWeek, 'days per week', 7)
      * amount(hoursPerDay, 'hours per day', 24) * amount(weeks, 'weeks worked', 365 / 7)
    : amount(loggedHours, 'logged annual hours', 8760);
  const fixedApplicable = fixedEligible !== 'no';
  const fixedConfirmed = fixedEligible === 'yes';
  const fixedBase = fixedApplicable ? cents(hours * FIXED_RATE) : 0;
  let energyCost;
  switch (energy.method) {
    case 'usage':
      energyCost = amount(energy.unitsPerHour ?? 0, 'electricity units per hour')
        * amount(energy.rate ?? 0, 'electricity unit rate') * hours
        + amount(energy.gas ?? 0, 'work-related gas cost');
      break;
    case 'share':
      energyCost = share(energy.annual ?? 0, energy.percent ?? 0, 'energy bill');
      break;
    default:
      throw new RangeError('Select an energy calculation method.');
  }
  energyCost = cents(energyCost);
  const internetCost = cents(share(internet, internetPercent, 'internet bill'));
  const phoneCost = cents(share(phone, phonePercent, 'phone bill'));
  const actualBase = cents(energyCost + internetCost + phoneCost + amount(supplies, 'work supplies cost'));
  const assetsTotal = cents(assets.reduce((total, asset) => total + assetDeduction(asset), 0));
  const officeCleaning = dedicatedOffice ? cents(amount(cleaning, 'office cleaning cost')) : 0;
  const repairCost = cents(amount(repairs, 'work-related repairs'));
  const shared = cents(assetsTotal + officeCleaning + repairCost);
  // Shared items never re-qualify the fixed-rate method when fixedEligible === 'no'.
  const fixedTotal = fixedApplicable ? cents(fixedBase + shared) : 0;
  const actualTotal = cents(actualBase + shared);

  let winner;
  if (!fixedApplicable) {
    winner = actualTotal > 0 ? 'actual' : 'none';
  } else if (!fixedConfirmed) {
    winner = 'conditional';
  } else if (fixedTotal === 0 && actualTotal === 0) {
    winner = 'none';
  } else {
    winner = fixedTotal === actualTotal ? 'tie' : fixedTotal > actualTotal ? 'fixed' : 'actual';
  }

  const isolatedFixedSaving = fixedApplicable ? taxSaving(income, fixedTotal, levyRate) : 0;
  const isolatedActualSaving = taxSaving(income, actualTotal, levyRate);

  let standardCap = 0;
  let baselineCoveredDeduction = 0;
  let fixedIncrementalDeduction = fixedApplicable ? fixedTotal : 0;
  let actualIncrementalDeduction = actualTotal;
  let residualStandardFixed = 0;
  let residualStandardActual = 0;
  let fixedSaving = isolatedFixedSaving;
  let actualSaving = isolatedActualSaving;

  if (baselineMode === 'standard_eligible') {
    const labour = amount(eligibleLabourIncome, 'eligible assessable labour income');
    const priorCovered = amount(otherCoveredClaims, 'other covered work-related deductions');
    standardCap = cents(Math.min(STANDARD_DEDUCTION_MAX, labour));
    baselineCoveredDeduction = cents(Math.max(priorCovered, standardCap));
    const actualTotalWithBase = cents(Math.max(priorCovered + actualTotal, standardCap));
    actualIncrementalDeduction = cents(Math.max(0, actualTotalWithBase - baselineCoveredDeduction));
    residualStandardActual = cents(Math.max(0, standardCap - (priorCovered + actualTotal)));
    const baselineTaxEffect = taxSaving(income, baselineCoveredDeduction, levyRate);
    actualSaving = cents(Math.max(0, taxSaving(income, actualTotalWithBase, levyRate) - baselineTaxEffect));
    if (fixedApplicable) {
      const fixedTotalWithBase = cents(Math.max(priorCovered + fixedTotal, standardCap));
      fixedIncrementalDeduction = cents(Math.max(0, fixedTotalWithBase - baselineCoveredDeduction));
      residualStandardFixed = cents(Math.max(0, standardCap - (priorCovered + fixedTotal)));
      fixedSaving = cents(Math.max(0, taxSaving(income, fixedTotalWithBase, levyRate) - baselineTaxEffect));
    } else {
      fixedIncrementalDeduction = 0;
      residualStandardFixed = cents(Math.max(0, standardCap - priorCovered));
      fixedSaving = 0;
    }
  }

  const extraDeduction = fixedApplicable ? cents(Math.abs(fixedTotal - actualTotal)) : actualTotal;
  const winningSaving = fixedApplicable ? Math.max(fixedSaving, actualSaving) : actualSaving;
  const extraTaxSaving = fixedApplicable ? cents(Math.abs(fixedSaving - actualSaving)) : actualSaving;

  return {
    hours, fixedEligible, fixedApplicable, fixedConfirmed,
    fixedBase, actualBase, energy: energyCost, internet: internetCost, phone: phoneCost,
    assets: assetsTotal, cleaning: officeCleaning, repairs: repairCost, shared, fixedTotal, actualTotal,
    winner, extraDeduction,
    baselineMode, standardCap, baselineCoveredDeduction,
    fixedIncrementalDeduction, actualIncrementalDeduction,
    residualStandardFixed, residualStandardActual,
    isolatedFixedSaving, isolatedActualSaving,
    fixedSaving, actualSaving,
    winningSaving,
    extraTaxSaving,
  };
}
