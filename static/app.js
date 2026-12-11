'use strict';
const $ = id => document.getElementById(id);
const paths = {
  grid:'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
  list:'M4 7h16m0 0-4-4m4 4-4 4M20 17H4m0 0 4 4m-4-4 4-4',
  chart:'M4 19V9m6 10V4m6 15v-7m5 7H2',
  download:'M12 3v12m-5-5 5 5 5-5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4',
  calendar:'M5 5h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2M7 3v4m10-4v4M3 10h18',
  left:'m15 6-6 6 6 6',right:'m9 6 6 6-6 6',plus:'M5 12h14M12 5v14',close:'m6 6 12 12M18 6 6 18',
  down:'M18 6 6 18M6 7v11h11',up:'M6 18 18 6M7 6h11v11',
  wallet:'M19 8V4a1 1 0 0 0-1-1L5 6a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V9a1 1 0 0 0-1-1H4m17 4h-5a2 2 0 0 0 0 4h5',
  search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6',
  trash:'M3 6h18M9 6V3h6v3m4 0-1 15H6L5 6m5 4v7m4-7v7',
  edit:'m16 4 4 4M4 20l5-1L21 7a2 2 0 0 0 0-3l-1-1a2 2 0 0 0-3 0L5 15z',
  food:'M3 3v5a3 3 0 0 0 6 0V3M6 3v18M19 3v18M19 3q-6 4-5 11h5',
  shopping:'M5 7h14l2 14H3L5 7Zm4 2V6a3 3 0 0 1 6 0v3',
  home:'m3 11 9-8 9 8m-16-1v11h5v-7h4v7h5V10',
  transport:'M4 10 6 5h12l2 5M3 18v-6l1-2h16l1 2v6H3Zm2 0v2m14-2v2M6 14h2m8 0h2',
  health:'M20 5a5 5 0 0 0-8 1 5 5 0 0 0-8 7l8 8 8-8a6 6 0 0 0 0-8M5 12h4l2-3 2 6 2-3h4',
  fun:'M3 6h18v4a2 2 0 1 0 0 4v4H3v-4a2 2 0 1 0 0-4V6Zm12 0v2m0 3v2m0 3v2',
  other:'M5 12h1m5.5 0h1M18 12h1',
  salary:'M3 7h18v13H3zM9 7V4h6v3M3 12q9 3 18 0m-9 0v3',
  bonus:'M3 9h18v4H3zM5 13v8h14v-8M12 9v12M12 9Q3 9 5 4q3-4 7 5Zm0 0q9 0 7-5-3-4-7 5Z',
};
function icon(key) {
  return `<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[key]}"/></svg>`;
}
document.querySelectorAll('[data-icon]').forEach(el=>el.insertAdjacentHTML('afterbegin',icon(el.dataset.icon)));
const categories = {
  food:['Ăn uống','#0a9879'], shopping:['Mua sắm','#f4aa50'], transport:['Di chuyển','#7996ee'],
  home:['Nhà ở','#9c83df'], fun:['Giải trí','#f47f72'], health:['Sức khỏe','#45b7c3'], other:['Khác','#97a8b7'],
  salary:['Lương','#0a9879'], bonus:['Thưởng','#0a9879'], other_income:['Thu khác','#0a9879'],
};
const names = {overview:'Tổng quan',transactions:'Giao dịch',reports:'Báo cáo'};
const number = n => n.toLocaleString('vi-VN');
const money = n => number(n) + ' ₫';
const dateText = date => date.split('-').reverse().join('/');
const escapeHTML = s => s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;');
const normalized = s => s.toLowerCase().normalize('NFD').replace(/\p{M}/gu,'').replaceAll('đ','d');
const sum = rows => rows.reduce((n,row)=>n+row.amount,0);
const byKind = (rows,kind) => rows.filter(row=>row.kind===kind);
const incomeCat = key => ['salary','bonus','other_income'].includes(key);
const pad = n => String(n).padStart(2,'0');
const monthLabel = m => 'Tháng '+Number(m.slice(-2))+' / '+m.slice(0,4);
function offset(m,step) {
  const [year,month] = m.split('-').map(Number);
  return new Date(Date.UTC(year, month-1+step, 1)).toISOString().slice(0,7);
}
let all = [], today, month, year, view, editing, busy=false, page=0, toastTimer;
let budgetView = 0, budgetEditing, budgetBusy = false;
const monthRows = m => all.filter(t=>t.date.startsWith(m));
const totals = rows => [sum(byKind(rows,'income')), sum(byKind(rows,'expense'))];
function splitExpenses(rows) {
  const expenses = byKind(rows,'expense');
  return Object.keys(categories).filter(k=>!incomeCat(k))
    .map(k=>[k, sum(expenses.filter(t=>t.category===k))])
    .filter(([,n])=>n).sort((a,b)=>b[1]-a[1]);
}
function notify(msg) {
  clearTimeout(toastTimer);
  $('toast').textContent = msg;
  $('toast').hidden = false;
  toastTimer = setTimeout(()=>$('toast').hidden=true,3000);
}
async function requestJSON(url, method='GET', data) {
  const options = {method, cache:'no-store'};
  if(data) {
    options.headers = {'Content-Type':'application/json'};
    options.body = JSON.stringify(data);
  }
  const response = await fetch(url,options);
  const body = await response.json();
  if(!response.ok) throw new Error(body.error||'Không thể cập nhật. Hãy thử lại.');
  return body;
}
const api = (path='', method='GET', data) => requestJSON('/api/transactions'+path, method, data);

