import { t } from '../i18n';

// The kinds of letters (backend locale_rules.TYPES, plus "receipt" of the tax package) and the folders of the tax
// package, in the UI language. The engine writes its own names only into the files it makes (the tax package is in
// one of its six export languages); the screens use these, so the Arabic, Persian, Chinese and Japanese UI showed
// "Invoice" and "Tax notice" in the preview of the tax package before (§53).

export const KIND_LABEL = {
  debt_collection: t('Debt collection'),
  reminder: t('Reminder'),
  fine: t('Fine'),
  tax_notice: t('Tax notice'),
  payslip: t('Payslip'),
  termination: t('Cancellation'),
  statement: t('Statement'),
  invoice: t('Invoice'),
  job_offer: t('Job offer'),
  contract: t('Contract'),
  invitation: t('Invitation or appointment'),
  medical: t('Medical letter'),
  price_change: t('Change of terms'),
  rent_increase: t('Rent increase'),
  payment_notice: t('Direct debit notice'),
  notice: t('Official notice'),
  insurance: t('Insurance'),
  prize: t('Prize notice'),
  message: t('Text message'),
  receipt: t('Receipt'),
};

/** The kind of a letter in words; a kind without a name (or none) is "Document". */
export function kindLabel(kind) {
  return KIND_LABEL[kind] || t('Document');
}

export const CATEGORY_LABEL = {
  tax: t('Tax'),
  insurance: t('Insurance'),
  housing: t('Housing'),
  work: t('Work'),
  health: t('Health'),
  other: t('Other'),
};
