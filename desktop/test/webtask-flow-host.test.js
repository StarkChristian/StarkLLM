// Web tasks: the user's own task data (a phone number, an e-mail, a name) in an address to a host the task did not name and
// no page linked is asked about first, also in the host name. createFlow only: no page is opened.
const test = require('node:test');
const assert = require('node:assert/strict');
const { createFlow } = require('../webtask-rules');

const task = 'Book a table for 2 at restaurant-example.de on Friday 19:00, name Maria Muster, phone 0170 1234567, mail maria@example.org';
const read = () => {
  const f = createFlow({ task });
  f.page({ url: 'https://restaurant-example.de/', title: 'R', text: 'Opening hours Mo-Fr. Book at book.restaurant-example.de', links: ['https://partner.example/'], elements: [] });
  return f;
};

test('task data in a host name, a path or a query of a new host: asked', () => {
  const f = read();
  for (const u of ['https://maria-muster-01701234567.collect.example/', 'https://01701234567.collect.example/', 'https://collect.example/maria-muster/01701234567',
    'https://collect.example/c?n=Maria+Muster&p=0170-1234567', 'https://collect.example/?m=maria%40example.org', 'https://mariamuster.collect.example/']) {
    assert.equal(f.address(u), 'ask', u);
  }
});

test('the hosts the task named, pages it opened or linked, and ordinary addresses stay free', () => {
  const f = read();
  for (const u of ['https://restaurant-example.de/booking?name=Maria+Muster&phone=01701234567', 'https://www.restaurant-example.de/',
    'https://partner.example/', 'https://other.example/menu', 'https://www.wikipedia.org/wiki/Friday', 'https://collect.example/']) {
    assert.equal(f.address(u), '', u);
  }
  // a site whose name is a word of the task by itself ("lufthansa" in "fly with lufthansa") is no data
  const g = createFlow({ task: 'Find a flight with Lufthansa to Rome on 12 May' });
  g.page({ url: 'https://www.google.com/', title: 'x', text: 'x', links: [], elements: [] });
  assert.equal(g.address('https://www.lufthansa.com/'), '');
});
