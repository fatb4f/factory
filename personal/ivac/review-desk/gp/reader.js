$('signout').onclick = async () => {
  const r = await fetch('/auth/logout', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: '{}',
  });
  if (r.ok) location.replace('/');
  else setNotice('Sign-out failed. Please try again.');
};
window.addEventListener('pageshow', (e) => {
  if (e.persisted) location.reload();
});
(async () => {
  const r = await fetch('/api/packet', { cache: 'no-store' });
  if (r.status === 403) {
    location.replace('/');
    return;
  }
  if (!r.ok) throw Error('The reading copy is temporarily unavailable.');
  const p = await r.json();
  usePack(p);
  $('snapshot-label').textContent = p.label;
})().catch((e) => setNotice(e.message));
