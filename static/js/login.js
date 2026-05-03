// login.js

function togglePwd() {
  const input = document.getElementById('password');
  input.type  = input.type === 'password' ? 'text' : 'password';
}

document.getElementById('loginForm').addEventListener('submit', async (e) => {
  e.preventDefault();
  const username   = document.getElementById('username').value.trim();
  const password   = document.getElementById('password').value.trim();
  const errorAlert = document.getElementById('errorAlert');
  const errorMsg   = document.getElementById('errorMsg');

  errorAlert.classList.add('hidden');

  if (!username || !password) {
    errorMsg.textContent = 'Please enter both username and password.';
    errorAlert.classList.remove('hidden');
    return;
  }

  const btnText    = document.getElementById('btnText');
  const btnSpinner = document.getElementById('btnSpinner');
  const loginBtn   = document.getElementById('loginBtn');
  btnText.textContent = 'Authenticating...';
  btnSpinner.classList.remove('hidden');
  loginBtn.disabled = true;

  try {
    const res  = await fetch('/api/admin/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
      credentials: 'include',
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || 'Login failed.');

    localStorage.setItem('admin_token', data.token);
    localStorage.setItem('admin_user',  JSON.stringify(data.user));
    window.location.href = '/dashboard';

  } catch (err) {
    errorMsg.textContent = err.message;
    errorAlert.classList.remove('hidden');
  } finally {
    btnText.textContent = 'Sign In to Dashboard';
    btnSpinner.classList.add('hidden');
    loginBtn.disabled = false;
  }
});
