import { compareMethods } from './model.mjs';

const byId = id => document.getElementById(id);
const form = byId('calculator');
const assetList = byId('assets');
const addAssetButton = byId('add-asset');
const money = new Intl.NumberFormat('en-AU', { style: 'currency', currency: 'AUD', currencyDisplay: 'narrowSymbol' });
const hoursFormat = new Intl.NumberFormat('en-AU', { maximumFractionDigits: 2 });
let assetId = 0;

function setText(id, value) {
  byId(id).textContent = value;
}

function number(id) {
  return byId(id).valueAsNumber;
}

function maybeNumber(input) {
  return input.value === '' ? undefined : input.valueAsNumber;
}

function addAsset(defaults = {}, focus = false) {
  const asset = byId('asset-template').content.firstElementChild.cloneNode(true);
  assetId += 1;
  asset.querySelector('legend').textContent = `Equipment ${assetId}`;
  for (const input of asset.querySelectorAll('input[type="number"]')) {
    input.id = `asset-${assetId}-${input.dataset.field}`;
    input.previousElementSibling.htmlFor = input.id;
    const initialValue = defaults[input.dataset.field];
    if (initialValue != null) input.value = initialValue;
  }
  asset.querySelector('[data-remove]').addEventListener('click', () => {
    asset.remove();
    addAssetButton.focus();
    render();
  });
  assetList.append(asset);
  if (focus) asset.querySelector('input').focus();
}

function readAssets() {
  return Array.from(assetList.children, asset => {
    const get = field => asset.querySelector(`[data-field="${field}"]`);
    return {
      cost: get('cost').valueAsNumber,
      workPercent: get('workPercent').valueAsNumber,
      life: get('life').valueAsNumber,
      days: get('days').valueAsNumber,
      openingValue: maybeNumber(get('openingValue')),
      immediate: get('immediate').checked,
    };
  });
}

function syncFields() {
  const mode = byId('energy').value;
  for (const option of ['usage', 'share']) {
    const fields = byId(`${option}-fields`);
    fields.hidden = option !== mode;
    for (const input of fields.querySelectorAll('input')) input.disabled = fields.hidden;
  }
  const stdFields = byId('standard-eligible-fields');
  const isStdEligible = byId('baselineMode').value === 'standard_eligible';
  stdFields.hidden = !isStdEligible;
  for (const input of stdFields.querySelectorAll('input')) input.disabled = !isStdEligible;

  byId('cleaning').disabled = !byId('dedicated').checked;
  const hasLoggedHours = byId('logged').value !== '';
  for (const id of ['days', 'hours', 'weeks']) byId(id).disabled = hasLoggedHours;
  for (const asset of assetList.children) {
    const immediate = asset.querySelector('[data-field="immediate"]').checked;
    asset.querySelector('[data-field="life"]').disabled = immediate;
  }
}

function readComparison() {
  const method = byId('energy').value;
  const baselineMode = byId('baselineMode').value;
  const fixedEligible = byId('fixedEligible').value;
  return compareMethods({
    income: number('income'),
    levyRate: Number(byId('levy').value),
    fixedEligible,
    baselineMode,
    eligibleLabourIncome: baselineMode === 'standard_eligible' ? number('eligibleLabourIncome') : 0,
    otherCoveredClaims: baselineMode === 'standard_eligible' ? number('otherCoveredClaims') : 0,
    daysPerWeek: number('days'),
    hoursPerDay: number('hours'),
    weeks: number('weeks'),
    loggedHours: maybeNumber(byId('logged')),
    energy: method === 'usage'
      ? { method, unitsPerHour: number('units'), rate: number('rate'), gas: number('gas') }
      : { method, annual: number('energyBill'), percent: number('energyPercent') },
    internet: number('internet'),
    internetPercent: number('internetPercent'),
    phone: number('phone'),
    phonePercent: number('phonePercent'),
    supplies: number('supplies'),
    dedicatedOffice: byId('dedicated').checked,
    cleaning: number('cleaning'),
    repairs: number('repairs'),
    assets: readAssets(),
  });
}