function showBudgets(budgets, selectedMonth) {
  const rows = budgets.map(budget => {
    const row = document.createElement('tr');
    const name = document.createElement('th');
    const category = categories[budget.category][0];
    name.scope = 'row';
    name.textContent = category;
    row.append(name);
    row.insertCell().textContent = money(budget.spent);
    row.insertCell().textContent = budget.limit === null ? 'Chưa đặt' : money(budget.limit);
    const status = row.insertCell();
    if (budget.limit !== null && budget.spent > budget.limit) {
      status.textContent = 'Vượt ' + money(budget.spent - budget.limit);
      status.className = 'budget-warning';
    } else if (budget.limit !== null) {
      status.textContent = budget.spent === budget.limit ? 'Đúng hạn mức' : 'Còn ' + money(budget.limit - budget.spent);
    } else {
      status.textContent = '—';
    }
    const button = document.createElement('button');
    button.className = 'outline';
    button.type = 'button';
    button.textContent = budget.limit === null ? 'Đặt hạn mức' : 'Sửa hạn mức';
    button.setAttribute('aria-label', button.textContent + ' · ' + category);
    button.onclick = () => editBudget(selectedMonth, budget);
    row.insertCell().append(button);
    return row;
  });
  $('budget-rows').replaceChildren(...rows);
  $('budget-table').hidden = false;
}

async function loadBudgets() {
  if (!month) return;
  const selectedMonth = month;
  const view = ++budgetView;
  const current = () => view === budgetView && month === selectedMonth;
  $('budget-month').textContent = monthLabel(selectedMonth);
  $('budget-table').hidden = $('budget-retry').hidden = true;
  $('budget-status').textContent = 'Đang đọc ngân sách…';
  try {
    const result = await requestJSON('/api/budgets?month=' + encodeURIComponent(selectedMonth));
    if (!current()) return;
    showBudgets(result.budgets, selectedMonth);
    $('budget-status').textContent = '';
  } catch (error) {
    if (!current()) return;
    $('budget-status').textContent = error instanceof TypeError ? 'Không thể đọc ngân sách.' : error.message;
    $('budget-retry').hidden = false;
  }
}

function editBudget(selectedMonth, budget) {
  if (budgetBusy || selectedMonth !== month) return;
  budgetEditing = {month:selectedMonth, category:budget.category};
  $('budget-editor-title').textContent = categories[budget.category][0] + ' · ' + monthLabel(selectedMonth);
  $('budget-limit').value = budget.limit ?? '';
  $('budget-remove').hidden = budget.limit === null;
  $('budget-error').hidden = true;
  $('budget-editor').showModal();
  $('budget-limit').focus();
}

async function saveBudget(remove) {
  if (budgetBusy || !budgetEditing) return;
  const limit = remove ? null : Number($('budget-limit').value);
  const error = $('budget-error');
  error.hidden = true;
  budgetBusy = $('budget-save').disabled = $('budget-remove').disabled = true;
  try {
    await requestJSON('/api/budgets', 'PUT', {...budgetEditing, limit});
    $('budget-editor').close();
    await loadBudgets();
  } catch (cause) {
    error.textContent = cause instanceof TypeError ? 'Không nhận được xác nhận. Đọc lại ngân sách trước khi thử lại.' : cause.message;
    error.hidden = false;
  } finally {
    budgetBusy = $('budget-save').disabled = $('budget-remove').disabled = false;
  }
}

