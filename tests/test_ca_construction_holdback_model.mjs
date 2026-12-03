import assert from 'node:assert/strict';
import { calculateConstructionHoldback } from '../util/ca-construction-holdback-10-percent-ontario-annual-release-bc-55-day-2026-calculator/model.mjs';

// Case 1: 2027-03-02 Form 6 publication -> 2027-05-01 ~ 2027-05-15
{
  const res = calculateConstructionHoldback({
    province: 'ON',
    totalContractValue: 3000000,
    projectDurationYears: 3,
    lineOfCreditInterestRate: 7.5,
    startDate: '2026-03-02',
    form6PublicationDate: '2027-03-02'
  });
  const on = res.ontarioAnnualReform;
  assert.equal(on.status, 'OK');
  assert.equal(on.firstEligibleAnniversary, '2027-03-02');
  assert.equal(on.releaseWindowStart, '2027-05-01');
  assert.equal(on.releaseWindowEnd, '2027-05-15');
  assert.equal(on.schedule[0].anniversaryDate, '2027-03-02');
  assert.equal(on.schedule[0].form6NoticeDeadline, '2027-03-16');
  assert.equal(on.schedule[1].releaseStatus, 'REVIEW');
  assert.equal(on.schedule[1].releaseWindowStart, null);
}

// Case 2: 2027-03-12 Form 6 publication -> 2027-05-11 ~ 2027-05-25 (both weekdays)
{
  const res = calculateConstructionHoldback({
    province: 'ON',
    startDate: '2026-03-02',
    form6PublicationDate: '2027-03-12'
  });
  const on = res.ontarioAnnualReform;
  assert.equal(on.status, 'OK');
  assert.equal(on.releaseWindowStart, '2027-05-11');
  assert.equal(on.releaseWindowEnd, '2027-05-25');
  assert.equal(on.weekendReviewRequired, false);
}

// Case 3: 2027-03-16 Form 6 publication -> 2027-05-15 ~ 2027-05-29 (weekend boundary review)
{
  const res = calculateConstructionHoldback({
    province: 'ON',
    startDate: '2026-03-02',
    form6PublicationDate: '2027-03-16'
  });
  const on = res.ontarioAnnualReform;
  assert.equal(on.status, 'OK');
  assert.equal(on.releaseWindowStart, '2027-05-15');
  assert.equal(on.releaseWindowEnd, '2027-05-29');
  assert.equal(on.weekendReviewRequired, true);
}

// Case 4: Missing Form 6 publication date -> REVIEW and suppress all statutory payout dates
{
  const res = calculateConstructionHoldback({
    province: 'ON',
    startDate: '2026-03-02',
    form6PublicationDate: ''
  });
  const on = res.ontarioAnnualReform;
  assert.equal(on.status, 'REVIEW');
  assert.equal(on.releaseWindowStart, null);
  assert.equal(on.releaseWindowEnd, null);
  assert.equal(on.subcontractorFlowDownDeadline, null);
  assert.equal(on.schedule[0].releaseWindowStart, null);
}

// Case 5: Blocking lien / s. 26(7) impediment -> REVIEW and suppress dates even with Form 6 / receipt dates
{
  const res = calculateConstructionHoldback({
    province: 'ON',
    startDate: '2026-03-02',
    form6PublicationDate: '2027-03-12',
    actualOwnerReceiptDate: '2027-05-25',
    blockingLienOrSetoff: true
  });
  const on = res.ontarioAnnualReform;
  assert.equal(on.status, 'REVIEW');
  assert.equal(on.releaseWindowStart, null);
  assert.equal(on.releaseWindowEnd, null);
  assert.equal(on.subcontractorFlowDownDeadline, null);
  assert.equal(on.subcontractorStatus, 'REVIEW');
}

// Case 6: Pre-2026 general transition (2025-08-18 -> 2nd post-transition anniversary 2027-08-18) vs unconfirmed REVIEW
{
  const resConfirmed = calculateConstructionHoldback({
    province: 'ON',
    startDate: '2025-08-18',
    transitionStatus: 'pre2026_general',
    form6PublicationDate: ''
  });
  assert.equal(resConfirmed.ontarioAnnualReform.firstEligibleAnniversary, '2027-08-18');
  assert.equal(resConfirmed.ontarioAnnualReform.status, 'REVIEW');

  const resUnconfirmed = calculateConstructionHoldback({
    province: 'ON',
    startDate: '2025-08-18',
    transitionStatus: 'auto',
    form6PublicationDate: '2027-08-18'
  });
  assert.equal(resUnconfirmed.ontarioAnnualReform.firstEligibleAnniversary, null);
  assert.equal(resUnconfirmed.ontarioAnnualReform.status, 'REVIEW');
  assert.equal(resUnconfirmed.ontarioAnnualReform.releaseWindowStart, null);
}

// Case 7: Downstream subcontractor flow-down (+14d from actual owner receipt date: 2027-05-25 -> 2027-06-08)
{
  const res = calculateConstructionHoldback({
    province: 'ON',
    startDate: '2026-03-02',
    form6PublicationDate: '2027-03-12',
    actualOwnerReceiptDate: '2027-05-25',
    blockingLienOrSetoff: false
  });
  const on = res.ontarioAnnualReform;
  assert.equal(on.status, 'OK');
  assert.equal(on.subcontractorStatus, 'OK');
  assert.equal(on.subcontractorFlowDownDeadline, '2027-06-08');
}

// Case 8: BC Builders Lien sanity check
{
  const res = calculateConstructionHoldback({
    province: 'BC',
    totalContractValue: 3000000,
    projectDurationYears: 3,
    startDate: '2026-03-02'
  });
  assert.equal(res.bcBuildersLien.substantialCompletionDate, '2029-03-02');
  assert.equal(res.bcBuildersLien.lienFiling45DayDeadline, '2029-04-16');
  assert.equal(res.bcBuildersLien.holdbackRelease55DayDate, '2029-04-26');
  assert.equal(res.bcBuildersLien.mandatoryJointAccountRequired, true);
}

console.log('ALL_ONTARIO_HOLDBACK_8_SUITES_PASSED');
