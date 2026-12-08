// Regression check: departure cap is visual only and never blocks interactions.
const fs=require('node:fs');
const path=require('node:path');
const assert=require('node:assert/strict');
const js=fs.readFileSync(path.join(__dirname,'..','static','app.js'),'utf8');
const css=fs.readFileSync(path.join(__dirname,'..','static','style.css'),'utf8');
assert(js.includes("const checkoutColors=['#edf0e9'"),'missing light departure colors');
assert(js.includes("cap.className='checkout-cap'"),'missing checkout marker');
assert(js.includes("cap.setAttribute('aria-hidden','true')"),'checkout marker should not duplicate screen reader content');
assert(!js.includes('cap.textContent='),'departure marker must be text-free');
assert(js.indexOf("week.append(cap)")<js.indexOf('week.append(bar)'),'departure caps must render underneath booking bars');
assert(css.includes('pointer-events:none'),'departure marker must not intercept pointer actions');
assert(css.includes('.checkout-cap.week-start'),'week-boundary departure styling missing');
assert(js.includes('const a=b.arrival>weekStart?b.arrival:weekStart,z=b.departure<weekEnd?b.departure:weekEnd;'),'stay boundaries changed');
console.log('Departure indicator visual-only regression: OK');
