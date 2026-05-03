// dashboard.js

const STATUS_CONFIG = {
  'Pending': {
    badge:      '<span class="badge-pending">🟡 Pending</span>',
    nextStatus: 'In-Progress',
    nextLabel:  'Mark In-Progress',
    btnCls:     'btn-action btn-inprogress',
  },
  'In-Progress': {
    badge:      '<span class="badge-in-progress">🔵 In Progress</span>',
    nextStatus: 'Resolved',
    nextLabel:  'Mark Resolved',
    btnCls:     'btn-action btn-resolved',
  },
  'Resolved': {
    badge:      '<span class="badge-resolved">🟢 Resolved</span>',
    nextStatus: null,
    nextLabel:  null,
    btnCls:     null,
  },
};

let allComplaints = [];
let searchTimeout = null;

function getToken() {
  return localStorage.getItem('admin_token') || '';
}

window.addEventListener('load', () => {
  if (!getToken()) { window.location.href = '/login'; return; }
  loadComplaints();
  setInterval(() => loadComplaints(true), 30000);
});

async function loadComplaints(silent = false) {
  const search = document.getElementById('searchInput').value.trim();
  const status = document.getElementById('statusFilter').value;
  if (!silent) showLoadingState();

  try {
    const params = new URLSearchParams();
    if (search) params.set('search', search);
    if (status) params.set('status', status);

    const res = await fetch('/api/complaints?' + params.toString(), {
      headers: { 'Authorization': 'Bearer ' + getToken() },
      credentials: 'include',
    });

    if (res.status === 401) {
      localStorage.removeItem('admin_token');
      window.location.href = '/login';
      return;
    }
    if (!res.ok) throw new Error('Failed to fetch complaints.');

    const data = await res.json();
    allComplaints = data.complaints || [];
    renderComplaints(allComplaints);
    updateStats(data.stats);
    updatePendingBadge(data.stats?.pending || 0);
    document.getElementById('lastRefreshText').textContent =
      'Updated ' + new Date().toLocaleTimeString('en-IN');

  } catch (err) {
    showBannerError(err.message);
  }
}

function updateStats(stats) {
  if (!stats) return;
  document.getElementById('statTotal').textContent      = stats.total      ?? 0;
  document.getElementById('statPending').textContent    = stats.pending    ?? 0;
  document.getElementById('statInProgress').textContent = stats.in_progress ?? 0;
  document.getElementById('statResolved').textContent   = stats.resolved   ?? 0;

  if (stats.total > 0) {
    document.getElementById('progressSection').style.display = 'block';
    const rPct = Math.round((stats.resolved    / stats.total) * 100);
    const iPct = Math.round(((stats.in_progress || 0) / stats.total) * 100);
    const pPct = 100 - rPct - iPct;
    document.getElementById('barResolved').style.width   = rPct + '%';
    document.getElementById('barInProgress').style.width = iPct + '%';
    document.getElementById('barPending').style.width    = pPct + '%';
    document.getElementById('progressPct').textContent   = rPct + '%';
    document.getElementById('legendResolved').textContent   = stats.resolved   ?? 0;
    document.getElementById('legendInProgress').textContent = stats.in_progress ?? 0;
    document.getElementById('legendPending').textContent    = stats.pending    ?? 0;
  }
}

function updatePendingBadge(count) {
  const badge = document.getElementById('pendingBadge');
  if (count > 0) {
    badge.style.display = 'flex';
    document.getElementById('pendingBadgeText').textContent =
      count + ' pending ' + (count === 1 ? 'action' : 'actions');
  } else {
    badge.style.display = 'none';
  }
}

function renderComplaints(list) {
  const container = document.getElementById('complaintsList');
  document.getElementById('complaintCount').textContent =
    '(' + list.length + ' ' + (list.length === 1 ? 'result' : 'results') + ')';

  if (list.length === 0) {
    container.innerHTML = `
      <div class="glass-card p-16 rounded-2xl text-center">
        <div style="font-size:4rem;margin-bottom:1rem">🌿</div>
        <h3 style="font-size:1.25rem;font-weight:600;color:white;margin-bottom:0.5rem">No complaints found</h3>
        <p style="color:#94a3b8;font-size:0.875rem">Try adjusting your search filters.</p>
      </div>`;
    return;
  }

  container.innerHTML = list.map(c => {
    const cfg  = STATUS_CONFIG[c.status] || STATUS_CONFIG['Pending'];
    const date = new Date(c.created_at).toLocaleDateString('en-IN', {
      day:'numeric', month:'short', year:'numeric',
      hour:'2-digit', minute:'2-digit'
    });
    const actionBtn = cfg.nextStatus
      ? `<button class="${cfg.btnCls}" id="btn-${c.id}"
           onclick="updateStatus(${c.id},'${cfg.nextStatus}')">
           ${cfg.nextLabel}
         </button>`
      : '';
    return `
      <div class="complaint-card" style="margin-bottom:0.75rem">
        <div style="display:flex;align-items:flex-start;gap:1rem">
          <div style="flex-shrink:0">
            <p style="font-size:0.7rem;font-family:monospace;color:#34d399;font-weight:700;margin-bottom:0.5rem">${c.report_id}</p>
            ${cfg.badge}
          </div>
          <div style="flex:1;min-width:0">
            <p style="font-size:0.875rem;color:#e2e8f0;font-weight:500;margin-bottom:0.25rem;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">
              📍 ${c.location}
            </p>
            <p style="font-size:0.875rem;color:#94a3b8;line-height:1.5;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden">
              ${c.description}
            </p>
            <p style="font-size:0.7rem;color:#64748b;margin-top:0.5rem">
              📅 ${date}${c.photo_url ? ' · 📸 Photo' : ''}
            </p>
          </div>
          <div style="display:flex;flex-direction:column;gap:0.5rem;flex-shrink:0">
            <button class="btn-action btn-view" onclick="openModal(${c.id})">👁️ View</button>
            ${actionBtn}
          </div>
        </div>
      </div>`;
  }).join('');
}

