"use strict";
(() => {
  const $=id=>document.getElementById(id);
  const keys=["breakfast","lunch","evening_snacks","dinner"], names=["Breakfast","Lunch","Evening snacks","Dinner"];
  const views=["overview","analytics","operations","planning","reports","settings"];
  const nf=new Intl.NumberFormat("en-IN");
  const istDate = d => {const parts=new Intl.DateTimeFormat("en-GB",{timeZone:"Asia/Kolkata",year:"numeric",month:"2-digit",day:"2-digit"}).formatToParts(d);return ["year","month","day"].map(k=>parts.find(p=>p.type===k).value).join("-")};
  const dateTime=d=>new Intl.DateTimeFormat("en-IN",{timeZone:"Asia/Kolkata",dateStyle:"medium",timeStyle:"short"}).format(new Date(d));
  const format=n=>n===null||n===undefined?"—":typeof n==="number"?nf.format(n):String(n);
  const total=o=>o===null||o===undefined?null:keys.reduce((s,k)=>s+o[k],0);
  const day=$("day"), scope=$("scope"), period=$("period");
  let snapshot=null, sequence=0, controller=null, current="overview", forecastSequence=0, timer=null;
  function element(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
  function add(root,tag,text,cls){const n=element(tag,text,cls);root.append(n);return n}
  function empty(root,text){root.replaceChildren(element("p",text,"empty"))}
  function table(root, headers, rows, numeric=[]){
    root.replaceChildren();
    if(!rows.length){empty(root,"No records for this selection.");return}
    const wrap=add(root,"div",undefined,"table-wrap");wrap.tabIndex=0;wrap.setAttribute("aria-label","Scrollable data table");
    const t=add(wrap,"table"),head=add(add(t,"thead"),"tr");
    headers.forEach((h,i)=>{const cell=add(head,"th",h,numeric.includes(i)?"num":"");cell.scope="col"});
    const body=add(t,"tbody");
    rows.forEach(r=>{const tr=add(body,"tr");r.forEach((v,i)=>add(tr,"td",v===null||v===undefined?"—":String(v),numeric.includes(i)?"num":""))});
  }
  function setTheme(dark){document.documentElement.dataset.theme=dark?"dark":"light";$("theme").textContent=dark?"Light mode":"Dark mode";$("theme").setAttribute("aria-pressed",String(dark));try{localStorage.setItem("dining.theme",dark?"dark":"light")}catch{}}
  try{setTheme((localStorage.getItem("dining.theme")|| (matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"))==="dark")}catch{setTheme(false)}
  $("theme").onclick=()=>setTheme(document.documentElement.dataset.theme!=="dark");
  function view(name){
    if(!views.includes(name))name="overview";
    current=name;views.forEach(v=>$(v).hidden=v!==name);
    document.querySelectorAll("[data-view]").forEach(b=>{if(b.dataset.view===name)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current")});
    $("page-title").textContent=name[0].toUpperCase()+name.slice(1);
    if(location.hash!=="#"+name)history.replaceState(null,"","#"+name);
    if(name==="planning"&&snapshot)loadForecast();
  }
  document.querySelectorAll("[data-view]").forEach(b=>b.onclick=()=>view(b.dataset.view));
  document.querySelectorAll("[data-go]").forEach(b=>b.onclick=()=>view(b.dataset.go));
  window.addEventListener("hashchange",()=>view(location.hash.slice(1)));
  view(location.hash.slice(1));
  function params(){return new URLSearchParams({day:day.value,showroom:scope.value,days:period.value})}
  async function api(path,options={}){
    const res=await fetch(path,{cache:"no-store",...options});
    if(res.status===401){location.assign("/login");throw Error("Session expired")}
    if(!res.ok)throw Error("Request failed ("+res.status+")");
    return res.json();
  }
  function metric(root,label,value,detail){const card=add(root,"article",undefined,"metric");add(card,"div",label,"label");add(card,"strong",format(value));add(card,"small",detail)}
  function coverage(a){return a.covered+" / "+a.locations+" locations with data"}
  function track(root,value,scale,cls){const bar=add(root,"div",undefined,"track");const fill=add(bar,"span",undefined,cls);fill.style.width=(value===null||value===undefined?0:100*value/Math.max(1,scale))+"%";bar.setAttribute("aria-hidden","true")}
  function locationName(code){return snapshot?.registry.find(r=>r.code===code)?.name||code||"All locations"}
  function food(root,items){
    if(!Array.isArray(items)||!items.length){add(root,"p","No published items","muted");return}
    const ul=add(root,"ul");
    for(const item of items){const name=typeof item==="string"?item:item?.name;if(!name)continue;const li=add(ul,"li",name+(item?.special?" · Special":"")+(item?.nonveg===true?" · Non-veg":item?.nonveg===false?" · Veg":""));if(item?.allergen)add(li,"small"," · Allergens: "+item.allergen,"muted")}
  }
  function render(s){
    const previous=scope.value;scope.replaceChildren(new Option("All locations","*"),...s.registry.map(r=>new Option(r.name+" · "+r.code+(r.active?"":" (inactive)"),r.code)));scope.value=previous;
    $("stamp").textContent="Data snapshot "+dateTime(s.as_of)+" IST";
    const warnings=[];
    if(s.attendance.stale)warnings.push("HRONE attendance unavailable or stale. No unverified attendance is counted.");
    else if(s.attendance.covered<s.attendance.locations)warnings.push("Attendance is incomplete for this selection.");
    if(s.requested.covered<s.requested.locations||s.consumed.covered<s.consumed.locations)warnings.push("Meal totals include only locations with attributed records; missing locations are not zero.");
    if(s.unassigned&&(s.unassigned.request_records||s.unassigned.consumption_records))warnings.push("Excluded unassigned records: "+format(s.unassigned.request_records)+" requests, "+format(s.unassigned.consumption_records)+" consumption.");
    if(s.attendance.unmapped?.length)warnings.push("Unmapped attendance: "+format(s.attendance.unmapped.reduce((n,x)=>n+x.count,0))+" employees excluded.");
    $("coverage").hidden=!warnings.length;$("coverage").textContent=warnings.join(" ");
    const metrics=$("metrics");metrics.replaceChildren();
    metric(metrics,"Recorded attendance",s.attendance.total,(s.attendance.stale?"Unavailable / stale":coverage(s.attendance))+(s.attendance.received_at?" · "+dateTime(s.attendance.received_at)+" IST":""));
    metric(metrics,"Meal requests",s.requested.total,coverage(s.requested));metric(metrics,"Meals consumed",s.consumed.total,coverage(s.consumed));
    const complete=s.requested.locations>0&&s.requested.covered===s.requested.locations&&s.consumed.covered===s.consumed.locations;
    metric(metrics,"Consumption / requests",complete&&s.requested.total>0?Math.round(100*s.consumed.total/s.requested.total)+"%":null,complete?"Recorded meal-event ratio":"Complete location coverage required");
    const cards=$("meal-cards");cards.replaceChildren();
    const max=Math.max(1,...keys.flatMap(k=>[s.requested.meals?.[k]||0,s.consumed.meals?.[k]||0]));
    keys.forEach((k,i)=>{const card=add(cards,"article",undefined,"meal");add(card,"h3",names[i]);for(const [type,label] of [["requested","Requested"],["consumed","Consumed"]]){const row=add(card,"div",undefined,"line");add(row,"span",label);add(row,"strong",format(s[type].meals?.[k]),"number");track(card,s[type].meals?.[k],max,type)}});
    table($("locations"),["Location","Attendance","Requests","Consumed"],s.locations.map(r=>[r.name+" · "+r.code+(r.active?"":" (inactive)"),format(r.attendance),format(total(r.requested)),format(total(r.consumed))]),[1,2,3]);
    const chart=$("trend-chart");chart.replaceChildren();const grid=add(chart,"div",undefined,"chart");
    const scale=Math.max(1,...s.trends.flatMap(r=>[r.requested.total||0,r.consumed.total||0]));
    s.trends.forEach(r=>{const row=add(grid,"div",undefined,"chart-row");add(row,"span",r.date.slice(5));const bars=add(row,"div");track(bars,r.requested.total,scale,"requested");track(bars,r.consumed.total,scale,"consumed");add(row,"span",format(r.requested.total)+" / "+format(r.consumed.total),"amount")});
    table($("trend-table"),["Date","Requested","Consumed","Request coverage","Consumption coverage"],s.trends.map(r=>[r.date,format(r.requested.total),format(r.consumed.total),r.requested.covered+"/"+r.requested.locations,r.consumed.covered+"/"+r.consumed.locations]),[1,2,3,4]);
    const activity=$("activity");activity.replaceChildren();
    if(!s.activity.length)empty(activity,"No recorded activity for this selection.");
    else {const list=add(activity,"ol",undefined,"event-list");s.activity.forEach(e=>{const li=add(list,"li");const time=add(li,"time",new Intl.DateTimeFormat("en-IN",{timeZone:"Asia/Kolkata",hour:"2-digit",minute:"2-digit",hour12:false}).format(new Date(e.time)));time.dateTime=e.time;const desc=add(li,"div");add(desc,"strong",e.kind);add(desc,"small",e.meals.map(m=>names[keys.indexOf(m)]||m).join(", ")||"Counter maintenance");add(li,"span",locationName(e.showroom))})}
    table($("kiosk-table"),["Location","Paired","Awaiting pairing","Revoked"],s.kiosks.map(r=>[locationName(r.showroom),r.paired,r.awaiting_pairing,r.revoked]),[1,2,3]);
    const menus=$("vendor-menus");menus.replaceChildren();
    if(!s.vendor_foundation)empty(menus,"Vendor assignment schema is not enabled on this installation. The legacy shared menu is shown separately.");
    else if(!s.vendor_menus.length)empty(menus,"No active vendor assignments for the selected date and location.");
    else {const grid=add(menus,"div",undefined,"menu-grid");s.vendor_menus.forEach(m=>{const card=add(grid,"article",undefined,"menu-card");add(card,"h3",locationName(m.showroom)+" · "+(names[keys.indexOf(m.meal)]||m.meal));add(card,"p",m.vendor,"muted");food(card,m.items)})}
    const legacy=$("legacy-menu");legacy.replaceChildren();
    if(!s.legacy_menu)empty(legacy,"No shared menu published for this date.");
    else keys.forEach((key,i)=>{const card=add(legacy,"article",undefined,"menu-card");add(card,"h3",names[i]);food(card,s.legacy_menu[key])});
    table($("report"),["Location","Attendance","Meal","Requested","Consumed"],s.locations.flatMap(r=>keys.map((k,i)=>[r.name+" · "+r.code,format(r.attendance),names[i],format(r.requested?.[k]),format(r.consumed?.[k])])),[1,3,4]);
    $("export").disabled=false;
    if(current==="planning")loadForecast();
  }
  async function loadForecast(){
    const n=++forecastSequence,root=$("forecast"),selectedScope=scope.value;
    if(selectedScope!=="*"){empty(root,"The existing forecast is company-wide only. Select All locations to view it.");return}
    empty(root,"Loading tomorrow's company-wide forecast…");
    try{const data=await api("/api/forecast");if(n!==forecastSequence||scope.value!==selectedScope)return;root.replaceChildren();
      add(root,"p","Target "+data.target_date+" · "+data.sample_days+" observed days · all recorded requests including unassigned. Advisory, not a confirmed order.","muted");
      table(root,["Meal","Estimate","Adjusted estimate"],keys.map((k,i)=>[names[i],format(data.meals?.[k]?.estimate),format(data.meals?.[k]?.adjusted_estimate)]),[1,2]);
    }catch{if(n===forecastSequence)empty(root,"Forecast unavailable.")}
  }
  function clearData(){
    snapshot=null;forecastSequence++;$("export").disabled=true;$("stamp").textContent="";$("coverage").hidden=true;
    for(const id of ["metrics","meal-cards","locations","trend-chart","trend-table","activity","kiosk-table","vendor-menus","legacy-menu","forecast","report"])empty($(id),"Waiting for data…");
  }
  async function refresh(reset=false){
    if(!day.value||!day.validity.valid){sequence++;controller?.abort();clearData();$("status").textContent="Select a valid reporting date";$("refresh").disabled=false;return;}
    const revision=++sequence;controller?.abort();controller=new AbortController();
    if(reset)clearData();$("error").hidden=true;$("status").textContent="Refreshing…";
    $("refresh").disabled=true;
    try{
      const s=await api("/api/admin/dashboard?"+params(),{signal:controller.signal});
      if(revision!==sequence)return;
      if(s.date!==day.value||s.showroom!==scope.value||s.period!==Number(period.value))throw Error("Response scope mismatch");
      snapshot=s;render(s);$("status").textContent="Updated · "+(scope.value==="*"?"All locations":locationName(scope.value));
    }catch(e){if(revision!==sequence||e.name==="AbortError")return;clearData();$("error").hidden=false;$("error").textContent="Dashboard data could not be loaded. Please retry. "+e.message;$("status").textContent="Unavailable"}
    finally{if(revision===sequence)$("refresh").disabled=false}
  }
  day.value=istDate(new Date());day.max=istDate(new Date(Date.now()+86400000));
  for(const control of [day,scope,period])control.addEventListener("change",()=>refresh(true));
  $("today").onclick=()=>{day.value=istDate(new Date());refresh(true)};
  $("refresh").onclick=()=>refresh();
  $("export").onclick=async()=>{
    if(!snapshot)return;
    const query=params().toString(),button=$("export");button.disabled=true;
    try{const r=await fetch("/api/admin/dashboard.xlsx?"+query,{cache:"no-store"});if(r.status===401){location.assign("/login");return}if(!r.ok)throw Error("Export failed ("+r.status+")");const blob=await r.blob();const url=URL.createObjectURL(blob);const a=element("a");a.href=url;a.download="dining-"+new URLSearchParams(query).get("day")+".xlsx";document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000)}
    catch(e){$("error").hidden=false;$("error").textContent=e.message}finally{button.disabled=!snapshot}
  };
  $("logout").onclick=async()=>{if(!confirm("Sign out of Dining?"))return;try{await api("/api/auth/logout",{method:"POST"});location.assign("/login")}catch(e){$("error").hidden=false;$("error").textContent=e.message}};
  refresh(true);timer=setInterval(()=>{if(!document.hidden&&day.value===istDate(new Date())&&!$("refresh").disabled)refresh()},15000);
  window.addEventListener("pagehide",()=>{clearInterval(timer);controller?.abort()});
})();
