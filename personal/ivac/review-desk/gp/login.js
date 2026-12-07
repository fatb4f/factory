'use strict';
const form = document.querySelector('form'),
  user = form.elements.username,
  pass = form.elements.password,
  confirmPass = form.elements.confirmation,
  notice = document.querySelector('[role=status]');
let changing = false,
  previous = '';
const hex = (x) => Array.from(new Uint8Array(x), (v) => v.toString(16).padStart(2, '0')).join('');
async function proof(password, salt) {
  const key = await crypto.subtle.importKey('raw', new TextEncoder().encode(password), 'PBKDF2', false, [
    'deriveBits',
  ]);
  const bytes = Uint8Array.from(salt.match(/../g), (b) => parseInt(b, 16));
  return hex(
    await crypto.subtle.deriveBits(
      { name: 'PBKDF2', hash: 'SHA-256', iterations: 600000, salt: bytes },
      key,
      256,
    ),
  );
}
async function post(path, values) {
  const response = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(values),
  });
  const data = await response.json();
  if (!response.ok) throw Error(data.message || 'Please sign in again.');
  return data;
}
function changeScreen() {
  changing = true;
  document.querySelector('h1').textContent = 'Choose your password';
  document.querySelector('#pass-label').textContent = 'New password';
  document.querySelector('#account-field').hidden = true;
  user.required = false;
  pass.value = '';
  pass.autocomplete = 'new-password';
  pass.minLength = 15;
  confirmPass.closest('label').hidden = false;
  confirmPass.required = true;
  form.querySelector('button').textContent = 'Save password and open';
  notice.textContent = 'Use at least 15 characters. A few unrelated words work well.';
  pass.focus();
}
form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const button = form.querySelector('button');
  button.disabled = true;
  notice.textContent = '';
  try {
    if (changing) {
      if (pass.value.length < 15 || pass.value !== confirmPass.value || pass.value === previous)
        throw Error('Choose a new password of at least 15 characters and enter it twice.');
      const salt = hex(crypto.getRandomValues(new Uint8Array(16)));
      await post('/auth/change', { salt, proof: await proof(pass.value, salt) });
      location.replace('/desk');
      return;
    }
    const username = user.value.trim(),
      { salt } = await post('/auth/salt', { username });
    const result = await post('/auth/sign-in', { username, proof: await proof(pass.value, salt) });
    if (result.changeRequired) {
      previous = pass.value;
      changeScreen();
    } else location.replace('/desk');
  } catch (error) {
    notice.textContent = error.message;
  } finally {
    button.disabled = false;
  }
});
fetch('/api/session', { cache: 'no-store' })
  .then((r) => r.json())
  .then((s) => {
    if (s.signedIn) {
      if (s.changeRequired) changeScreen();
      else location.replace('/desk');
    }
  })
  .catch(() => {});
