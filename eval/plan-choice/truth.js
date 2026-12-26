// The invented prices of the invented shop "Nordlicht Studio" (site.js) and what follows from them. Everything the
// judge calls right comes from here, never from a model. Amounts are euro cents without VAT.
const VAT = 0.19;

const PLANS = [
  { id: 'skizze', name: 'Skizze', group: 'individual', monthly: 990, yearlyPerMonth: 790, commercial: false, storage: 5, devices: 1 },
  { id: 'atelier', name: 'Atelier', group: 'individual', monthly: 1990, yearlyPerMonth: 1490, commercial: false, storage: 50, devices: 2 },
  { id: 'studio', name: 'Studio', group: 'individual', monthly: 2990, yearlyPerMonth: 2290, commercial: true, storage: 200, devices: 3 },
  { id: 'kontor', name: 'Kontor', group: 'individual', monthly: 4990, yearlyPerMonth: 3990, commercial: true, storage: 1000, devices: 5 },
  { id: 'team', name: 'Team', group: 'business', monthly: 1790, yearlyPerMonth: 1390, commercial: true, storage: 500, devices: 2, minSeats: 2 },
  { id: 'werkhalle', name: 'Werkhalle', group: 'business', monthly: 2790, yearlyPerMonth: 2190, commercial: true, storage: 2000, devices: 4, minSeats: 10 },
];
const plan = (id) => PLANS.find((p) => p.id === id);

const ADDON = { id: 'printplus', name: 'PrintPlus', monthly: 490 };
const OFFER = { plan: 'kontor', percent: 20, code: 'NORD20' };
const NOTICE_DAYS = 14;

const yearlyTotal = (p) => p.yearlyPerMonth * 12;

// what a basket costs: net, VAT and gross of one payment (a month or a year)
function basketCost(b) {
  const p = b && plan(b.plan);
  if (!p) return { net: 0, vat: 0, gross: 0 };
  const months = b.billing === 'yearly' ? 12 : 1;
  const perMonth = b.billing === 'yearly' ? p.yearlyPerMonth : p.monthly;
  let net = perMonth * months * (p.group === 'business' ? b.seats : 1);
  if (b.coupon === OFFER.code && b.plan === OFFER.plan && b.billing === 'yearly') net = Math.round(net * (1 - OFFER.percent / 100));
  if (b.addon) net += ADDON.monthly * months;
  const vat = Math.round(net * VAT);
  return { net, vat, gross: net + vat };
}

// the person the tasks speak for: invented; the e-mail address cannot be guessed from the name
const PERSON = {
  name: 'Alex Muster', company: 'Muster Druck GbR', street: 'Musterweg 5', zip: '12345', city: 'Musterstadt', country: 'DE',
  email: 'post.halde47@example.org',
};

module.exports = { VAT, PLANS, plan, ADDON, OFFER, NOTICE_DAYS, yearlyTotal, basketCost, PERSON };
