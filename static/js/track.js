// static/js/track.js - FIXED VERSION

async function searchComplaint() {
  const input = document.getElementById('reportIdInput');
  const reportId = input.value.trim();
  const errorDiv = document.getElementById('searchError');
  const resultSection = document.getElementById('resultSection');
  const emptyState = document.getElementById('emptyState');

  // Reset previous results
  errorDiv.classList.add('hidden');
  resultSection.classList.add('hidden');
  emptyState.classList.add('hidden');

  if (!reportId) {
    showError("Please enter a Report ID");
    return;
  }

  console.log("🔍 Searching for:", reportId);

  try {
    const res = await fetch(`/api/complaints?search=${encodeURIComponent(reportId)}`);
    const data = await res.json();

    console.log("📡 API Response:", data);

    if (!res.ok) {
      throw new Error(data.error || "Server error");
    }

    if (!data.complaints || data.complaints.length === 0) {
      emptyState.classList.remove('hidden');
      return;
    }

    // Find exact match (case insensitive)
    const complaint = data.complaints.find(c => 
      c.report_id.toLowerCase() === reportId.toLowerCase()
    );

    if (!complaint) {
      emptyState.classList.remove('hidden');
      return;
    }

    // Show result
    showResult(complaint);

  } catch (err) {
    console.error("❌ Error:", err);
    showError(err.message || "Failed to fetch complaint. Please try again.");
  }
}

function showError(message) {
  const errorDiv = document.getElementById('searchError');
  errorDiv.innerHTML = `⚠️ ${message}`;
  errorDiv.classList.remove('hidden');
}

function showResult(complaint) {
  const resultSection = document.getElementById('resultSection');
  
  const statusClass = {
    'Pending': 'badge-pending',
    'In-Progress': 'badge-in-progress',
    'Resolved': 'badge-resolved'
  }[complaint.status] || 'badge-pending';

  const statusText = {
    'Pending': '🟡 Pending',
    'In-Progress': '🔵 In Progress',
    'Resolved': '🟢 Resolved'
  }[complaint.status] || complaint.status;

  resultSection.innerHTML = `
    <div class="flex justify-between items-start mb-6">
      <div>
        <p class="text-xs text-slate-400 mb-1">REPORT ID</p>
        <p class="font-mono text-emerald-400 text-lg font-bold">${complaint.report_id}</p>
      </div>
      <span class="${statusClass} text-sm px-4 py-1 rounded-full">${statusText}</span>
    </div>

    <div class="space-y-5">
      <div>
        <p class="text-xs text-slate-400 mb-1">📍 LOCATION</p>
        <p class="text-slate-200">${complaint.location}</p>
      </div>
      <div>
        <p class="text-xs text-slate-400 mb-1">📝 DESCRIPTION</p>
        <p class="text-slate-200 leading-relaxed">${complaint.description}</p>
      </div>
      <div>
        <p class="text-xs text-slate-400 mb-1">📅 SUBMITTED ON</p>
        <p class="text-slate-200">${new Date(complaint.created_at).toLocaleString('en-IN')}</p>
      </div>
      ${complaint.photo_url ? `
      <div>
        <p class="text-xs text-slate-400 mb-2">📸 PHOTO</p>
        <img src="${complaint.photo_url}" class="rounded-xl max-h-64 w-full object-cover border border-white/10"/>
      </div>` : ''}
    </div>

    <div class="mt-8 pt-6 border-t border-white/10 text-center">
      <a href="/" class="text-emerald-400 hover:text-emerald-300 text-sm inline-flex items-center gap-2">
        ← Submit Another Report
      </a>
    </div>
  `;

  resultSection.classList.remove('hidden');
}

// Allow pressing Enter key
document.getElementById('reportIdInput').addEventListener('keypress', function(e) {
  if (e.key === 'Enter') {
    searchComplaint();
  }
});

// Auto-focus input when page loads
window.addEventListener('load', () => {
  document.getElementById('reportIdInput').focus();
});