function render() {
  syncFields();
  const error = byId('error');
  const values = byId('result-values');
  try {
    const invalid = form.querySelector('input:invalid');
    if (invalid) {
      const label = invalid.labels[0].textContent.trim();
      throw new RangeError(`${label} — ${invalid.validationMessage}`);
    }
    const result = readComparison();
    const names = {
      fixed: 'Fixed rate (eligible)',
      actual: 'Actual cost',
      tie: 'Same deduction',
      none: 'No WFH deduction recommended',
      conditional: 'Conditional scenario only — confirm fixed-rate eligibility & records',
    };
    const aud = value => money.format(value);
    const hourSource = byId('logged').value === '' ? 'from weekly schedule' : 'from annual log';
    setText('hours-result', `${hoursFormat.format(result.hours)} WFH hours (${hourSource})`);
    setText(
      'fixed-total',
      !result.fixedApplicable
        ? 'Not eligible (excluded)'
        : result.fixedConfirmed
          ? aud(result.fixedTotal)
          : `${aud(result.fixedTotal)} (conditional assumption)`
    );
    setText('actual-total', aud(result.actualTotal));
    setText('winner', names[result.winner]);
    setText(
      'extra-deduction',
      !result.fixedApplicable
        ? result.actualTotal > 0 ? `${aud(result.actualTotal)} (actual cost only; fixed rate ineligible)` : aud(0)
        : result.fixedConfirmed
          ? aud(result.extraDeduction)
          : `${aud(result.extraDeduction)} (conditional)`
    );

    const condTag = result.fixedConfirmed || !result.fixedApplicable ? '' : ' (conditional if fixed-rate eligible)';
    if (result.baselineMode === 'standard_eligible') {
      setText('winning-saving-label', 'Incremental tax & levy reduction above 2026–27 standard deduction');
      setText('extra-saving-label', result.fixedApplicable ? 'Incremental tax difference between WFH methods (after standard baseline)' : 'Incremental tax reduction from substantiated actual costs only');
      setText('winning-saving', `${aud(result.winningSaving)}${condTag}`);
      setText('extra-saving', `${aud(result.extraTaxSaving)}${condTag}`);
      if (!result.fixedApplicable) {
        setText('tax-detail', `Fixed rate excluded (no eligible additional running costs or required records). Substantiated actual-cost incremental reduction above the ${aud(result.baselineCoveredDeduction)} baseline: ${aud(result.actualSaving)} (residual standard deduction ${aud(result.residualStandardActual)}; standalone vs A$0 benchmark ${aud(result.isolatedActualSaving)}).`);
      } else {
        setText('tax-detail', `${result.fixedConfirmed ? '' : 'Conditional fixed-rate comparison — '}Incremental reduction above the ${aud(result.baselineCoveredDeduction)} baseline — fixed ${aud(result.fixedSaving)} (residual standard deduction ${aud(result.residualStandardFixed)}), actual ${aud(result.actualSaving)} (residual standard deduction ${aud(result.residualStandardActual)}). Isolated vs A$0 benchmark: fixed ${aud(result.isolatedFixedSaving)}, actual ${aud(result.isolatedActualSaving)}.`);
      }
      setText('baseline-note', `Confirmed 2026–27 standard-deduction baseline (${aud(result.standardCap)} cap): covered work-related claims reduce the standard deduction dollar-for-dollar rather than stacking on top. This estimates tax liability difference, not a guaranteed cash refund.`);
    } else if (result.baselineMode === 'ineligible') {
      setText('winning-saving-label', 'Standalone estimated tax & levy reduction (ineligible for standard deduction)');
      setText('extra-saving-label', result.fixedApplicable ? 'Standalone tax difference versus the other WFH method' : 'Standalone tax reduction from substantiated actual costs only');
      setText('winning-saving', `${aud(result.winningSaving)}${condTag}`);
      setText('extra-saving', `${aud(result.extraTaxSaving)}${condTag}`);
      setText(
        'tax-detail',
        !result.fixedApplicable
          ? `Fixed rate excluded (not eligible). Standalone actual-cost estimate vs A$0 baseline: ${aud(result.actualSaving)}. Amounts in AUD (not a guaranteed cash refund).`
          : `${result.fixedConfirmed ? '' : 'Conditional fixed-rate assumption — '}Standalone estimate vs A$0 baseline — fixed ${aud(result.fixedSaving)}, actual ${aud(result.actualSaving)}. Amounts in AUD (not a guaranteed cash refund).`
      );
      setText('baseline-note', 'Confirmed ineligible for the 2026–27 A$1,000 standard deduction: shows standalone tax effect against A$0 covered deductions.');
    } else {
      setText('winning-saving-label', 'Isolated benchmark tax effect vs A$0 claims (standard deduction unconfirmed)');
      setText('extra-saving-label', result.fixedApplicable ? 'Isolated benchmark difference between WFH methods (vs A$0 claims)' : 'Isolated benchmark actual-cost effect (fixed rate ineligible)');
      setText('winning-saving', `${aud(result.winningSaving)} (vs A$0 benchmark${condTag ? '; conditional' : ''})`);
      setText('extra-saving', `${aud(result.extraTaxSaving)}${condTag}`);
      setText(
        'tax-detail',
        !result.fixedApplicable
          ? `Fixed rate excluded (not eligible). Isolated actual-cost effect vs A$0 benchmark: ${aud(result.actualSaving)}. Select "Confirmed eligible for 2026–27 standard deduction" on the left to measure incremental tax effect above the A$1,000 standard baseline.`
          : `${result.fixedConfirmed ? '' : 'Conditional fixed-rate assumption — '}Isolated vs A$0 benchmark — fixed ${aud(result.fixedSaving)}, actual ${aud(result.actualSaving)}. Select "Confirmed eligible for 2026–27 standard deduction" on the left to measure incremental tax effect above the A$1,000 standard baseline.`
      );
      setText('baseline-note', '2026–27 ATO standard deduction note: for eligible individuals, covered work expenses reduce the up-to-A$1,000 standard deduction dollar-for-dollar (so total covered claims up to A$1,000 produce A$0 incremental tax saving above the standard baseline).');
    }

    setText('levy-note', byId('levy').value === '0.02'
      ? 'Includes the standard 2% levy over the full taxable income range. Check whether a lower levy or exemption applies to you before relying on the estimate.'
      : 'Income tax only. The estimate excludes the Medicare levy.');
    setText(
      'fixed-detail',
      !result.fixedApplicable
        ? 'Fixed hourly method: Not eligible (requires incurring eligible additional WFH running expenses and keeping contemporaneous full-year actual-hours plus expense records).'
        : `Fixed hourly amount: ${aud(result.fixedBase)}${result.fixedConfirmed ? '' : ' (conditional assumption — confirm actual-hours log & expense records before lodging)'}.`
    );
    setText('actual-detail', `Actual running costs: ${aud(result.actualBase)} (energy ${aud(result.energy)}, internet ${aud(result.internet)}, phone ${aud(result.phone)}, work supplies ${aud(number('supplies'))}).`);
    setText('shared-detail', `${result.fixedApplicable ? 'Added to either method' : 'Substantiated separate items (included in actual cost only while fixed rate is ineligible)'}: ${aud(result.shared)} (equipment ${aud(result.assets)}, office cleaning ${aud(result.cleaning)}, repairs ${aud(result.repairs)}).`);
    error.hidden = true;
    values.hidden = false;
  } catch (problem) {
    if (!(problem instanceof RangeError)) throw problem;
    error.textContent = problem.message;
    error.hidden = false;
    values.hidden = true;
  }
}

addAsset({ cost: 1600, workPercent: 75 });
addAssetButton.addEventListener('click', () => {
  addAsset({}, true);
  render();
});
form.addEventListener('input', render);
form.addEventListener('submit', event => event.preventDefault());
render();
