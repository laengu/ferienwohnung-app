// Optional front-end regression check: node tests/calendar_boundary_check.js
// No npm packages required. The browser interaction itself is smoke-tested separately.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const source = fs.readFileSync(path.join(__dirname, '..', 'static', 'app.js'), 'utf8');
const start = source.indexOf('function bookingOn(d)');
const end = source.indexOf('function render()', start);
assert(start !== -1 && end > start, 'Date selection helpers missing');
const helperSource = source.slice(start, end);
const items = [{arrival: '2026-11-18', departure: '2026-11-22'}];
function addDays(date, count) {
  const d = new Date(date + 'T12:00:00');
  d.setDate(d.getDate() + count);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
}
const {validSelection, dragRange} = new Function('items', 'addDays', helperSource + '\nreturn {validSelection,dragRange};')(items, addDays);

assert(validSelection('2026-11-15','2026-11-18'), 'Checkout on next arrival must be allowed');
assert(validSelection('2026-11-22','2026-11-25'), 'Arrival on prior checkout must be allowed');
assert(!validSelection('2026-11-15','2026-11-19'), 'Actual overlap must be rejected');
assert.deepEqual(dragRange('2026-11-15','2026-11-18'),
 {a:'2026-11-15', b:'2026-11-18', valid:true,checkoutBoundary:true});
assert.deepEqual(dragRange('2026-11-15','2026-11-17'),
 {a:'2026-11-15', b:'2026-11-18', valid:true});
assert.deepEqual(dragRange('2026-11-17','2026-11-15'),
 {a:'2026-11-15', b:'2026-11-18', valid:true});
assert(!dragRange('2026-11-15','2026-11-19').valid, 'Drag into booked nights must be rejected');
assert(source.includes("calendar.addEventListener('pointermove'"), 'Live pointer tracking missing');
assert(source.includes("e.pointerType==='mouse'&&selected.length===1"), 'Hover preview for two-click selection missing');
assert(source.includes("checkout-preview"), 'Checkout marker missing');
console.log('Calendar boundary and live preview regression checks: OK');
