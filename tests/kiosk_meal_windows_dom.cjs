// DOM-state regression using the exact inline kiosk functions, without a browser.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('website/kiosk.html','utf8');
const part=(start,end)=>source.slice(source.indexOf(start),source.indexOf(end,source.indexOf(start)));
const sandbox={console,Date,performance:{now:()=>0}};
const prefix=`
const fields=['breakfast','lunch','evening_snacks','dinner'];
function el(){const attrs={},children={};return {hidden:false,disabled:false,dataset:{},textContent:'',classList:{toggle(){}},getAttribute:k=>attrs[k],setAttribute:(k,v)=>attrs[k]=v,querySelector:k=>k==='.service-mode'?null:(children[k]??=el()),append(){}}}
const buttons=fields.map(el),consumptionButtons=fields.map(el),commit=el(),consumptionPanel=el(),consumptionDate=el(),requirementsDate=el(),consumptionConfirm=el(),requestGrid=el(),requestPanel=el(),requirementsTitle=el(),lanes=el(),status=el();
const document={createElement:el},tr=s=>s;let collection=null,pending=null,busy=false,consumptionChoice=null;
`;
const checks=`
function at(time,expectedConsumption,expectedRequests){
 const advance=time>='16:30';
 collection={today:'2026-12-30',tomorrow:'2026-12-31',date:advance?'2026-12-31':'2026-12-30',advance,cutoff:'16:30',server_time:'2026-12-30T'+time+':00+05:30',clockReceived:0,meal_cutoffs:{breakfast:'07:00',lunch:'11:00',evening_snacks:'15:00',dinner:'19:00'},consumption_cutoffs:{breakfast:'10:30',lunch:'15:30',evening_snacks:'18:00',dinner:'22:30'}};
 draw();
 const visible=arr=>arr.map((b,i)=>b.hidden?null:fields[i]).filter(Boolean);
 if(JSON.stringify(visible(consumptionButtons))!==JSON.stringify(expectedConsumption)||JSON.stringify(visible(buttons))!==JSON.stringify(expectedRequests)) throw Error('Visibility mismatch at '+time);
 if(consumptionPanel.hidden!==!expectedConsumption.length)throw Error('Consumption lane mismatch');
}
at('06:59',[],fields);
at('07:00',['breakfast'],fields.slice(1));
consumptionChoice='breakfast';draw();if(consumptionConfirm.disabled)throw Error('Eligible selection disabled');
at('10:30',[],fields.slice(1));if(consumptionChoice!==null||!consumptionConfirm.disabled)throw Error('Expired choice retained');
at('11:00',['lunch'],fields.slice(2));at('15:00',['lunch','evening_snacks'],['dinner']);at('15:30',['evening_snacks'],['dinner']);
at('16:30',['evening_snacks'],fields);at('18:00',[],fields);at('19:00',['dinner'],fields);at('22:30',[],fields);
pending={meal:'dinner',service_date:'2026-12-30'};draw();if(commit.disabled||commit.hidden)throw Error('Pending receipt must remain retryable after expiry');
pending=null;collection=null;draw();if(!commit.disabled||!consumptionPanel.hidden)throw Error('Offline new consumption enabled');
console.log('Kiosk DOM-state: cutoff boundaries, selection invalidation, independent tomorrow lane and pending recovery passed');
`;
vm.runInNewContext(prefix+part('function serverNow()','commit.onclick=async()=>')+part('function canConsume(k)','consumptionConfirm.onclick=')+part('const originalDraw=draw;','\nlet checking=false;')+checks,sandbox);
