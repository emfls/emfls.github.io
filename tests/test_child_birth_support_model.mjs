import assert from "node:assert/strict";
import {
  calculateChildAllowanceMonths,
  calculateChildAllowanceSchedule2026To2030,
  calculateChildSupport2026,
  calculateGeneralChildTaxCredit,
  getChildAllowanceAgeLimit,
  getChildAllowanceMonthlyRate2026,
  isTargetChildEligibleForGeneralTaxCredit,
} from "../kor/util/child-birth-parental-allowance-tax-credit-2026/model.mjs";

const cases = [
  {
    name: "1. 2026-01 firstborn Seoul newborn: 0 general + 300k birth = 300k tax cap, 15.5M combined (not 15.75M)",
    run() {
      const res = calculateChildSupport2026({
        taxYear: 2026,
        childBirthYear: 2026,
        childBirthMonth: 1,
        childRank: 1,
        otherEligibleTaxCreditChildren: 0,
        regionTier: "metro_general",
        isBirthYear: true,
        useDaycare: false,
      });
      assert.equal(res.taxCredit.targetChildGeneralEligible, false);
      assert.equal(res.taxCredit.generalChildTaxCredit, 0);
      assert.equal(res.taxCredit.birthYearBonusCredit, 300000);
      assert.equal(res.taxCredit.totalYearEndTaxCreditCap, 300000);
      assert.equal(res.childAllowance.months, 12);
      assert.equal(res.childAllowance.monthlyTotal, 100000);
      assert.equal(res.childAllowance.annualTotal, 1200000);
      assert.equal(res.firstMeetingVoucher, 2000000);
      assert.equal(res.parentalAllowance.cashTotal, 12000000);
      assert.equal(res.totals.cashTotalYear, 13200000);
      assert.equal(res.totals.voucherTotalYear, 2000000);
      assert.equal(res.totals.combinedIllustrativeTotal, 15500000);
    },
  },
  {
    name: "2. 2026-01 firstborn Chungju (non_metro_general): 105k/m, 1.26M/y, 15.56M combined",
    run() {
      const res = calculateChildSupport2026({
        taxYear: 2026,
        childBirthYear: 2026,
        childBirthMonth: 1,
        childRank: 1,
        otherEligibleTaxCreditChildren: 0,
        regionTier: "non_metro_general",
        isBirthYear: true,
        useDaycare: false,
      });
      assert.equal(res.childAllowance.monthlyTotal, 105000);
      assert.equal(res.childAllowance.annualTotal, 1260000);
      assert.equal(res.totals.cashTotalYear, 13260000);
      assert.equal(res.totals.combinedIllustrativeTotal, 15560000);
    },
  },
  {
    name: "3. Depopulation preferential 110k cash (+10k local voucher bonus when toggled)",
    run() {
      const noVoucher = getChildAllowanceMonthlyRate2026({
        regionTier: "depopulation_preferential",
        useLocalVoucherBonus: false,
      });
      assert.equal(noVoucher.cashMonthly, 110000);
      assert.equal(noVoucher.voucherBonusMonthly, 0);
      assert.equal(noVoucher.totalMonthly, 110000);

      const withVoucher = calculateChildSupport2026({
        taxYear: 2026,
        childBirthYear: 2026,
        childBirthMonth: 1,
        regionTier: "depopulation_preferential",
        useLocalVoucherBonus: true,
      });
      assert.equal(withVoucher.childAllowance.monthlyCash, 110000);
      assert.equal(withVoucher.childAllowance.monthlyVoucherBonus, 10000);
      assert.equal(withVoucher.childAllowance.monthlyTotal, 120000);
      assert.equal(withVoucher.childAllowance.cashYear, 1320000);
      assert.equal(withVoucher.childAllowance.voucherYear, 120000);
      assert.equal(withVoucher.childAllowance.annualTotal, 1440000);
    },
  },
  {
    name: "4. Depopulation special 120k cash (+10k local voucher bonus -> 130k/m)",
    run() {
      const res = calculateChildSupport2026({
        taxYear: 2026,
        childBirthYear: 2026,
        childBirthMonth: 1,
        regionTier: "depopulation_special",
        useLocalVoucherBonus: true,
      });
      assert.equal(res.childAllowance.monthlyCash, 120000);
      assert.equal(res.childAllowance.monthlyVoucherBonus, 10000);
      assert.equal(res.childAllowance.monthlyTotal, 130000);
      assert.equal(res.childAllowance.annualTotal, 1560000);
    },
  },
  {
    name: "5. Unknown region tier keeps monthly/annual totals null and sets REVIEW_REGION_REQUIRED",
    run() {
      const res = calculateChildSupport2026({
        taxYear: 2026,
        childBirthYear: 2026,
        childBirthMonth: 1,
        regionTier: "unknown",
        useLocalVoucherBonus: true,
      });
      assert.equal(res.childAllowance.status, "REVIEW_REGION_REQUIRED");
      assert.equal(res.childAllowance.monthlyTotal, null);
      assert.equal(res.childAllowance.annualTotal, null);
      assert.equal(res.totals.status, "REVIEW_REGION_REQUIRED");
      assert.equal(res.totals.cashTotalYear, null);
      assert.equal(res.totals.combinedIllustrativeTotal, null);
    },
  },
  {
    name: "6. 2017-07 child in 2026: excluded from general tax credit (0), child allowance 2026-2030 = 12/12/12/12/6",
    run() {
      const res = calculateChildSupport2026({
        taxYear: 2026,
        childBirthYear: 2017,
        childBirthMonth: 7,
        otherEligibleTaxCreditChildren: 0,
        regionTier: "metro_general",
        isBirthYear: false,
      });
      assert.equal(res.taxCredit.targetChildGeneralEligible, false);
      assert.equal(res.taxCredit.generalChildTaxCredit, 0);
      assert.equal(res.taxCredit.totalYearEndTaxCreditCap, 0);
      assert.equal(res.childAllowance.months, 12);
      assert.equal(res.childAllowance.annualTotal, 1200000);
      assert.deepEqual(res.childAllowance.schedule2026To2030.byYear, {
        2026: 12,
        2027: 12,
        2028: 12,
        2029: 12,
        2030: 6,
      });
      assert.equal(res.childAllowance.schedule2026To2030.fiveYearMonths, 54);
    },
  },
  {
    name: "7. 2017-07 child in 2030: joins general tax credit (250k) and gets 6m allowance",
    run() {
      const res = calculateChildSupport2026({
        taxYear: 2030,
        childBirthYear: 2017,
        childBirthMonth: 7,
        otherEligibleTaxCreditChildren: 0,
        regionTier: "metro_general",
        isBirthYear: false,
      });
      assert.equal(getChildAllowanceAgeLimit(2030), 13);
      assert.equal(res.taxCredit.targetChildGeneralEligible, true);
      assert.equal(res.taxCredit.generalChildTaxCredit, 250000);
      assert.equal(res.childAllowance.months, 6);
      assert.equal(res.childAllowance.annualTotal, 600000);
    },
  },
  {
    name: "8. 2016-05 child in 2026: 0 child allowance, 250k general tax credit",
    run() {
      const res = calculateChildSupport2026({
        taxYear: 2026,
        childBirthYear: 2016,
        childBirthMonth: 5,
        otherEligibleTaxCreditChildren: 0,
        regionTier: "metro_general",
        isBirthYear: false,
      });
      assert.equal(res.childAllowance.months, 0);
      assert.equal(res.childAllowance.annualTotal, 0);
      assert.equal(res.taxCredit.targetChildGeneralEligible, true);
      assert.equal(res.taxCredit.generalChildTaxCredit, 250000);
    },
  },
  {
    name: "9. 2026-07 July newborn gets 6m in 2026 (600k metro / 630k non-metro) vs 12m reference",
    run() {
      const seoul = calculateChildSupport2026({
        taxYear: 2026,
        childBirthYear: 2026,
        childBirthMonth: 7,
        regionTier: "metro_general",
      });
      assert.equal(seoul.childAllowance.months, 6);
      assert.equal(seoul.childAllowance.annualTotal, 600000);
      assert.equal(seoul.childAllowance.hypothetical12MonthReference, 1200000);
      assert.equal(seoul.parentalAllowance.cashTotal, 6000000);

      const chungjuMonths = calculateChildAllowanceMonths({
        targetYear: 2026,
        birthYear: 2026,
        birthMonth: 7,
      });
      assert.equal(chungjuMonths, 6);
      assert.equal(
        calculateChildAllowanceSchedule2026To2030({ birthYear: 2026, birthMonth: 7 }).byYear[2026],
        6
      );
    },
  },
  {
    name: "10. Multi-child tax credit scaling: 3 eligible = 950k, 4 eligible = 1.35M",
    run() {
      assert.equal(calculateGeneralChildTaxCredit(0), 0);
      assert.equal(calculateGeneralChildTaxCredit(1), 250000);
      assert.equal(calculateGeneralChildTaxCredit(2), 550000);
      assert.equal(calculateGeneralChildTaxCredit(3), 950000);
      assert.equal(calculateGeneralChildTaxCredit(4), 1350000);

      const three = calculateChildSupport2026({
        taxYear: 2026,
        childBirthYear: 2016,
        childBirthMonth: 5,
        otherEligibleTaxCreditChildren: 2,
        isBirthYear: false,
      });
      assert.equal(three.taxCredit.generalChildTaxCredit, 950000);

      const four = calculateChildSupport2026({
        taxYear: 2026,
        childBirthYear: 2016,
        childBirthMonth: 5,
        otherEligibleTaxCreditChildren: 3,
        isBirthYear: false,
      });
      assert.equal(four.taxCredit.generalChildTaxCredit, 1350000);
    },
  },
  {
    name: "11. 2026 second newborn + 1 eligible older sibling (2016): 250k general + 500k birth = 750k",
    run() {
      const res = calculateChildSupport2026({
        taxYear: 2026,
        childBirthYear: 2026,
        childBirthMonth: 1,
        childRank: 2,
        otherEligibleTaxCreditChildren: 1,
        regionTier: "metro_general",
        isBirthYear: true,
      });
      assert.equal(res.taxCredit.generalChildTaxCredit, 250000);
      assert.equal(res.taxCredit.birthYearBonusCredit, 500000);
      assert.equal(res.taxCredit.totalYearEndTaxCreditCap, 750000);
      assert.equal(isTargetChildEligibleForGeneralTaxCredit({ taxYear: 2026, childBirthYear: 2018 }), false);
    },
  },
  {
    name: "12. Daycare branch (2026-01): splits parental allowance 6.48M voucher + 5.52M cash",
    run() {
      const res = calculateChildSupport2026({
        taxYear: 2026,
        childBirthYear: 2026,
        childBirthMonth: 1,
        childRank: 1,
        regionTier: "metro_general",
        isBirthYear: true,
        useDaycare: true,
      });
      assert.equal(res.parentalAllowance.grossTotal, 12000000);
      assert.equal(res.parentalAllowance.daycareVoucherOffsetTotal, 6480000);
      assert.equal(res.parentalAllowance.cashTotal, 5520000);
      assert.equal(res.totals.cashTotalYear, 6720000);
      assert.equal(res.totals.voucherTotalYear, 8480000);
      assert.equal(res.totals.combinedIllustrativeTotal, 15500000);
    },
  },
  {
    name: "13. Omitting regionTier defaults to REVIEW_REGION_REQUIRED (never silent Capital Metro)",
    run() {
      const rateOmitted = getChildAllowanceMonthlyRate2026();
      assert.equal(rateOmitted.status, "REVIEW_REGION_REQUIRED");
      assert.equal(rateOmitted.monthlyTotal, undefined);
      assert.equal(rateOmitted.totalMonthly, null);

      const res = calculateChildSupport2026({
        taxYear: 2026,
        childBirthYear: 2026,
        childBirthMonth: 1,
        childRank: 1,
      });
      assert.equal(res.regionTier, "unknown");
      assert.equal(res.childAllowance.status, "REVIEW_REGION_REQUIRED");
      assert.equal(res.childAllowance.monthlyTotal, null);
      assert.equal(res.totals.status, "REVIEW_REGION_REQUIRED");
      assert.equal(res.totals.combinedIllustrativeTotal, null);
    },
  },
  {
    name: "14. metro_general & non_metro_general keep local voucher bonus at 0 even when flag true",
    run() {
      const metro = calculateChildSupport2026({
        taxYear: 2026,
        childBirthYear: 2026,
        childBirthMonth: 1,
        regionTier: "metro_general",
        useLocalVoucherBonus: true,
      });
      assert.equal(metro.childAllowance.monthlyVoucherBonus, 0);
      assert.equal(metro.childAllowance.monthlyTotal, 100000);

      const chungju = calculateChildSupport2026({
        taxYear: 2026,
        childBirthYear: 2026,
        childBirthMonth: 1,
        regionTier: "non_metro_general",
        useLocalVoucherBonus: true,
      });
      assert.equal(chungju.childAllowance.monthlyVoucherBonus, 0);
      assert.equal(chungju.childAllowance.monthlyTotal, 105000);
    },
  },
];

let passed = 0;
for (const tc of cases) {
  tc.run();
  passed += 1;
  console.log("PASS:", tc.name);
}
console.log(`ALL_PASSED ${passed}/${cases.length}`);
