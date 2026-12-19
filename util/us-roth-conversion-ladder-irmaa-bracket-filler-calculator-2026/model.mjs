export const CONVERSION_YEAR = 2026;
export const MEDICARE_YEAR = CONVERSION_YEAR + 2;
export const UNLOCK_YEAR = CONVERSION_YEAR + 5;
const MAX_INPUT = 100_000_000;

const rates = [10, 12, 22, 24, 32, 35, 37];

// Official IRS (Rev. Proc. 2025-32 / Rev. Proc. 2026-35) & CMS Medicare IRMAA schedules.
// Monthly Part B & Part D surcharges are stored in cents per enrollee.
export const SCHEDULES = Object.freeze({
  2026: Object.freeze({
    medicareYear: 2028,
    unlockYear: 2031,
    cmsBenchmarkYear: 2026,
    partBStandard: 20290,
    partB: Object.freeze([0, 8120, 20290, 32460, 44630, 48700]),
    partD: Object.freeze([0, 1450, 3750, 6040, 8330, 9100]),
    filing: Object.freeze({
      single: Object.freeze({
        standard: 16100, aged: 2050, phaseout: 75000, people: 1,
        brackets: Object.freeze([12400, 50400, 105700, 201775, 256225, 640600]),
        cliffs: Object.freeze([109000, 137000, 171000, 205000, 499999]),
      }),
      joint: Object.freeze({
        standard: 32200, aged: 1650, phaseout: 150000, people: 2,
        brackets: Object.freeze([24800, 100800, 211400, 403550, 512450, 768700]),
        cliffs: Object.freeze([218000, 274000, 342000, 410000, 749999]),
      }),
      head: Object.freeze({
        standard: 24150, aged: 2050, phaseout: 75000, people: 1,
        brackets: Object.freeze([17700, 67450, 105700, 201750, 256200, 640600]),
        cliffs: Object.freeze([109000, 137000, 171000, 205000, 499999]),
      }),
    }),
  }),
  2027: Object.freeze({
    medicareYear: 2029,
    unlockYear: 2032,
    cmsBenchmarkYear: 2027,
    partBStandard: 20940,
    partB: Object.freeze([0, 8370, 20940, 33500, 46060, 50240]),
    partD: Object.freeze([0, 1540, 3970, 6400, 8830, 9640]),
    filing: Object.freeze({
      single: Object.freeze({
        standard: 16600, aged: 2100, phaseout: 75000, people: 1,
        brackets: Object.freeze([12800, 52025, 109125, 208325, 264550, 661375]),
        cliffs: Object.freeze([112000, 141000, 177000, 212000, 499999]),
      }),
      joint: Object.freeze({
        standard: 33200, aged: 1700, phaseout: 150000, people: 2,
        brackets: Object.freeze([25600, 104050, 218250, 416650, 529100, 793650]),
        cliffs: Object.freeze([224000, 282000, 354000, 424000, 749999]),
      }),
      head: Object.freeze({
        standard: 24925, aged: 2100, phaseout: 75000, people: 1,
        brackets: Object.freeze([18250, 69650, 109100, 208300, 264550, 661350]),
        cliffs: Object.freeze([112000, 141000, 177000, 212000, 499999]),
      }),
    }),
  }),
});

function annualSurcharge(schedule, tier, partBCount, partDCount) {
  return 12 * (schedule.partB[tier] * partBCount + schedule.partD[tier] * partDCount);
}

function progressiveTax(taxableCents, brackets) {
  let taxHundredthsOfCent = 0;
  let lowerCents = 0;
  for (const [index, rate] of rates.entries()) {
    const upperCents = (brackets[index] ?? Infinity) * 100;
    taxHundredthsOfCent += (Math.min(upperCents, taxableCents) - lowerCents) * rate;
    if (taxableCents <= upperCents) break;
    lowerCents = upperCents;
  }
  return taxHundredthsOfCent;
}