async function load() {
  try {
    const data = await api();
    all = data.transactions;
    today = data.today;
    month ||= today.slice(0,7);
    $('load-error').hidden=true;
    $('content').hidden=false;
    render();
    await loadBudgets();
  } catch {
    $('content').hidden=true;
    $('load-error').hidden=false;
  }
}
function waves() {
  const curves = Array.from({length:22},(_,i)=>`<path d="M -10 ${167+i*4} C 110 ${110-i*3}, 203 ${245-i*4}, 311 ${86-i*3} S 410 ${34+i*6}, 445 ${27+i*5}"/>`);
  return `<svg class="waves" viewBox="0 0 410 165" preserveAspectRatio="none" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1">${curves.join('')}</svg>`;
}
function spark(data, id) {
  const high = Math.max(1,...data);
  const points=data.map((v,i)=>[i*24,38-v/high*33]);
  const path=points.map(([x,y],i)=>i?`C${x-12},${points[i-1][1]} ${x-12},${y} ${x},${y}`:`M${x},${y}`).join(' ');
  return `<svg class="spark" viewBox="-2 0 124 49" aria-hidden="true"><defs><linearGradient id="${id}" x2="0" y2="1"><stop stop-color="currentColor" stop-opacity=".22"/><stop offset="1" stop-color="currentColor" stop-opacity="0"/></linearGradient></defs><path d="${path} L120 49H0Z" fill="url(#${id})"/><path d="${path}" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linecap="round"/></svg>`;
}
function renderMetrics(rows) {
  const [income,expense] = totals(rows);
  const history = Array.from({length:6},(_,i)=>totals(monthRows(offset(month,i-5))));
  $('metrics').innerHTML = [
    ['balance','wallet','Còn lại trong tháng', income-expense,rows.length+' giao dịch',waves()],
    ['income','down','Tổng thu nhập',income,byKind(rows,'income').length+' khoản thu',spark(history.map(v=>v[0]),'gain')],
    ['expense','up','Tổng chi tiêu',expense,byKind(rows,'expense').length+' khoản chi',spark(history.map(v=>v[1]),'cost')],
  ].map(([cls,ic,label,value,n,art])=>`<article class="metric panel ${cls}">
    <div class="metric-label"><span class="badge">${icon(ic)}</span>${label}</div>
    <strong class="${Math.abs(value)>=1e10?'large':''}">${money(value)}</strong>
    <div class="metric-note">${n}</div>${art}</article>`).join('');
}
function compact(n) {
  for (const [unit,label] of [[1e9,' tỷ'],[1e6,' tr'],[1e3,' N']]) {
    if (n >= unit) return number(n / unit)+label;
  }
  return number(n);
}
function renderBars() {
  const count=Number($('duration').value);
  const history=Array.from({length:count},(_,i)=>offset(month,i-count+1));
  const values=history.map(m=>totals(monthRows(m)));
  const max=Math.max(...values.flat());
  if (!max) {
    $('bars').innerHTML='<p class="empty">Chưa có thu chi trong khoảng này.</p>';
    return;
  }
  const base=Math.pow(10, Math.floor(Math.log10(max/4)));
  const step=Math.max(1,[1,1.5,2,2.5,3,4,5,6,8,10].find(n=>n*base*4>=max)*base);
  const lines=Array.from({length:5},(_,i)=>`<div class="line" style="bottom:${i*25}%"><span>${compact(step*i)}</span></div>`);
  const bars=values.map(([inc,exp],i)=>{
    const m=history[i];
    const hint=`${monthLabel(m)} · Thu ${money(inc)} · Chi ${money(exp)}`;
    return `<button class="bar" data-month="${m}" aria-label="${hint}" ${m<'1900-01'?'disabled':''}>
      <i class="in" style="height:${inc/step*25}%"></i><i class="out" style="height:${exp/step*25}%"></i>
      <span class="x-label">T${Number(m.slice(-2))}</span>
      <span class="tip">${monthLabel(m)}<br>Thu ${money(inc)}<br>Chi ${money(exp)}</span></button>`;
  });
  $('bars').innerHTML=`<div class="plot ${count===12?'yearly':''}">${lines.join('')}${bars.join('')}</div>`;
}
function renderDonut(rows) {
  const items=splitExpenses(rows);
  const total=sum(byKind(rows,'expense'));
  if(!total) {
    $('donut').innerHTML='<p class="empty">Tháng này chưa có khoản chi.</p>';
    return;
  }
  let start=0;
  const arcs=items.map(([key,n])=>{
    const size=n/total*100;
    const gap=items.length===1?0:Math.min(size*.12,.65);
    const arc=`<circle cx="60" cy="60" r="50" pathLength="100" stroke="${categories[key][1]}" stroke-dasharray="${size-gap} ${100-size+gap}" stroke-dashoffset="${-start-gap/2}"/>`;
    start+=size;
    return arc;
  });
  $('donut').innerHTML=`<div class="ring"><svg viewBox="0 0 120 120" fill="none" stroke-width="17" aria-hidden="true">${arcs.join('')}</svg>
    <div><small>Tổng chi</small><strong title="${money(total)}">${compact(total)}</strong></div></div>
    <div class="legend">${items.map(([key,n])=>`<button data-category="${key}" aria-label="Xem ${categories[key][0]} · ${money(n)}"><i class="dot" style="background:${categories[key][1]}"></i>${categories[key][0]}<b>${n/total<.005?'&lt;1':Math.round(n/total*100)}%</b></button>`).join('')}</div>`;
}

