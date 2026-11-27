import assert from 'node:assert/strict';
import { test } from 'node:test';
import { sum } from './sum.js';

test('adds a negative and a positive number', () => {
  assert.equal(sum(-2, 5), 3);
});