function showLoadingState() {
  document.getElementById('complaintsList').innerHTML = [1,2,3,4].map(() => `
    <div class="complaint-card" style="margin-bottom:0.75rem;opacity:0.6">
      <div style="display:flex;gap:1rem">
        <div style="display:flex;flex-direction:column;gap:0.5rem">
          <div style="height:0.75rem;width:8rem;background:rgba(255,255,255,0.1);border-radius:0.25rem"></div>
          <div style="height:1.5rem;width:5rem;background:rgba(255,255,255,0.1);border-radius:9999px"></div>
        </div>
        <div style="flex:1;display:flex;flex-direction:column;gap:0.5rem">
          <div style="height:0.75rem;width:75%;background:rgba(255,255,255,0.1);border-radius:0.25rem"></div>
          <div style="height:0.75rem;width:50%;background:rgba(255,255,255,0.1);border-radius:0.25rem"></div>
        </div>
      </div>
    </div>`).join('');
}

async function updateStatus(complaintId, newStatus) {
  const btn = document.getElementById('btn-' + complaintId);
  if (btn) { btn.disabled = true; btn.textContent = 'Updating...'; }

  try {
    const res = await fetch('/api/complaints/' + complaintId, {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer ' + getToken(),
      },
      credentials: 'include',
      body: JSON.stringify({ status: newStatus }),
    });
    if (res.status === 401) { window.location.href = '/login'; return; }
    if (!res.ok) throw new Error('Update failed.');
    await loadComplaints(true);
    closeModal();
  } catch (err) {
    showBannerError(err.message);
    if (btn) { btn.disabled = false; btn.textContent = 'Retry'; }
  }
}

function openModal(complaintId) {
  const c = allComplaints.find(x => x.id === complaintId);
  if (!c) return;
  const cfg = STATUS_CONFIG[c.status] || STATUS_CONFIG['Pending'];
  document.getElementById('modalReportId').textContent = c.report_id;
  document.getElementById('modalStatus').innerHTML = cfg.badge;
  document.getElementById('modalDetails').innerHTML = `
    <div style="display:flex;gap:0.75rem">
      <span style="color:#34d399;flex-shrink:0">📍</span>
      <div>
        <p style="font-size:0.7rem;color:#64748b;margin-bottom:0.25rem">Location</p>
        <p style="color:#e2e8f0;font-size:0.875rem">${c.location}</p>
      </div>
    </div>
    <div>
      <p style="font-size:0.7rem;color:#64748b;margin-bottom:0.5rem">Description</p>
      <p style="color:#e2e8f0;font-size:0.875rem;line-height:1.6;background:rgba(255,255,255,0.04);border-radius:0.5rem;padding:0.75rem">${c.description}</p>
    </div>
    <div style="display:flex;gap:0.75rem">
      <span style="color:#34d399;flex-shrink:0">📅</span>
      <div>
        <p style="font-size:0.7rem;color:#64748b;margin-bottom:0.25rem">Submitted</p>
        <p style="color:#e2e8f0;font-size:0.875rem">${new Date(c.created_at).toLocaleString('en-IN')}</p>
      </div>
    </div>
    ${c.photo_url ? `
    <div>
      <p style="font-size:0.7rem;color:#64748b;margin-bottom:0.5rem">📸 Attached Photo</p>
      <img src="${c.photo_url}" alt="Complaint photo"
        style="border-radius:0.75rem;max-height:16rem;object-fit:cover;width:100%;border:1px solid rgba(255,255,255,0.1)"/>
    </div>` : ''}
  `;
  document.getElementById('modalActions').innerHTML = cfg.nextStatus
    ? `<button class="btn-action ${cfg.btnCls}" style="width:100%;justify-content:center;padding:0.75rem"
         onclick="updateStatus(${c.id},'${cfg.nextStatus}')">
         ${cfg.nextLabel}
       </button>`
    : `<p style="text-align:center;font-size:0.875rem;color:#64748b">✅ This complaint is fully resolved.</p>`;

  const modal = document.getElementById('detailModal');
  modal.classList.remove('hidden');
  modal.style.display = 'flex';
}

function closeModal() {
  const modal = document.getElementById('detailModal');
  modal.classList.add('hidden');
  modal.style.display = 'none';
}

function onSearchChange() {
  clearTimeout(searchTimeout);
  searchTimeout = setTimeout(() => loadComplaints(), 500);
}

function showBannerError(msg) {
  document.getElementById('errorBannerMsg').textContent = msg;
  const el = document.getElementById('errorBanner');
  el.classList.remove('hidden');
  el.style.display = 'flex';
}

async function logout() {
  await fetch('/api/admin/logout', { method:'POST', credentials:'include' });
  localStorage.removeItem('admin_token');
  localStorage.removeItem('admin_user');
  window.location.href = '/';
}

document.getElementById('detailModal').addEventListener('click', (e) => {
  if (e.target === document.getElementById('detailModal')) closeModal();
});
