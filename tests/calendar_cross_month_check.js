// Node-only regression test for cross-month and cross-year selection.
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');
const src = fs.readFileSync(path.join(__dirname, '..', 'static', 'app.js'), 'utf8');
const iso = d => `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
const day = s => new Date(s+'T12:00:00');
const addDays = (s,n) => {const d=day(s);d.setDate(d.getDate()+n);return iso(d)};
const helpers = src.slice(src.indexOf('function calendarWindow(d)'), src.indexOf("$('#prev').onclick="));
const windowFor = new Function('iso','addDays',helpers+'\nreturn calendarWindow;')(iso,addDays);
assert.deepEqual(windowFor(new Date(2027,1,1)), {
 first:'2027-02-01',last:'2027-02-28',weeks:5,gridStart:'2027-02-01',gridEnd:'2027-03-08'
});
assert.equal(windowFor(new Date(2027,2,1)).gridStart,'2027-03-01');
assert.equal(windowFor(new Date(2027,11,1)).gridEnd,'2028-01-03');
const nav = src.slice(src.indexOf('function changeMonth(n)'),src.indexOf('async function load()'));
assert(!nav.includes('selected=[]'),'Changing the visible month or year must not reset pending bookings');
assert(src.includes('const pendingStart=selected.length?selected[0]:(drag?drag.start:null)'), 'Cross-month data fetch missing');
assert(src.includes('Math.max(5,'), 'February must show trailing March days');
assert(src.includes('scheduleEdgeTurn('), 'Drag edge navigation missing');
const tests = src.slice(src.indexOf('function bookingOn(d)'),src.indexOf('function render()'));
const bookings=[{arrival:'2027-03-06',departure:'2027-03-09'}];
const funcs = new Function('items','addDays',tests+'\nreturn {validSelection,dragRange}')(bookings,addDays);
assert(funcs.validSelection('2027-02-27','2027-03-06'),'Checkout on next arrival across months must work');
assert(!funcs.validSelection('2027-02-27','2027-03-07'),'Booked March 6 must block an overnight stay');
assert(funcs.validSelection('2027-12-30','2028-01-02'),'Cross-year selection must work');
assert(!funcs.validSelection('2027-02-27','2028-03-01'),'Stay longer than 365 nights must be blocked');
console.log('Cross-month and cross-year selection checks: OK');
