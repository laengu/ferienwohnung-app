let csrf='',me=null,view=new Date(),selected=[],items=[],activeBooking=null,drag=null,hoverDate=null,loadGeneration=0,calendarLoading=false,edgeTurnTimer=null;view.setDate(1);
const $=s=>document.querySelector(s),iso=d=>`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
const day=s=>new Date(s+'T12:00:00');
async function api(path,method='GET',data){const opts={method,credentials:'same-origin',headers:{'X-CSRF-Token':csrf}};if(data!==undefined){opts.headers['Content-Type']='application/json';opts.body=JSON.stringify(data)}const r=await fetch('/api'+path,opts);const j=await r.json();if(!r.ok)throw Error(j.error||'Fehler');return j}
function msg(t,success=false){const el=$('#error');el.textContent=t||'';el.classList.toggle('positive',!!t&&success)}function show(id){$('#auth').hidden=id!=='auth';$('#app').hidden=id!=='app'}
async function state(){
 let s=await api('/session');csrf=s.csrf;me=s.user;
 // Keep the browser hint and HTML validation in sync with server-side policy.
 const passwordMin=s.password_min_length;
 if(Number.isInteger(passwordMin)&&passwordMin>=8&&passwordMin<=128){
  $('#addUser input[name="password"]').minLength=passwordMin;
  $('#passwordMinHelp').textContent=`(mind. ${passwordMin} Zeichen)`;
 }
 const appName=s.app_name||document.title||'Buchungskalender';
 document.title=appName;$('#appBrand').textContent=appName;
 closeAccountMenu();
 const ready=s.step==='ready';
 $('#who').hidden=!ready;$('#guestLogin').hidden=ready;
 $('#calendarHint').textContent=ready?'Zeitraum durch Ziehen oder zwei Klicks auswählen':'Nur Verfügbarkeit · für Reservationen anmelden';
 $('#calendar').classList.toggle('public-calendar',!ready);
 $('#app').classList.toggle('public-view',!ready);
 if(ready){
  show('app');$('#accountName').textContent=me.display_name||me.username;
  $('#admin').hidden=!me.is_admin;await load();if(me.is_admin)loadUsers();await openReportFromNotification();
 }else if(s.step==='mfa'){
  show('auth');$('#login').hidden=true;$('#mfa').hidden=false;await setup();
 }else{
  show('app');await load();
 }
}
$('#guestLogin').onclick=()=>{show('auth');$('#login').hidden=false;$('#mfa').hidden=true;msg('')};
$('#backCalendar').onclick=()=>{if(!me){show('app');msg('')}else state()};
async function setup(){let r=await api('/mfa/setup').catch(()=>null);if(r){$('#qr').src=r.qr;$('#qr').hidden=false;$('#secret').textContent='Manueller Schlüssel: '+r.secret;$('#mfaInfo').textContent='Scanne den QR-Code mit Google Authenticator und gib den Code ein.'}else{$('#qr').hidden=true;$('#secret').textContent='';$('#mfaInfo').textContent='Code aus deiner Authenticator-App oder Wiederherstellungscode eingeben.'}}
$('#login').onsubmit=async e=>{e.preventDefault();try{let r=await api('/login','POST',Object.fromEntries(new FormData(e.target)));csrf=r.csrf;$('#login').hidden=true;$('#mfa').hidden=false;await setup();msg('')}catch(x){msg(x.message)}};
$('#verify').onsubmit=async e=>{e.preventDefault();try{let r=await api('/mfa/verify','POST',Object.fromEntries(new FormData(e.target)));if(r.recovery_codes?.length){$('#mfa').hidden=true;$('#recovery').hidden=false;$('#codes').textContent=r.recovery_codes.join('\n')}else await state();msg('')}catch(x){msg(x.message)}};
$('#done').onclick=()=>{$('#recovery').hidden=true;state()};
function closeAccountMenu(){const menu=$('#accountMenu');menu.hidden=true;$('#accountToggle').setAttribute('aria-expanded','false')}
$('#accountToggle').onclick=()=>{const menu=$('#accountMenu');menu.hidden=!menu.hidden;$('#accountToggle').setAttribute('aria-expanded',String(!menu.hidden));if(!menu.hidden)$('#logout').focus()};
document.addEventListener('pointerdown',event=>{if(!$('#who').contains(event.target))closeAccountMenu()});
document.addEventListener('keydown',event=>{if(event.key==='Escape'&&!$('#accountMenu').hidden){closeAccountMenu();$('#accountToggle').focus()}});
$('#logout').onclick=async()=>{try{await api('/logout','POST',{});location.reload()}catch(x){msg(x.message)}};

// Annual reports are immutable snapshots created by the background worker.
// On notification tap /?report=YEAR, open the stored report once authenticated.
const reportPanel=$('#annualReport'),reportYearSelect=$('#reportYear');
let reportRequestSeq=0;
const formatSwissNumber=(n,digits=0)=>new Intl.NumberFormat('de-CH',{
 minimumFractionDigits:digits,maximumFractionDigits:digits
}).format(Number(n)||0);
async function loadAnnualReports(preferredYear=null){
 const response=await api('/annual-reports');
 const years=response.years||[];
 const empty=$('#reportEmpty'),area=$('#reportArea');
 if(!years.length){
  empty.hidden=false;empty.textContent='Noch kein Jahresrückblick vorhanden. Der erste Bericht wird am 31. Dezember um 23:59 Uhr (Schweizer Zeit) erstellt.';
  area.hidden=true;return;
 }
 empty.hidden=true;area.hidden=false;
 const oldChoice=Number(reportYearSelect.value);
 reportYearSelect.replaceChildren();
 for(const year of years){
  const option=document.createElement('option');option.value=String(year);option.textContent=String(year);
  reportYearSelect.append(option);
 }
 const wanted=Number(preferredYear);
 reportYearSelect.value=String(years.includes(wanted)?wanted:years.includes(oldChoice)?oldChoice:years[0]);
 await loadAnnualReport(Number(reportYearSelect.value));
}
async function loadAnnualReport(year){
 const seq=++reportRequestSeq;
 const {report,created_at}=await api('/annual-reports/'+year);
 if(seq!==reportRequestSeq)return;
 $('#reportOccupied').textContent=formatSwissNumber(report.occupied_nights);
 $('#reportOccupancy').textContent=`von ${report.days_in_year} Nächten · ${formatSwissNumber(report.occupancy_percent,1)} % belegt`;
 $('#reportAverage').textContent=formatSwissNumber(report.average_stay_nights,1);
 $('#reportStayCount').textContent=`Nächte pro Aufenthalt · ${report.stay_count} Aufenthalte`;
 $('#reportReservations').textContent=`${report.total_reservations_made} erfasste Reservationen`;
 $('#reportCreated').textContent='Bericht erstellt: '+new Intl.DateTimeFormat('de-CH',{
  dateStyle:'medium',timeStyle:'short',timeZone:'Europe/Zurich'
 }).format(new Date(created_at));
 const users=$('#reportUsers');users.replaceChildren();
 const max=Math.max(1,...report.reservations_by_user.map(x=>x.reservations));
 for(const user of report.reservations_by_user){
  const row=document.createElement('div');row.className='report-user';
  const name=document.createElement('span');name.className='report-user-name';
  name.textContent=user.display_name+' ('+user.username+')';
  const track=document.createElement('span');track.className='report-track';
  const bar=document.createElement('span');bar.className='report-track-fill';
  bar.style.width=(100*user.reservations/max)+'%';track.append(bar);
  const count=document.createElement('strong');count.textContent=String(user.reservations);
  row.append(name,track,count);users.append(row);
 }
}
reportYearSelect.onchange=()=>loadAnnualReport(Number(reportYearSelect.value)).catch(x=>msg(x.message));
reportPanel.addEventListener('toggle',()=>{
 if(reportPanel.open)loadAnnualReports().catch(x=>msg('Jahresbericht: '+x.message));
});
async function openReportFromNotification(){
 const target=new URLSearchParams(location.search).get('report');
 if(!target||!/^\d{4}$/.test(target))return;
 reportPanel.open=true;
 try{await loadAnnualReports(Number(target));reportPanel.scrollIntoView({block:'start'})}
 catch(x){msg('Jahresbericht: '+x.message)}
}

const dateFmt=s=>new Intl.DateTimeFormat('de-CH',{day:'2-digit',month:'2-digit',year:'numeric'}).format(day(s));
const addDays=(s,n)=>{let d=day(s);d.setDate(d.getDate()+n);return iso(d)};
const monthNames=['Jan','Feb','Mär','Apr','Mai','Jun','Jul','Aug','Sep','Okt','Nov','Dez'];
const fullMonth=d=>d.toLocaleDateString('de-CH',{month:'long'});
// Keep a pending arrival while browsing months or years. The visible calendar
// includes neighbouring days and at least five weeks (February 2027 would
// otherwise have no March days to drag into).
function calendarWindow(d){
 const year=d.getFullYear(),month=d.getMonth();
 const first=iso(new Date(year,month,1));
 const last=iso(new Date(year,month+1,0));
 const offset=(new Date(year,month,1).getDay()+6)%7;
 const weeks=Math.max(5,Math.ceil((offset+new Date(year,month+1,0).getDate())/7));
 const gridStart=addDays(first,-offset);
 return {first,last,weeks,gridStart,gridEnd:addDays(gridStart,weeks*7)};
}
function changeMonth(n){
 clearEdgeTurn();view.setMonth(view.getMonth()+n);hoverDate=null;msg('');load();
}
$('#prev').onclick=()=>changeMonth(-1);$('#next').onclick=()=>changeMonth(1);
$('#prevYear').onclick=()=>{clearEdgeTurn();view.setFullYear(view.getFullYear()-1);hoverDate=null;msg('');load()};
$('#nextYear').onclick=()=>{clearEdgeTurn();view.setFullYear(view.getFullYear()+1);hoverDate=null;msg('');load()};
// A pending stay can start in a different month. Fetch the visible grid AND
// the part between the arrival and the grid, so client-side overlap checks
// cannot miss a booking at the boundary. The database checks again on save.
async function load(){
 const generation=++loadGeneration;
 calendarLoading=true;
 const {gridStart,gridEnd}=calendarWindow(view);
 const endpoint=me?'/bookings':'/availability';
 const fetchDates=async(a,b)=>{
  const data=await api(`${endpoint}?start=${a}&end=${b}`);
  return me?data.bookings:data.occupied.map(x=>({...x,public:true}));
 };
 try{
  const requests=[fetchDates(gridStart,gridEnd)];
  // Only the last 365 nights can form a valid reservation. An earlier
  // pending start remains visible in the status but cannot be completed.
  const pendingStart=selected.length?selected[0]:(drag?drag.start:null);
  if(me&&pendingStart&&pendingStart<gridStart&&
     (Date.parse(gridStart)-Date.parse(pendingStart))/86400000<=365){
   requests.push(fetchDates(pendingStart,gridStart));
  }
  const chunks=await Promise.all(requests);
  if(generation!==loadGeneration)return;
  // The same booking can appear in both queries at the split point.
  const map=new Map();
  chunks.flat().forEach(b=>map.set(me?String(b.id):`${b.arrival}/${b.departure}`,b));
  items=[...map.values()].sort((a,b)=>a.arrival.localeCompare(b.arrival));
  calendarLoading=false;
  render();
 }catch(error){
  if(generation!==loadGeneration)return;
  calendarLoading=false;items=[];render();msg('Kalender konnte nicht geladen werden: '+error.message);
 }
}
function bookingOn(d){return items.find(b=>b.arrival<=d&&d<b.departure)}
function intersects(a,b){return items.some(x=>a<x.departure&&b>x.arrival)}
function validSelection(a,b){
 const nights=(Date.parse(b)-Date.parse(a))/86400000;
 return a<b&&nights<=365&&!intersects(a,b);
}
// A stay occupies [arrival, departure): the departure day may already be
// occupied by the NEXT guest. During a forward drag, a booked end cell can
// therefore represent checkout rather than another occupied night.
function dragRange(start,last){
 const a=start<last?start:last,tail=start<last?last:start;
 const inclusiveEnd=addDays(tail,1);
 if(validSelection(a,inclusiveEnd))return {a,b:inclusiveEnd,valid:true};
 if(start<last&&bookingOn(last)&&validSelection(start,last))
  return {a:start,b:last,valid:true,checkoutBoundary:true};
 return {a,b:inclusiveEnd,valid:false};
}
function render(){
 const y=view.getFullYear(),m=view.getMonth(),{first,last,weeks,gridStart:start}=calendarWindow(view);
 $('#month').textContent=fullMonth(view);$('#year').textContent=y;
 const nav=$('#months');nav.replaceChildren();
 monthNames.forEach((name,i)=>{
  const btn=document.createElement('button');btn.className=i===m?'active':'month';
  btn.textContent=name;btn.setAttribute('aria-label',new Date(y,i,1).toLocaleDateString('de-CH',{month:'long'}));
  btn.setAttribute('aria-current',i===m?'date':'false');
  btn.onclick=()=>{clearEdgeTurn();view.setMonth(i);hoverDate=null;msg('');load()};nav.append(btn)
 });
 const cal=$('#calendar');cal.replaceChildren();
 const headers=document.createElement('div');headers.className='weekdays';
 ['Mo','Di','Mi','Do','Fr','Sa','So'].forEach(s=>{const el=document.createElement('div');el.className='weekday';el.textContent=s;headers.append(el)});
 cal.append(headers);
 for(let w=0;w<weeks;w++){
  const week=document.createElement('div');week.className='week';
  const weekStart=addDays(start,w*7),weekEnd=addDays(weekStart,7);
  for(let i=0;i<7;i++){
   const d=addDays(weekStart,i),out=d<first||d>last,book=bookingOn(d);
   const el=document.createElement('div');
   el.className='day'+(out?' outside':'')+(book?' blocked':'')+(selected.length===1&&d===selected[0]?' arrival-selected':'')+(selected.length===2&&d>=selected[0]&&d<selected[1]?' selected':'')+(selected.length===2&&d===selected[1]?' departure-selected':'');
   el.dataset.date=d;el.setAttribute('role',me?'button':'gridcell');el.tabIndex=me?0:-1;
   el.setAttribute('aria-label',dateFmt(d)+(book?' '+(me?(book.guest_name||book.booker):'Gebucht'):''));
   const num=document.createElement('span');num.className='number';num.textContent=day(d).getDate();el.append(num);
   el.onkeydown=e=>{if(!me)return;if(e.key==='Enter'||e.key===' '){
    e.preventDefault();
    if(book&&selected.length===1&&d>selected[0]){
     if(validSelection(selected[0],d))pick(d);
     else msg('Der gewählte Zeitraum überschneidet eine bestehende Buchung.');
    }else if(book)openBooking(book);else pick(d)
   }};
   week.append(el);
  }
  // A departure is exclusive: the final night is shown by the regular
  // bar, and the departure DAY by a light, text-free end cap. Draw end caps
  // underneath the booking bars, so a new arrival on the same day wins.
  const colors=['#d9ddd3','#d9dce1','#e3e3d8','#d8e0dd'];
  const checkoutColors=['#edf0e9','#eceef3','#f0f0e9','#edf2f0'];
  items.forEach((b,index)=>{
   if(b.departure<weekStart||b.departure>=weekEnd)return;
   const col=Math.round((day(b.departure)-day(weekStart))/86400000);
   const cap=document.createElement('span');cap.className='checkout-cap'+(col===0?' week-start':'');
   // The -3px offset joins the previous night bar without a gap. On the
   // first day of a week, keep the cap wholly inside the visible week.
   cap.style.left=col===0?'3px':`calc(${col} * 100% / 7 - 3px)`;
   cap.style.width=col===0?'calc(100% / 7 - 6px)':'calc(100% / 7)';
   cap.style.backgroundColor=checkoutColors[index%checkoutColors.length];
   cap.setAttribute('aria-hidden','true');
   week.append(cap);
  });
  // Normal booking bars cover occupied nights only: [arrival, departure).
  items.forEach((b,index)=>{
   const a=b.arrival>weekStart?b.arrival:weekStart,z=b.departure<weekEnd?b.departure:weekEnd;
   if(a>=z)return;
   const col=Math.round((day(a)-day(weekStart))/86400000),span=Math.round((day(z)-day(a))/86400000);
   const bar=document.createElement('button');bar.className='bar';
   bar.style.left=`calc(${col} * 100% / 7 + 3px)`;
   bar.style.width=`calc(${span} * 100% / 7 - 6px)`;
   bar.style.background=colors[index%colors.length];
   if(b.departure>weekStart&&b.departure<weekEnd)bar.classList.add('with-checkout');
   bar.textContent=me?(b.guest_name||b.booker):'Gebucht';
   bar.title=me?`${b.guest_name||b.booker} · ${dateFmt(b.arrival)} – ${dateFmt(b.departure)}`:'Gebucht';
   bar.onclick=e=>{
    e.stopPropagation();if(!me)return;
    // While selecting the departure day, clicking the next booking's first
    // day is checkout, not a request to open that booking's details.
    const clicked=dateAtPoint(e.clientX,e.clientY);
    if(selected.length===1&&clicked&&clicked>selected[0]){
     if(validSelection(selected[0],clicked))pick(clicked);
     else msg('Der gewählte Zeitraum überschneidet eine bestehende Buchung.');
     return;
    }
    openBooking(b)
   };
   week.append(bar)
  });
  cal.append(week);
 }
 const nightCount=selected.length===2?Math.round((day(selected[1])-day(selected[0]))/86400000):0;
 $('#selection').textContent=selected.length===2?
  `${dateFmt(selected[0])} – ${dateFmt(selected[1])} · ${nightCount} ${nightCount===1?'Nacht':'Nächte'}`:
  (selected.length?`Anreise: ${dateFmt(selected[0])} · Abreise wählen (auch im nächsten Monat)`:'Noch kein Zeitraum ausgewählt');
 $('#book').disabled=!me||calendarLoading||selected.length!==2;
 previewSelection();
}

// A touch/drag can continue over a month boundary by holding at the first
// or last visible calendar cell for a moment. Arrow navigation is an easier
// alternative: it also preserves the selected arrival date.
function clearEdgeTurn(){if(edgeTurnTimer!==null){clearTimeout(edgeTurnTimer);edgeTurnTimer=null}}
function scheduleEdgeTurn(pointerId,date,x,y){
 clearEdgeTurn();
 if(!drag||drag.id!==pointerId||calendarLoading)return;
 const window=calendarWindow(view);
 const first=window.gridStart,last=addDays(window.gridEnd,-1);
 const direction=date===last&&date>drag.start?1:date===first&&date<drag.start?-1:0;
 if(!direction)return;
 edgeTurnTimer=setTimeout(()=>{
  edgeTurnTimer=null;
  if(!drag||drag.id!==pointerId||calendarLoading||drag.last!==date)return;
  drag.awaitFreshMovement=true;drag.turnX=x;drag.turnY=y;
  drag.moved=false; // release immediately: keep the arrival and use a second tap
  view.setMonth(view.getMonth()+direction);
  hoverDate=null;
  load();
 },700);
}

// Pointer capture on the calendar (not a single day) keeps the selection
// functional across weeks and on touch devices.
function dateAtPoint(x,y){
 const cal=$('#calendar'),hit=document.elementFromPoint(x,y);
 if(!hit||!cal.contains(hit))return null;
 const cell=hit.closest('.day');if(cell)return cell.dataset.date;
 const week=hit.closest('.week');if(!week)return null;
 // The overlay booking bar may be the pointer target; resolve its day by x.
 const rect=week.getBoundingClientRect();
 const col=Math.max(0,Math.min(6,Math.floor((x-rect.left)/rect.width*7)));
 return week.querySelectorAll('.day')[col]?.dataset.date||null;
}
// Show the tentative stay immediately while dragging and after the first click
// while the mouse hovers over a possible checkout day.
// Checkout is exclusive and gets a separate marker, even if the next stay
// begins on that same day.
function previewSelection(){
 let range=null;
 if(drag){
  range=dragRange(drag.start,drag.last);
 }else if(selected.length===1&&hoverDate&&hoverDate>selected[0]){
  // In two-click mode, the hovered date is the (exclusive) checkout date.
  range={a:selected[0],b:hoverDate,valid:validSelection(selected[0],hoverDate)};
 }
 document.querySelectorAll('#calendar .day').forEach(el=>{
  const date=el.dataset.date;
  const inRange=!!range&&date>=range.a&&date<range.b;
  el.classList.toggle('drag-preview',inRange);
  el.classList.toggle('drag-invalid',inRange&&!range.valid);
  el.classList.toggle('checkout-preview',!!range&&range.valid&&date===range.b);
 });
 if(range){
  const nights=Math.round((day(range.b)-day(range.a))/86400000);
  $('#selection').textContent=range.valid
   ?`Vorschau: ${dateFmt(range.a)} – ${dateFmt(range.b)} · ${nights} ${nights===1?'Nacht':'Nächte'}`
   :'Vorschau: Dieser Zeitraum überschneidet eine bestehende Buchung.';
 }
}
const calendar=$('#calendar');
calendar.addEventListener('pointerdown',e=>{
 if(!me||calendarLoading)return;
 if(e.pointerType==='mouse'&&e.button!==0)return;
 if(e.target.closest('.bar'))return; // A booking bar opens its details.
 const cell=e.target.closest('.day');if(!cell)return;
 const date=cell.dataset.date,booking=bookingOn(date);
 if(booking){
  // Existing guests may arrive on our selected departure day.
  if(selected.length===1&&date>selected[0]){
   if(validSelection(selected[0],date))pick(date);
   else msg('Der gewählte Zeitraum überschneidet eine bestehende Buchung.');
   e.preventDefault();return;
  }
  openBooking(booking);return;
 }
 drag={id:e.pointerId,start:date,last:date,moved:false,awaitFreshMovement:false};
 hoverDate=null;
 calendar.setPointerCapture(e.pointerId);
 previewSelection();
 scheduleEdgeTurn(e.pointerId,date,e.clientX,e.clientY);
 e.preventDefault();
});
calendar.addEventListener('pointermove',e=>{
 if(!me||calendarLoading)return;
 const date=dateAtPoint(e.clientX,e.clientY);
 if(drag){
  if(drag.id!==e.pointerId)return;
  // After automatically switching months, ignore the unchanged finger
  // position: it now points to a completely different calendar date.
  if(drag.awaitFreshMovement){
   if(Math.hypot(e.clientX-drag.turnX,e.clientY-drag.turnY)<18)return;
   drag.awaitFreshMovement=false;
  }
  if(!date){clearEdgeTurn();return}
  if(date!==drag.start)drag.moved=true;
  if(date!==drag.last){drag.last=date;previewSelection()}
  scheduleEdgeTurn(e.pointerId,date,e.clientX,e.clientY);
  return;
 }
 // No mouse button necessary: once an arrival is chosen, show the range
 // that a click on the currently hovered day would reserve.
 if(e.pointerType==='mouse'&&selected.length===1&&date!==hoverDate){
  hoverDate=date;previewSelection();
 }
});
calendar.addEventListener('pointerleave',()=>{
 if(drag||hoverDate===null)return;
 hoverDate=null;previewSelection();
 const start=selected.length===1;
 if(start)$('#selection').textContent=`Anreise: ${dateFmt(selected[0])} · Abreise wählen (auch im nächsten Monat)`;
});
calendar.addEventListener('pointerup',e=>{
 if(!drag||drag.id!==e.pointerId)return;
 const current=drag;
 clearEdgeTurn();
 const pointed=current.awaitFreshMovement?null:dateAtPoint(e.clientX,e.clientY);
 if(pointed){current.last=pointed;if(pointed!==current.start)current.moved=true}
 drag=null;hoverDate=null;
 if(calendar.hasPointerCapture(e.pointerId))calendar.releasePointerCapture(e.pointerId);
 if(!current.moved){pick(current.start);return}
 const range=dragRange(current.start,current.last);
 if(range.valid){selected=[range.a,range.b];msg('')}
 else msg('Der gewählte Zeitraum überschneidet eine bestehende Buchung.');
 render();
});
calendar.addEventListener('pointercancel',e=>{
 if(drag?.id!==e.pointerId)return;
 clearEdgeTurn();drag=null;hoverDate=null;render();
});
function pick(d){
 hoverDate=null;
 if(selected.length===1){
  const a=selected[0];
  if(d>a&&validSelection(a,d)){
   // d is the DEPARTURE (exclusive), so it may be booked for another guest.
   selected=[a,d];msg('');render();return;
  }
  if(bookingOn(d))return;
  if(d<=a){selected=[d];msg('');render();return}
  msg('Der gewählte Zeitraum überschneidet eine bestehende Buchung.');return;
 }
 if(bookingOn(d))return;
 selected=[d];msg('');render();
}
$('#book').onclick=async()=>{if(!me||calendarLoading||selected.length!==2)return;let guest=$('#guest').value.trim();if(!guest){msg('Bitte Gastnamen eingeben.');$('#guest').focus();return}try{await api('/bookings','POST',{arrival:selected[0],departure:selected[1],guest_name:guest,cleaning:$('#cleaning').checked});selected=[];$('#guest').value='';$('#cleaning').checked=false;msg('Reservierung gespeichert',true);await load()}catch(x){msg(x.message)}};
function openBooking(b){if(!me||b.public)return;activeBooking=b;$('#detailGuest').textContent=b.guest_name||b.booker;$('#detailArrival').textContent=dateFmt(b.arrival);$('#detailDeparture').textContent=dateFmt(b.departure);$('#detailCreated').textContent=new Intl.DateTimeFormat('de-CH',{dateStyle:'medium',timeStyle:'short',timeZone:'Europe/Zurich'}).format(new Date(b.created_at));$('#detailBy').textContent=b.created_by;$('#detailCleaning').checked=!!b.cleaning;let canEdit=me.id===b.user_id;
 $('#detailCleaningEdit').hidden=!canEdit;
 $('#detailCleaningRead').hidden=canEdit;
 $('#detailCleaningText').textContent=b.cleaning?'Ja':'Nein';
 $('#detailCleaning').disabled=!canEdit;
 $('#saveCleaning').hidden=!canEdit;
 $('#cancelBooking').hidden=!(canEdit||me.is_admin);$('#bookingDialog').showModal()}
$('#closeDialog').onclick=()=>$('#bookingDialog').close();
$('#saveCleaning').onclick=async()=>{if(!activeBooking)return;try{await api('/bookings/'+activeBooking.id,'PATCH',{cleaning:$('#detailCleaning').checked});$('#bookingDialog').close();msg('Reinigung gespeichert',true);await load()}catch(x){msg(x.message)}};
$('#cancelBooking').onclick=async()=>{if(!activeBooking||!confirm(`Buchung von ${activeBooking.guest_name||activeBooking.booker} wirklich stornieren?`))return;try{await api('/bookings/'+activeBooking.id,'DELETE');$('#bookingDialog').close();msg('Buchung storniert',true);await load()}catch(x){msg(x.message)}};
$('#addUser').onsubmit=async e=>{e.preventDefault();try{await api('/users','POST',Object.fromEntries(new FormData(e.target)));e.target.reset();await loadUsers();msg('Benutzer angelegt',true)}catch(x){msg(x.message)}};
async function loadUsers(){
 const users=(await api('/users')).users,container=$('#users');container.replaceChildren();
 const passwordMin=Number($('#addUser input[name="password"]').minLength)||14;
 for(const account of users){
  const entry=document.createElement('div');entry.className='user-entry';
  const header=document.createElement('div');header.className='user-entry-header';
  const identity=document.createElement('div');identity.className='user-entry-name';
  const title=document.createElement('strong');title.textContent=account.display_name;
  const subtitle=document.createElement('small');
  subtitle.textContent=`${account.username}${account.is_admin?' · Admin':''}${account.active?'':' · Gesperrt'}`;
  identity.append(title,subtitle);header.append(identity);
  const actions=document.createElement('div');actions.className='user-entry-actions';
  if(account.active){
   const reset=document.createElement('details');reset.className='user-password-reset';
   const summary=document.createElement('summary');summary.textContent='Passwort ändern';
   const form=document.createElement('form');form.className='user-password-form';
   const label=document.createElement('label');label.textContent=`Neues Passwort (mind. ${passwordMin} Zeichen)`;
   const field=document.createElement('input');field.type='password';field.autocomplete='new-password';field.required=true;field.minLength=passwordMin;field.maxLength=1024;
   label.append(field);
   const save=document.createElement('button');save.type='submit';save.textContent='Passwort speichern';
   form.append(label,save);reset.append(summary,form);
   form.onsubmit=async e=>{
    e.preventDefault();if(!form.reportValidity())return;
    save.disabled=true;
    try{
     const result=await api('/users/'+account.id+'/password','POST',{password:field.value});
     field.value='';reset.open=false;
     if(result.logout){location.reload();return}
     msg('Passwort für '+account.username+' geändert. Bisherige Anmeldungen wurden beendet.',true);
    }catch(error){msg(error.message)}finally{save.disabled=false}
   };
   actions.append(reset);
  }
  if(account.active&&account.id!==me.id){
   const disable=document.createElement('button');disable.type='button';disable.className='secondary';disable.textContent='Sperren';
   disable.onclick=async()=>{
    if(!confirm(`Benutzer ${account.username} sperren?`))return;
    try{await api('/users/'+account.id+'/disable','POST',{});await loadUsers();msg('Benutzer gesperrt',true)}catch(error){msg(error.message)}
   };
   actions.append(disable);
  }
  if(account.id!==me.id){
   const remove=document.createElement('button');remove.type='button';remove.className='danger';remove.textContent='Löschen';
   remove.onclick=async()=>{
    const answer=prompt(`Benutzer ${account.username} wirklich löschen?\nBuchungen bleiben erhalten, das Konto wird ggf. anonymisiert.\nZur Bestätigung den Benutzernamen eingeben:`);
    if(answer!==account.username)return;
    remove.disabled=true;
    try{
     const result=await api('/users/'+account.id,'DELETE');
     await loadUsers();msg(result.preserved_bookings?'Benutzer entfernt; zugehörige Buchungen bleiben erhalten.':'Benutzer vollständig gelöscht.',true);
    }catch(error){msg(error.message)}finally{remove.disabled=false}
   };
   actions.append(remove);
  }
  header.append(actions);entry.append(header);container.append(entry);
 }
} 
function base64bytes(s){let p='='.repeat((4-s.length%4)%4);let b=atob((s+p).replace(/-/g,'+').replace(/_/g,'/'));return Uint8Array.from(b,c=>c.charCodeAt(0))}
$('#push').onclick=async()=>{try{if(!('serviceWorker'in navigator)||!('PushManager'in window))throw Error('Push wird auf diesem Gerät nicht unterstützt');let key=(await api('/push/key')).publicKey;if(!key)throw Error('VAPID-Schlüssel noch nicht eingerichtet');let permission=await Notification.requestPermission();if(permission!=='granted')throw Error('Benachrichtigungen nicht erlaubt');let reg=await navigator.serviceWorker.ready;let sub=await reg.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:base64bytes(key)});await api('/push/subscribe','POST',sub.toJSON());msg('Push aktiviert',true)}catch(x){msg(x.message)}};
$('#unpush').onclick=async()=>{try{let reg=await navigator.serviceWorker.ready,sub=await reg.pushManager.getSubscription();if(sub){await api('/push/unsubscribe','POST',{endpoint:sub.endpoint});await sub.unsubscribe()}msg('Push deaktiviert',true)}catch(x){msg(x.message)}};
if('serviceWorker'in navigator)navigator.serviceWorker.register('/sw.js?v=3.15.0').catch(console.error);
state().catch(e=>msg('Serverfehler: '+e.message));