function tag(key) {
  const [label,color]=categories[key];
  return `<span class="tag" style="--tone:${color}">${icon(key==='other_income'?'wallet':key)}${label}</span>`;
}
function filtered() {
  const q=normalized($('search').value.trim());
  const cat=$('filter-category').value, kind=$('filter-kind').value;
  return monthRows(month).filter(t=> (!cat||t.category===cat)&&(!kind||t.kind===kind)&&
    normalized(t.title+' '+t.note+' '+categories[t.category][0]).includes(q));
}
function renderRows() {
  const full=view==='transactions';
  const rows=full?filtered():monthRows(month);
  const last=Math.max(0,Math.ceil(rows.length/10)-1);
  page=Math.min(last,page);
  const visible=full?rows.slice(page*10,page*10+10):rows.slice(0,5);
  $('pages').hidden=!full||!last;
  $('pages').innerHTML=`<span>Trang ${page+1} / ${last+1}</span>
    <button id="older" aria-label="Trang trước" ${!page?'disabled':''}>${icon('left')}</button>
    <button id="newer" aria-label="Trang sau" ${page===last?'disabled':''}>${icon('right')}</button>`;
  $('list-title').textContent=full?`Danh sách giao dịch (${rows.length})`:'Giao dịch gần đây';
  if(!visible.length) {
    $('rows').innerHTML = `<div class="empty">${monthRows(month).length?'Không tìm thấy giao dịch phù hợp. <button id="reset">Xóa bộ lọc</button>':'Chưa có giao dịch trong tháng này. <button id="add-first">Thêm giao dịch</button>'}</div>`;
    return;
  }
  $('rows').innerHTML=`<div class="row table-head"><span>Giao dịch</span><span>Danh mục</span><span>Ngày</span><span>Số tiền</span><span></span></div>`+
    visible.map(t=>`<button class="row transaction" data-id="${t.id}">
      <span class="title"><b>${escapeHTML(t.title)}</b>${full&&t.note?`<small>${escapeHTML(t.note)}</small>`:''}</span>
      ${tag(t.category)}<span class="date">${dateText(t.date)}</span>
      <strong class="${t.kind}">${t.kind==='income'?'+':'−'}${money(t.amount)}</strong>${icon('edit')}</button>`).join('');
}
function renderReport(rows) {
  const current=splitExpenses(rows);
  const prior=new Map(splitExpenses(monthRows(offset(month,-1))));
  const keys=new Set([...current.map(r=>r[0]),...prior.keys()]);
  const now=new Map(current);
  const lines=Array.from(keys,key=>{
    const n=now.get(key)||0, old=prior.get(key)||0, diff=n-old;
    return `<tr><th scope="row">${tag(key)}</th><td>${money(old)}</td><td>${money(n)}</td><td>${diff>0?'+':''}${money(diff)}</td></tr>`;
  });
  $('details').innerHTML=`<h2>So sánh chi tiêu với tháng trước</h2>`+(keys.size?
    `<div class="scroll"><table><thead><tr><th>Danh mục</th><th>${monthLabel(offset(month,-1))}</th><th>${monthLabel(month)}</th><th>Chênh lệch</th></tr></thead><tbody>${lines.join('')}</tbody></table></div>`:
    '<p class="empty">Chưa có dữ liệu để so sánh.</p>');
}
function render() {
  if(!month)return;
  const route=location.hash.slice(1);
  view=Object.hasOwn(names,route)?route:'overview';
  for(const a of document.querySelectorAll('nav a')) {
    if(a.hash==='#'+view) a.setAttribute('aria-current','page');
    else a.removeAttribute('aria-current');
  }
  document.title=names[view]+' · Sổ Nhỏ';
  $('heading').textContent=names[view];
  $('month').innerHTML=icon('calendar')+monthLabel(month);
  $('prev').disabled=month==='1900-01';
  $('next').disabled=month==='2099-12';
  $('charts').hidden=view==='transactions';
  $('entries').hidden=view==='reports';
  $('filters').hidden=view!=='transactions';
  $('see-all').hidden=view!=='overview';
  $('details').hidden=view!=='reports';
  const rows=monthRows(month);
  renderMetrics(rows);
  if(view!=='transactions') {renderBars(); renderDonut(rows);}
  if(view==='reports') renderReport(rows);
  else renderRows();
}
function setMonth(next) {
  month=next;
  page=0;
  render();
  loadBudgets();
}
function showMonths() {
  $('year').textContent=year;
  $('year-back').disabled=year===1900;
  $('year-forward').disabled=year===2099;
  $('months').innerHTML=Array.from({length:12},(_,i)=>{
    const m=year+'-'+pad(i+1);
    return `<button data-month="${m}" class="${m===month?'primary':''}">Tháng ${i+1}</button>`;
  }).join('');
}
function options(kind) {
  return Object.entries(categories).filter(([key])=>!kind||incomeCat(key)===(kind==='income'))
    .map(([key,[label]])=>`<option value="${key}">${label}</option>`).join('');
}
function resetCategories() {
  $('filter-category').innerHTML='<option value="">Tất cả danh mục</option>'+options($('filter-kind').value);
}
function clearFilters() {
  $('search').value='';
  $('filter-kind').value='';
  resetCategories();
  page=0;
}
const form=$('entry-form');
function edit(t=null) {
  if(!month||busy)return;
  editing=t;
  $('editor-title').textContent=t?'Sửa giao dịch':'Thêm giao dịch';
  $('save').textContent=t?'Lưu thay đổi':'Lưu giao dịch';
  $('remove').hidden=!t;
  form.elements.kind.value=t?.kind||'expense';
  $('category').innerHTML=options(form.elements.kind.value);
  if(t)$('category').value=t.category;
  $('date').value=t?.date||(today.startsWith(month)?today:month+'-01');
  $('amount').value=t?number(t.amount):'';
  $('title').value=t?.title||'';
  $('note').value=t?.note||'';
  form.querySelector('.error').hidden=true;
  $('editor').showModal();
  $('amount').focus();
}
async function save(remove) {
  if(busy)return;
  const error=$(remove?'confirmation':'editor').querySelector('.error');
  error.hidden=true;
  busy=true;
  $('save').disabled=$('confirm').disabled=true;
  try {
    const data={kind:form.elements.kind.value,title:$('title').value.trim(),
      category:$('category').value,amount:Number($('amount').value.replaceAll('.','')),
      date:$('date').value,note:$('note').value.trim()};
    if(!remove) {
      if(!/^\d{1,3}(\.\d{3})*$/.test($('amount').value)||data.amount<1||data.amount>999999999999) {
        throw new Error('Nhập số tiền nguyên từ 1 đến 999.999.999.999 đồng.');
      }
      if(!data.title)throw new Error('Hãy nhập tên giao dịch.');
    }
    await api(editing?'/'+editing.id:'',remove?'DELETE':editing?'PUT':'POST',remove?{}:data);
    if(!remove) {
      month=data.date.slice(0,7);
      clearFilters();
    }
    $('confirmation').close();
    $('editor').close();
    notify(remove?'Đã xóa giao dịch':editing?'Đã lưu thay đổi':'Đã thêm giao dịch');
    await load();
  } catch(e) {
    error.textContent=e instanceof TypeError?'Không nhận được xác nhận. Tải lại sổ để kiểm tra trước khi thử lại.':e.message;
    error.hidden=false;
  } finally {
    busy=false;
    $('save').disabled=$('confirm').disabled=false;
  }
}
function exportCSV() {
  if(!month)return;
  const rows=view==='transactions'?filtered():monthRows(month);
  if(!rows.length) { notify('Không có giao dịch để xuất.'); return; }
  const cell=x=>{
    const s=String(x);
    return '"'+(/^[\s\u0000-\u001f]*[=+\-@]/.test(s)?"'":"")+s.replaceAll('"','""')+'"';
  };
  const lines=[['Ngày','Loại','Tên giao dịch','Danh mục','Số tiền (VND)','Ghi chú'],
    ...rows.map(t=>[t.date,t.kind==='income'?'Thu':'Chi',t.title,categories[t.category][0],t.amount,t.note])];
  const csv='\uFEFF'+lines.map(row=>row.map(cell).join(',')).join('\r\n');
  const link=document.createElement('a');
  link.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
  link.download='so-nho-'+month+'.csv';
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),5000);
}
$('prev').onclick=()=>setMonth(offset(month,-1));
$('next').onclick=()=>setMonth(offset(month,1));
$('month').onclick=()=>{year=Number(month.slice(0,4));showMonths();$('picker').showModal();};
$('year-back').onclick=()=>{year--;showMonths();};
$('year-forward').onclick=()=>{year++;showMonths();};
$('current').onclick=()=>{setMonth(today.slice(0,7));$('picker').close();};
$('duration').onchange=renderBars;
$('new').onclick=()=>edit();
$('export').onclick=exportCSV;
$('retry').onclick=load;
$('budget-retry').onclick=loadBudgets;
$('budget-form').onsubmit=e=>{e.preventDefault();saveBudget(false);};
$('budget-remove').onclick=()=>saveBudget(true);
$('filters').oninput=e=>{
  if(e.target.id==='filter-kind')resetCategories();
  page=0;
  renderRows();
};
$('see-all').onclick=clearFilters;
$('entry-form').onchange=e=>{
  if(e.target.name==='kind')$('category').innerHTML=options(e.target.value);
};
$('amount').oninput=e=>{
  const input=e.target, before=input.value;
  if(!/^[\d.]*$/.test(before))return;
  const digits=before.replaceAll('.','');
  const right=before.slice(input.selectionStart).replaceAll('.','').length;
  input.value=digits?number(Number(digits)):'';
  let pos=input.value.length,remaining=right;
  while(pos>0&&remaining>0) if(input.value[--pos]!=='.')remaining--;
  input.setSelectionRange(pos,pos);
};
form.onsubmit=e=>{e.preventDefault();save(false);};
$('remove').onclick=()=>{
  $('remove-text').textContent=`“${editing.title}” · ${money(editing.amount)}. Bạn sẽ không thể hoàn tác thao tác này.`;
  $('confirmation').querySelector('.error').hidden=true;
  $('confirmation').showModal();
};
$('confirm').onclick=()=>save(true);
document.addEventListener('click',e=>{
  const button=e.target.closest('button');
  if(!button||busy||budgetBusy)return;
  const {id,category,month:m,close}=button.dataset;
  if(close!==undefined)button.closest('dialog').close();
  if(m) {setMonth(m);$('picker').close();}
  if(category) {
    clearFilters();
    $('filter-kind').value='expense';
    resetCategories();
    $('filter-category').value=category;
    location.hash='transactions';
  }
  if(id)edit(all.find(t=>t.id===Number(id)));
  if(button.id==='reset'){clearFilters();renderRows();}
  if(button.id==='add-first')edit();
  if(button.id==='older'||button.id==='newer'){
    page+=button.id==='older'?-1:1;
    renderRows();
  }
});
document.querySelectorAll('dialog').forEach(d=>d.oncancel=e=>{if(busy||budgetBusy)e.preventDefault();});
window.onhashchange=()=>{page=0;render();window.scrollTo(0,0);};
clearFilters();
load();
