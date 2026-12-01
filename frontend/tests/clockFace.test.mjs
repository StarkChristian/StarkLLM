import test from 'node:test';
import assert from 'node:assert';
import { handAngles } from '../src/utils/clockFace.js';

test('the hands of the clock', () => {
  const at = (h, m, s = 0) => handAngles(new Date(2026, 10, 30, h, m, s));
  assert.deepStrictEqual(at(0, 0), { hour: 0, minute: 0 });
  assert.deepStrictEqual(at(12, 0), { hour: 0, minute: 0 });
  assert.deepStrictEqual(at(3, 0), { hour: 90, minute: 0 });
  assert.deepStrictEqual(at(21, 30), { hour: 285, minute: 180 });
  assert.deepStrictEqual(at(6, 15, 30), { hour: 187.75, minute: 93 });
});
