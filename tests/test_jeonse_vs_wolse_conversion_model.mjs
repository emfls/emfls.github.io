import assert from "node:assert/strict";
import {
  CURRENT_BOK_EFFECTIVE_DATE,
  CURRENT_BOK_RATE_PCT,
  calculateJeonseVsWolse
} from "../kor/util/jeonse-vs-wolse-conversion-rate-loan-2026/model.mjs";

const baseParams = {
  conversionType: "existing_residential_conversion",
  conversionDate: "2026-12-04",
  jeonseDeposit: 200_000_000,
  wolseDeposit: 80_000_000,
  existingMonthlyRent: 0,
  jeonseOwnFunds: 50_000_000,
  jeonseLoanRate: 4.2,
  totalSalary: 50_000_000,
  isHomelessHead: true,
  isEligibleHouse: true
};

// Default BOK base rate check (must default to 3.25% -> 5.25% cap)
{
  const res = calculateJeonseVsWolse({ ...baseParams, monthlyRent: 510_000 });
  assert.equal(CURRENT_BOK_RATE_PCT, 3.25);
  assert.equal(CURRENT_BOK_EFFECTIVE_DATE, "2026-11-26");
  assert.equal(res.bokBaseRate, 3.25);
  assert.equal(res.legalConversionRate, 5.25);
  assert.equal(res.legalMaxMonthlyRent, 525_000);
  assert.equal(res.isLegalRateExceeded, false);
  assert.equal(res.statutoryStatus, "APPLICABLE");
}

// Regression 1: 3.25% + 510,000 -> within 525,000 cap (false)
{
  const res = calculateJeonseVsWolse({ ...baseParams, bokBaseRate: 3.25, monthlyRent: 510_000 });
  assert.equal(res.legalConversionRate, 5.25);
  assert.equal(res.legalMaxMonthlyRent, 525_000);
  assert.equal(res.isLegalRateExceeded, false);
}

// Regression 2: 3.25% + 525,000 exact boundary -> within cap (false)
{
  const res = calculateJeonseVsWolse({ ...baseParams, bokBaseRate: 3.25, monthlyRent: 525_000 });
  assert.equal(res.isLegalRateExceeded, false);
  assert.equal(res.monthlyExcessAmount, 0);
}

// Regression 3: 3.25% + 525,001 (+1 KRW over cap) -> exceeded (true)
{
  const res = calculateJeonseVsWolse({ ...baseParams, bokBaseRate: 3.25, monthlyRent: 525_001 });
  assert.equal(res.isLegalRateExceeded, true);
  assert.equal(res.monthlyExcessAmount, 1);
  assert.equal(res.statutoryVerdict, "EXCEEDED");
}

// Regression 4: 3.25% + 525,500 -> exceeded (true)
{
  const res = calculateJeonseVsWolse({ ...baseParams, bokBaseRate: 3.25, monthlyRent: 525_500 });
  assert.equal(res.isLegalRateExceeded, true);
  assert.equal(res.monthlyExcessAmount, 500);
}

// Regression 5: Historical date with confirmed 3.00% BOK + 510,000 -> exceeded (500,000 cap); unconfirmed -> REVIEW
{
  const res = calculateJeonseVsWolse({
    ...baseParams,
    conversionDate: "2026-10-01",
    bokBaseRate: 3.0,
    bokRateConfirmed: true,
    monthlyRent: 510_000
  });
  assert.equal(res.legalConversionRate, 5.0);
  assert.equal(res.legalMaxMonthlyRent, 500_000);
  assert.equal(res.isLegalRateExceeded, true);
  assert.equal(res.monthlyExcessAmount, 10_000);

  const unconfirmed = calculateJeonseVsWolse({
    ...baseParams,
    conversionDate: "2026-10-01",
    bokBaseRate: 3.0,
    bokRateConfirmed: false,
    monthlyRent: 510_000
  });
  assert.equal(unconfirmed.statutoryStatus, "REVIEW");
  assert.equal(unconfirmed.isLegalRateExceeded, null);
  assert.equal(unconfirmed.legalMaxMonthlyRent, null);
}

// Regression 6: Two new listings / non-conversion comparison -> REVIEW (general comparison still computed)
{
  const res = calculateJeonseVsWolse({
    ...baseParams,
    conversionType: "new_contract_comparison",
    monthlyRent: 600_000
  });
  assert.equal(res.statutoryStatus, "REVIEW");
  assert.equal(res.isLegalRateExceeded, null);
  assert.equal(res.legalMaxMonthlyRent, null);
  assert.ok(res.totalMonthlyJeonseCost > 0 && res.totalMonthlyWolseCost > 0);
}

// Regression 7: Zero deposit delta -> NOT_APPLICABLE
{
  const res = calculateJeonseVsWolse({
    ...baseParams,
    jeonseDeposit: 200_000_000,
    wolseDeposit: 200_000_000,
    monthlyRent: 500_000
  });
  assert.equal(res.statutoryStatus, "NOT_APPLICABLE");
  assert.equal(res.isLegalRateExceeded, null);
  assert.equal(res.legalMaxMonthlyRent, null);
}

// Extra check: explicit bokBaseRate: 0 must NOT fall back to default 3.25
{
  const res = calculateJeonseVsWolse({
    ...baseParams,
    conversionDate: "2026-12-04",
    bokBaseRate: 0,
    monthlyRent: 200_001
  });
  assert.equal(res.bokBaseRate, 0);
  assert.equal(res.legalConversionRate, 2.0);
  assert.equal(res.legalMaxMonthlyRent, 200_000);
  assert.equal(res.isLegalRateExceeded, true);
}

console.log("ALL_JEONSE_WOLSE_CONVERSION_REGRESSIONS_PASSED");
