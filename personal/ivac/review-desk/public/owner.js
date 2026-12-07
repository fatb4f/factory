async function refresh(prefer) {
  const response = await fetch('/api/snapshots', { cache: 'no-store' });
  if (!response.ok)
    throw Error(
      response.status === 403
        ? 'Sign in with the owner account to load the saved snapshots.'
        : 'The saved snapshots could not be opened.',
    );
  const list = await response.json(),
    select = $('snapshot');
  select.replaceChildren();
  if (!list.length) {
    select.add(new Option('No saved snapshots', ''));
    setNotice('Choose Import snapshot to open your first Review Desk export.');
    return;
  }
  for (const s of list) select.add(new Option(s.label + ' · ' + s.id.slice(0, 6), s.id));
  if (prefer && list.some((s) => s.id === prefer)) select.value = prefer;
  await switchPack(select.value);
}
let requestNumber = 0;
async function switchPack(id) {
  const seq = ++requestNumber;
  setNotice('Opening snapshot…');
  const response = await fetch('/api/snapshots/' + id, { cache: 'no-store' });
  if (!response.ok) throw Error('Could not open the selected snapshot.');
  const data = await response.json();
  if (seq !== requestNumber) return;
  usePack(data);
  state.active = id;
}
$('snapshot').onchange = async () => {
  try {
    await switchPack($('snapshot').value);
  } catch (e) {
    $('snapshot').value = state.active || '';
    setNotice(e.message);
  }
};
$('import').onchange = async (e) => {
  const input = e.target,
    file = input.files[0];
  if (!file) return;
  try {
    if (file.size > 30 * 1024 * 1024) throw Error('The snapshot exceeds the 30 MB limit.');
    const content = await file.text(),
      pack = JSON.parse(content);
    indexPack(pack);
    const response = await fetch('/api/snapshots', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: content,
    });
    if (!response.ok) throw Error('The snapshot could not be saved. Select the file again to retry.');
    const s = await response.json();
    await refresh(s.id);
  } catch (err) {
    setNotice(err.message);
  } finally {
    input.value = '';
  }
};
refresh().catch((e) => setNotice(e.message));
