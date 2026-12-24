const $ = (id) => document.getElementById(id);
const money = (value) => new Intl.NumberFormat(undefined, {style:'currency',currency:'NGN',maximumFractionDigits:2}).format(Number(value || 0));
const escapeText = (value) => String(value ?? '').replace(/[&<>"']/g, (c) => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let products = [];
let toastTimer;
let accessToken = sessionStorage.getItem("crevatec_access_token") || "";

async function api(url, options={}) {
  const headers = {'Content-Type':'application/json', ...(options.headers||{})};
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
  const response = await fetch(url, {...options, headers});
  if (response.status === 204) return null;
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || 'The request could not be completed.');
  return data;
}
function notify(message) { const el=$('toast'); el.textContent=message; el.classList.add('show'); clearTimeout(toastTimer); toastTimer=setTimeout(()=>el.classList.remove('show'),3000); }
function showError(message) { const el=$('notice'); el.textContent=message; el.hidden=false; }
function clearError() { $('notice').hidden=true; $('notice').textContent=''; }
function makeCell(text, className='') { const td=document.createElement('td'); td.className=className; td.textContent=text; return td; }

async function loadBusiness() {
  try {
    const [summary, sales, reorder] = await Promise.all([api('/api/financial-summary'), api('/api/sales'), api('/api/reorder-recommendations')]);
    $('sales-revenue').textContent=money(summary.completed_sales_revenue);
    $('sales-cogs').textContent=money(summary.cost_of_goods_sold);
    $('gross-profit').textContent=money(summary.gross_profit);
    $('purchase-value').textContent=money(summary.received_purchase_value);
    const body=$('sales-body'); body.replaceChildren();
    if (!sales.length) { const tr=document.createElement('tr'); const td=makeCell('No sales recorded yet.','empty'); td.colSpan=4; tr.append(td); body.append(tr); }
    sales.slice(0,8).forEach(sale=>{const tr=document.createElement('tr');tr.append(makeCell(`#${sale.id}`),makeCell(sale.status),makeCell((sale.created_at||'').slice(0,10)),makeCell(money(sale.total_cents)));body.append(tr);});
    const list=$('reorder-list'); list.replaceChildren();
    if (!reorder.length) {const p=document.createElement('p');p.className='muted';p.textContent='No products currently require replenishment.';list.append(p);}
    reorder.forEach(item=>{const row=document.createElement('div');row.className='watch-item';const name=document.createElement('strong');name.textContent=item.name;const detail=document.createElement('span');detail.textContent=`${item.quantity} in stock · suggested order: ${item.suggested_order_quantity}`;row.append(name,detail);list.append(row);});
  } catch(error) { showError(error.message); }
}
async function loadProductChoices() {
  const selects=[$('sale-product'),$('purchase-product')];
  selects.forEach(select=>{select.replaceChildren(); products.forEach(product=>{const option=document.createElement('option');option.value=product.id;option.textContent=`${product.name} (${product.sku}) · ${product.quantity} available`;select.append(option);});});
}
async function loadDashboard() {
  try {
    clearError();
    const [summary, list] = await Promise.all([api('/api/dashboard'), api('/api/products')]);
    products=list;
    $('total-products').textContent=summary.total_products;
    $('total-units').textContent=summary.total_units.toLocaleString();
    $('low-stock-count').textContent=summary.low_stock_count;
    $('inventory-value').textContent=money(summary.inventory_cost_value);
    renderProducts(products);
    renderLowStock(summary.low_stock_products);
    await loadProductChoices();
    await Promise.all([loadAnalytics(),loadBusiness()]);
  } catch(error) { showError(error.message); }
}
function renderProducts(items) {
  const body=$('products-body'); body.replaceChildren();
  if (!items.length) { const tr=document.createElement('tr'); const td=makeCell('No products found. Add a product to get started.','empty'); td.colSpan=7; tr.append(td); body.append(tr); return; }
  items.forEach(p=>{
    const tr=document.createElement('tr');
    const product=document.createElement('td'); const title=document.createElement('strong'); title.textContent=p.name; const desc=document.createElement('span'); desc.className='product-sub'; desc.textContent=p.description || 'No description'; product.append(title,desc); tr.append(product);
    tr.append(makeCell(p.sku),makeCell(String(p.quantity)),makeCell(money(p.unit_cost)),makeCell(money(p.selling_price)));
    const status=document.createElement('td'); const pill=document.createElement('span'); pill.className=`pill ${p.is_low_stock?'low':'good'}`; pill.textContent=p.is_low_stock?'Low stock':'In stock'; status.append(pill); tr.append(status);
    const actions=document.createElement('td'); actions.className='actions';
    [['Edit','edit'],['Stock','stock'],['History','history'],['Delete','delete']].forEach(([label,action])=>{const b=document.createElement('button');b.type='button';b.className='mini';b.textContent=label;b.addEventListener('click',()=>handleAction(action,p));actions.append(b);});
    tr.append(actions); body.append(tr);
  });
}
async function loadAnalytics() {
  try {
    const report = await api(`/api/analytics?days=${Number($('analytics-period').value || 30)}`);
    $('inbound-units').textContent = report.inbound_units.toLocaleString();
    $('outbound-units').textContent = report.outbound_units.toLocaleString();
    $('net-movement').textContent = `${report.net_movement_units > 0 ? '+' : ''}${report.net_movement_units.toLocaleString()}`;
    $('movement-count').textContent = report.movement_count.toLocaleString();
    renderActivityChart(report.daily_activity);
    renderRankList('top-outbound', report.top_outbound_products, item => `${item.outbound_units.toLocaleString()} units`, 'No outbound stock movements in this period.');
    renderRankList('analytics-low-stock', report.low_stock_products, item => `${item.quantity} left · reorder at ${item.reorder_level}`, 'No products currently need reorder attention.');
    renderRankList('inactive-products', report.inactive_products, item => `${item.quantity} currently in stock`, 'All products have recent movement activity.');
  } catch (error) { showError(error.message); }
}
function renderActivityChart(days) {
  const box = $('activity-chart'); box.replaceChildren();
  const max = Math.max(1, ...days.flatMap(day => [day.inbound_units, day.outbound_units]));
  days.forEach(day => {
    const group = document.createElement('div'); group.className = 'activity-day';
    [['inbound_units','in'],['outbound_units','out']].forEach(([key,kind]) => {
      const bar = document.createElement('div'); bar.className = `activity-bar ${kind === 'out' ? 'out' : ''}`;
      bar.style.height = `${Math.max(day[key] ? 3 : 0, (day[key] / max) * 100)}%`;
      bar.title = `${day.date}: ${day[key]} ${kind === 'in' ? 'received' : 'issued'}`; group.append(bar);
    });
    const label = document.createElement('small'); label.textContent = day.date.slice(5); group.append(label); box.append(group);
  });
}
function renderRankList(id, items, valueText, emptyText) {
  const box = $(id); box.replaceChildren();
  if (!items.length) { const empty = document.createElement('p'); empty.className='muted'; empty.textContent=emptyText; box.append(empty); return; }
  items.forEach(item => {
    const row=document.createElement('div'); row.className='rank-item';
    const left=document.createElement('div'); const name=document.createElement('strong'); name.textContent=item.name;
    const meta=document.createElement('small'); meta.textContent=item.sku; left.append(name,meta);
    const value=document.createElement('span'); value.className='rank-value'; value.textContent=valueText(item); row.append(left,value); box.append(row);
  });
}

function renderLowStock(items) {
  const box=$('low-stock-list'); box.replaceChildren();
  if (!items.length) { const p=document.createElement('p');p.className='muted';p.textContent='No low-stock products. Your inventory is within its reorder thresholds.';box.append(p);return; }
  items.forEach(item=>{const div=document.createElement('div');div.className='watch-item';const strong=document.createElement('strong');strong.textContent=item.name;const small=document.createElement('span');small.textContent=`${item.quantity} in stock · reorder at ${item.reorder_level}`;div.append(strong,small);box.append(div);});
}
function openProduct(product=null) {
  $('product-form').reset(); $('product-id').value=product?.id || '';
  $('product-dialog-title').textContent=product?'Edit product':'Add product';
  $('sku').value=product?.sku || ''; $('name').value=product?.name || '';
  $('quantity').value=product?.quantity ?? 0; $('reorder-level').value=product?.reorder_level ?? 0;
  $('unit-cost').value=product?.unit_cost ?? '0.00'; $('selling-price').value=product?.selling_price ?? '0.00'; $('description').value=product?.description || '';
  $('quantity').disabled=!!product; $('edit-note').textContent=product?'Use Stock to change quantity so that every movement is recorded.':'Opening quantity is recorded as the initial stock movement.';
  $('product-dialog').showModal();
}
async function handleAction(action,p) {
  if(action==='edit'){openProduct(p);return;}
  if(action==='stock'){$('stock-form').reset();$('stock-product-id').value=p.id;$('stock-product-name').textContent=`${p.name} · Current quantity: ${p.quantity}`;$('stock-dialog').showModal();return;}
  if(action==='history'){await showHistory(p);return;}
  if(action==='delete'){
    if(!confirm(`Delete ${p.name}? Products with movement history cannot be deleted.`))return;
    try{await api(`/api/products/${p.id}`,{method:'DELETE'});notify('Product deleted.');await loadDashboard();}catch(e){showError(e.message);}
  }
}
async function showHistory(p){
  try{const history=await api(`/api/products/${p.id}/movements`);$('history-product-name').textContent=p.name;const box=$('history-content');box.replaceChildren();
    if(!history.length){const empty=document.createElement('p');empty.className='muted';empty.textContent='No stock movements recorded.';box.append(empty);}
    history.forEach(m=>{const row=document.createElement('div');row.className='history-row';const left=document.createElement('div');const strong=document.createElement('strong');strong.textContent=m.movement_type;const small=document.createElement('small');small.textContent=`${new Date(m.created_at).toLocaleString()} · ${m.reason}`;left.append(strong,small);const right=document.createElement('span');right.className=m.quantity_change>0?'change-in':'change-out';right.textContent=`${m.quantity_change>0?'+':''}${m.quantity_change} · Balance ${m.quantity_after}`;row.append(left,right);box.append(row);});
    $('history-dialog').showModal();
  }catch(e){showError(e.message);}
}

$('analytics-period').addEventListener('change', loadAnalytics);
$('sale-form').addEventListener('submit', async event=>{event.preventDefault();try{const payload={items:[{product_id:Number($('sale-product').value),quantity:Number($('sale-quantity').value)}]};if($('sale-price').value!=='')payload.items[0].unit_price=$('sale-price').value;const sale=await api('/api/sales',{method:'POST',body:JSON.stringify(payload)});await api(`/api/sales/${sale.id}/complete`,{method:'POST'});notify('Sale completed and stock updated.');$('sale-form').reset();await loadDashboard();}catch(error){showError(error.message);}});
$('purchase-form').addEventListener('submit', async event=>{event.preventDefault();try{const item={product_id:Number($('purchase-product').value),quantity:Number($('purchase-quantity').value)};if($('purchase-cost').value!=='')item.unit_cost=$('purchase-cost').value;const purchase=await api('/api/purchases',{method:'POST',body:JSON.stringify({items:[item]})});await api(`/api/purchases/${purchase.id}/receive`,{method:'POST'});notify('Purchase received and stock updated.');$('purchase-form').reset();await loadDashboard();}catch(error){showError(error.message);}});
document.querySelectorAll('[data-export]').forEach(link=>link.addEventListener('click',async event=>{event.preventDefault();try{const response=await fetch(link.href,{headers:accessToken?{Authorization:`Bearer ${accessToken}`}:{}});if(!response.ok){const error=await response.json().catch(()=>({}));throw new Error(error.detail||'Report export failed.');}const blob=await response.blob();const objectUrl=URL.createObjectURL(blob);const anchor=document.createElement('a');anchor.href=objectUrl;anchor.download=link.href.split('/').pop();anchor.click();URL.revokeObjectURL(objectUrl);}catch(error){showError(error.message);}}));
$('logout-button').addEventListener('click',async()=>{try{await api('/api/auth/logout',{method:'POST'});}catch(_){}sessionStorage.removeItem('crevatec_access_token');accessToken='';showLogin();});
$('add-product-button').addEventListener('click',()=>openProduct());
$('product-form').addEventListener('submit',async event=>{
  event.preventDefault();const id=$('product-id').value;
  const payload={sku:$('sku').value.trim(),name:$('name').value.trim(),description:$('description').value.trim(),unit_cost:$('unit-cost').value,selling_price:$('selling-price').value,reorder_level:Number($('reorder-level').value)};
  if(!id)payload.quantity=Number($('quantity').value);
  try{await api(id?`/api/products/${id}`:'/api/products',{method:id?'PUT':'POST',body:JSON.stringify(payload)});$('product-dialog').close();notify(id?'Product updated.':'Product created.');await loadDashboard();}catch(e){showError(e.message);}
});
$('stock-form').addEventListener('submit',async event=>{
  event.preventDefault();const quantity=Number($('stock-quantity').value);const direction=$('stock-direction').value;const change=direction==='in'?quantity:-quantity;
  try{await api(`/api/products/${$('stock-product-id').value}/stock`,{method:'POST',body:JSON.stringify({quantity_change:change,reason:$('stock-reason').value.trim()})});$('stock-dialog').close();notify('Stock movement recorded.');await loadDashboard();}catch(e){showError(e.message);}
});
$('search').addEventListener('input',async event=>{
  const q=event.target.value.trim();try{const result=await api(q?`/api/products?q=${encodeURIComponent(q)}`:'/api/products');renderProducts(result);}catch(e){showError(e.message);}
});
document.querySelectorAll('[data-close]').forEach(button=>button.addEventListener('click',()=>$(button.dataset.close).close()));
function showLogin(message='') { $('workspace').hidden=true; $('login-panel').hidden=false; $('logout-button').hidden=true; $('current-user').textContent='Sign in required'; $('auth-error').hidden=!message; $('auth-error').textContent=message; }
async function startWorkspace() {
  try {
    if (accessToken) {
      const user=await api('/api/auth/me');
      $('current-user').textContent=`${user.username} · ${user.role}`;
      $('login-panel').hidden=true; $('workspace').hidden=false; $('logout-button').hidden=false;
      await loadDashboard(); return;
    }
    const status=await api('/api/auth/setup-status');
    if(status.setup_required){$('auth-title').textContent='Create the first administrator';$('auth-description').textContent='This one-time setup creates the initial administrator account for this inventory workspace.';$('auth-submit').textContent='Create administrator';$('auth-password').minLength=12;}
    $('login-panel').hidden=false; $('workspace').hidden=true;
  } catch(error) { showLogin(error.message); }
}
$('login-form').addEventListener('submit',async event=>{
  event.preventDefault(); $('auth-error').hidden=true;
  try {
    const status=await api('/api/auth/setup-status');
    if(status.setup_required) await api('/api/users',{method:'POST',body:JSON.stringify({username:$('auth-username').value,password:$('auth-password').value,role:'ADMIN'})});
    const login=await api('/api/auth/login',{method:'POST',body:JSON.stringify({username:$('auth-username').value,password:$('auth-password').value})});
    accessToken=login.access_token;sessionStorage.setItem('crevatec_access_token',accessToken);$('login-form').reset();await startWorkspace();
  } catch(error) { $('auth-error').hidden=false;$('auth-error').textContent=error.message; }
});
startWorkspace();