export function calculateConversion({
  year = CONVERSION_YEAR,
  status, agi, taxExemptInterest, seniorAddbacks, age, spouseAge, partBCount, partDCount, proposed, targetRate,
}) {
  const taxYear = Number(year);
  const schedule = Number.isInteger(taxYear) && Object.hasOwn(SCHEDULES, taxYear) ? SCHEDULES[taxYear] : null;
  if (!schedule) throw new RangeError('Select tax year 2026 or 2027.');

  const rules = Object.hasOwn(schedule.filing, status) ? schedule.filing[status] : null;
  if (!rules || ![12, 22, 24].includes(targetRate)) throw new RangeError('Select a supported status and tax bracket.');
  for (const [value, min, max] of [
    [agi, -MAX_INPUT, MAX_INPUT], [taxExemptInterest, 0, MAX_INPUT], [seniorAddbacks, 0, MAX_INPUT],
    [proposed, 0, 2 * MAX_INPUT], [partBCount, 0, rules.people], [partDCount, 0, rules.people],
  ]) {
    if (!Number.isInteger(value) || value < min || value > max) throw new RangeError('Check whole-dollar amounts and enrollee counts.');
  }
  for (const value of rules.people === 2 ? [age, spouseAge] : [age]) {
    if (!Number.isFinite(value) || value < 0 || value > 120) throw new RangeError('Enter ages between 0 and 120.');
  }

  const seniors = Number(age >= 65) + Number(rules.people === 2 && spouseAge >= 65);
  const standard = rules.standard + rules.aged * seniors;

  // OBBBA enhanced senior deduction (2025-2028, unindexed): $6,000 per eligible senior,
  // reduced by 6% of MAGI above $75,000 (Single/HoH) or $150,000 (Joint) per eligible person.
  function taxPosition(conversion) {
    const excessMagi = Math.max(0, agi + conversion + seniorAddbacks - rules.phaseout);
    const seniorDeductionCents = seniors * Math.max(0, 600000 - 6 * excessMagi);
    const taxableCents = Math.max(0, (agi + conversion - standard) * 100 - seniorDeductionCents);
    return { seniorDeductionCents, taxableCents };
  }

  const baseline = taxPosition(0);
  const baselineTax = progressiveTax(baseline.taxableCents, rules.brackets);
  const baseMagi = agi + taxExemptInterest;
  const tierFor = (magi) => rules.cliffs.filter((ceiling) => magi > ceiling).length;
  const baseTier = tierFor(baseMagi);
  const baseSurcharge = annualSurcharge(schedule, baseTier, partBCount, partDCount);
  const cliffCeiling = rules.cliffs[baseTier] ?? null;
  const irmaaHeadroom = cliffCeiling === null ? null : cliffCeiling - baseMagi;
  const nextCliffCost = cliffCeiling === null ? null :
    (annualSurcharge(schedule, baseTier + 1, partBCount, partDCount) - baseSurcharge) / 100;

  function scenario(conversion) {
    const { seniorDeductionCents, taxableCents } = taxPosition(conversion);
    const magi = baseMagi + conversion;
    const tier = tierFor(magi);
    const taxCents = Math.round((progressiveTax(taxableCents, rules.brackets) - baselineTax) / 100);
    const irmaaCents = annualSurcharge(schedule, tier, partBCount, partDCount) - baseSurcharge;
    const totalCents = taxCents + irmaaCents;
    return {
      conversion, magi, tier, taxableIncome: taxableCents / 100, seniorDeduction: seniorDeductionCents / 100,
      addedTax: taxCents / 100, addedIrmaa: irmaaCents / 100, totalCost: totalCents / 100,
      allInRate: conversion === 0 ? null : totalCents / (100 * conversion),
    };
  }

  const room = [12, 22, 24].map((rate) => {
    const ceiling = rules.brackets[rates.indexOf(rate)];
    const ceilingCents = ceiling * 100;
    // Taxable income rises monotonically, including while the senior deduction phases out.
    let low = 0;
    let high = Math.max(0, ceiling + standard + 6000 * seniors - agi);
    while (low < high) {
      const mid = Math.ceil((low + high) / 2);
      if (taxPosition(mid).taxableCents <= ceilingCents) low = mid;
      else high = mid - 1;
    }
    return { rate, ceiling, taxableRoom: Math.max(0, ceilingCents - baseline.taxableCents) / 100, conversionRoom: low };
  });
  const targetRoom = room.find(({ rate }) => rate === targetRate).conversionRoom;
  const safe = partBCount + partDCount === 0 ? targetRoom : Math.min(targetRoom, irmaaHeadroom ?? Infinity);

  return {
    year: taxYear,
    cmsBenchmarkYear: schedule.cmsBenchmarkYear,
    medicareYear: schedule.medicareYear,
    unlockYear: schedule.unlockYear,
    standardDeduction: standard,
    baseline: scenario(0),
    proposed: scenario(proposed),
    optimized: scenario(safe),
    room,
    cliffCeiling,
    nextCliffCost,
    irmaaHeadroom,
    earlyWithdrawalWarning: age < 59.5,
  };
}
