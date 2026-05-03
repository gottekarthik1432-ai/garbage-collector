// static/js/report.js

// ── Character counter ─────────────────────────────────────────────────────────
document.getElementById('description').addEventListener('input', function () {
  const el = document.getElementById('charCount');
  el.textContent = this.value.length + ' chars';
  el.style.color = this.value.length >= 10 ? '#10b981' : '#64748b';
});

// ── Drag and Drop ─────────────────────────────────────────────────────────────
const dropZone = document.getElementById('dropZone');

if (dropZone) {
  dropZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropZone.style.borderColor = '#10b981';
    dropZone.style.background = 'rgba(16,185,129,0.1)';
  });

  dropZone.addEventListener('dragleave', () => {
    dropZone.style.borderColor = 'rgba(255,255,255,0.1)';
    dropZone.style.background = 'transparent';
  });

  dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.style.borderColor = 'rgba(255,255,255,0.1)';
    dropZone.style.background = 'transparent';
    const file = e.dataTransfer.files[0];
    if (file && file.type.startsWith('image/')) {
      setImagePreview(file);
      const dt = new DataTransfer();
      dt.items.add(file);
      document.getElementById('photoInput').files = dt.files;
    }
  });
}

// ── Image Handling ────────────────────────────────────────────────────────────
function handleImageSelect(input) {
  const file = input.files[0];
  if (!file) return;
  if (file.size > 5 * 1024 * 1024) {
    showError('Image must be under 5MB.');
    return;
  }
  setImagePreview(file);
}

function setImagePreview(file) {
  const reader = new FileReader();
  reader.onloadend = () => {
    document.getElementById('previewImg').src = reader.result;
    document.getElementById('dropZone').style.display = 'none';
    document.getElementById('imagePreview').style.display = 'block';
  };
  reader.readAsDataURL(file);
}

function removeImage() {
  document.getElementById('photoInput').value = '';
  document.getElementById('previewImg').src = '';
  document.getElementById('imagePreview').style.display = 'none';
  document.getElementById('dropZone').style.display = 'block';
}

// ── Error Helpers ─────────────────────────────────────────────────────────────
function showError(msg) {
  const el = document.getElementById('errorAlert');
  document.getElementById('errorMsg').textContent = msg;
  el.style.display = 'flex';
}

function hideError() {
  document.getElementById('errorAlert').style.display = 'none';
}

// ── Modal Controls ────────────────────────────────────────────────────────────
function showSuccessModal(reportId) {
  // Set the report ID text
  document.getElementById('reportIdDisplay').textContent = reportId;

  // Show the modal
  const modal = document.getElementById('successModal');
  modal.style.display = 'flex';

  // Add entrance animation
  modal.style.opacity = '0';
  setTimeout(() => {
    modal.style.transition = 'opacity 0.3s ease';
    modal.style.opacity = '1';
  }, 10);
}

function closeModal() {
  const modal = document.getElementById('successModal');
  modal.style.opacity = '0';
  setTimeout(() => {
    modal.style.display = 'none';
    modal.style.opacity = '1';
    // Reset form
    document.getElementById('reportForm').reset();
    document.getElementById('charCount').textContent = '0 chars';
    document.getElementById('charCount').style.color = '#64748b';
    removeImage();
    hideError();
  }, 300);
}

// ── Form Submission ───────────────────────────────────────────────────────────
document.getElementById('reportForm').addEventListener('submit', async (e) => {
  e.preventDefault();
  hideError();

  const location    = document.getElementById('location').value.trim();
  const description = document.getElementById('description').value.trim();

  // Validation
  if (!location) {
    showError('Please enter the location of the issue.');
    return;
  }
  if (description.length < 10) {
    showError('Description must be at least 10 characters long.');
    return;
  }

  // Set loading state
  const btnText    = document.getElementById('btnText');
  const btnSpinner = document.getElementById('btnSpinner');
  const submitBtn  = document.getElementById('submitBtn');

  btnText.textContent = 'Submitting...';
  btnSpinner.style.display = 'inline-block';
  submitBtn.disabled = true;
  submitBtn.style.opacity = '0.8';

  try {
    const formData = new FormData(document.getElementById('reportForm'));

    const res = await fetch('/api/complaints', {
      method: 'POST',
      body: formData,
    });

    const data = await res.json();

    if (!res.ok) {
      throw new Error(data.error || 'Submission failed. Please try again.');
    }

    // ✅ SUCCESS — show the modal with report ID
    console.log('Complaint submitted:', data.complaint);
    showSuccessModal(data.complaint.report_id);

  } catch (err) {
    console.error('Submission error:', err);
    showError(err.message);
  } finally {
    // Reset button state
    btnText.textContent = 'Submit Garbage Report';
    btnSpinner.style.display = 'none';
    submitBtn.disabled = false;
    submitBtn.style.opacity = '1';
  }


  // ── Copy Report ID to clipboard ───────────────────────────────────────────────
function copyReportId() {
  const reportId = document.getElementById('reportIdDisplay').textContent;
  const copyBtn  = document.getElementById('copyBtn');

  navigator.clipboard.writeText(reportId).then(() => {
    copyBtn.textContent = '✅ Copied!';
    copyBtn.style.background = 'rgba(16,185,129,0.4)';
    setTimeout(() => {
      copyBtn.textContent = '📋 Copy';
      copyBtn.style.background = 'rgba(16,185,129,0.2)';
    }, 2000);
  }).catch(() => {
    // Fallback for older browsers
    const el = document.createElement('textarea');
    el.value = reportId;
    document.body.appendChild(el);
    el.select();
    document.execCommand('copy');
    document.body.removeChild(el);
    copyBtn.textContent = '✅ Copied!';
    setTimeout(() => { copyBtn.textContent = '📋 Copy'; }, 2000);
  });
}

});