const state = { file: null, previewUrl: null, result: null, gallery: [] };
const $ = (id) => document.getElementById(id);
const refs = {
  fileInput: $('fileInput'), fileName: $('fileName'), dropzone: $('dropzone'), contextToggle: $('contextToggle'), contextBody: $('contextBody'), patientContext: $('patientContext'), analyzeBtn: $('analyzeBtn'), demoBtn: $('demoBtn'), galleryToggle: $('galleryToggle'), galleryBody: $('galleryBody'), galleryList: $('galleryList'), results: $('results'), newAnalysisBtn: $('newAnalysisBtn'), galleryBadge: $('galleryBadge'), dicomBadge: $('dicomBadge'), previewImage: $('previewImage'), previewEmpty: $('previewEmpty'), demoFlag: $('demoFlag'), findingsList: $('findingsList'), reportToggle: $('reportToggle'), reportBody: $('reportBody'), reportChevron: $('reportChevron'), disclaimer: $('disclaimer')
};
const setHidden = (node, hidden) => node.classList.toggle('hidden', hidden);

function renderFindings(conditions) {
  refs.findingsList.innerHTML = '';
  if (!conditions || !conditions.length) {
    refs.findingsList.innerHTML = '<div class="finding">No significant findings detected</div>';
    return;
  }
  const colors = { high: '#ef4444', medium: '#f59e0b', low: '#14b8a6' };
  conditions.forEach((c) => {
    const div = document.createElement('div');
    div.className = 'finding';
    div.innerHTML = `<div class="top"><strong>${c.condition}</strong><span>${c.positive ? 'POSITIVE' : ''} ${c.confidence.toFixed(1)}%</span></div><div class="bar"><div style="width:${Math.min(c.confidence, 100)}%;background:${colors[c.severity]}"></div></div>`;
    refs.findingsList.appendChild(div);
  });
}

function renderReport(report) {
  refs.reportBody.innerHTML = '';
  ['findings', 'impression', 'recommendations'].forEach((key) => {
    if (!report?.[key]) return;
    const section = document.createElement('div');
    section.className = `report-section ${key}`;
    section.innerHTML = `<h3>${key}</h3><div>${report[key]}</div>`;
    refs.reportBody.appendChild(section);
  });
}

function showResult(data) {
  state.result = data;
  setHidden(refs.results, false);
  setHidden(refs.galleryBadge, !data.gallery_item);
  setHidden(refs.dicomBadge, !data.is_dicom);
  setHidden(refs.demoFlag, !data.demo);
  setHidden(refs.previewEmpty, !!data.image_b64);
  refs.previewImage.src = data.image_b64 ? `data:${data.image_mime || 'image/jpeg'};base64,${data.image_b64}` : '';
  refs.previewImage.style.display = data.image_b64 ? 'block' : 'none';
  if (data.gallery_item) refs.galleryBadge.textContent = `Gallery case: ${data.gallery_item.title} · ${data.gallery_item.condition}`;
  refs.disclaimer.textContent = data.disclaimer || '';
  renderFindings(data.conditions || []);
  renderReport(data.report || {});
  refs.results.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

async function api(path, options = {}) {
  const res = await fetch(path, options);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || body.error || 'Request failed');
  }
  return res.json();
}

async function uploadAnalyze(file, context) {
  const form = new FormData();
  form.append('file', file);
  form.append('patient_context', context || '');
  const res = await fetch('/api/cxr/analyze', { method: 'POST', body: form });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || body.error || 'Analysis failed');
  }
  return res.json();
}

function setFile(file) {
  state.file = file;
  refs.fileName.textContent = file ? file.name : '';
  if (state.previewUrl) URL.revokeObjectURL(state.previewUrl);
  state.previewUrl = file && file.type.startsWith('image/') ? URL.createObjectURL(file) : null;
}

async function loadGallery() {
  if (state.gallery.length) return;
  const data = await api('/api/cxr/gallery');
  state.gallery = data.xrays || [];
  refs.galleryList.innerHTML = '';
  data.xrays.forEach((x) => {
    const row = document.createElement('div');
    row.className = 'gallery-item';
    row.innerHTML = `<div class="gallery-thumb">${x.thumbnailUrl ? `<img src="${x.thumbnailUrl}" alt="${x.title}">` : '<div style="display:grid;place-items:center;width:100%;height:100%;color:#64748b;">CXR</div>'}</div><div class="gallery-meta"><h3>${x.title}</h3><p>${x.description}</p><div class="gallery-tag">${x.condition}</div></div><div class="gallery-actions">${x.thumbnailUrl ? `<button class="small-btn" data-download="${x.id}">Download</button>` : ''}<button class="small-btn primary" data-analyze="${x.id}">Analyse</button></div>`;
    refs.galleryList.appendChild(row);
  });
  refs.galleryList.querySelectorAll('[data-download]').forEach((btn) => btn.addEventListener('click', (e) => {
    const id = e.currentTarget.getAttribute('data-download');
    window.open(`/api/cxr/gallery/download/${id}`, '_blank');
  }));
  refs.galleryList.querySelectorAll('[data-analyze]').forEach((btn) => btn.addEventListener('click', async (e) => {
    const id = e.currentTarget.getAttribute('data-analyze');
    const data = await api(`/api/cxr/gallery/analyze/${id}`, { method: 'POST' });
    showResult(data);
  }));
}

refs.contextToggle.addEventListener('click', () => refs.contextBody.classList.toggle('hidden'));
refs.reportToggle.addEventListener('click', () => { const hidden = refs.reportBody.classList.toggle('hidden'); refs.reportChevron.textContent = hidden ? '▾' : '▴'; });
refs.galleryToggle.addEventListener('click', async () => { const opening = refs.galleryBody.classList.contains('hidden'); refs.galleryBody.classList.toggle('hidden'); if (opening) await loadGallery(); });
refs.fileInput.addEventListener('change', (e) => { const f = e.target.files && e.target.files[0]; if (f) setFile(f); });
refs.dropzone.addEventListener('dragover', (e) => { e.preventDefault(); refs.dropzone.classList.add('dragover'); });
refs.dropzone.addEventListener('dragleave', () => refs.dropzone.classList.remove('dragover'));
refs.dropzone.addEventListener('drop', (e) => { e.preventDefault(); refs.dropzone.classList.remove('dragover'); const f = e.dataTransfer.files[0]; if (f) setFile(f); });
refs.analyzeBtn.addEventListener('click', async () => { if (!state.file) { alert('Please select a file'); return; } try { const data = await uploadAnalyze(state.file, refs.patientContext.value); showResult(data); } catch (e) { alert('Error: ' + e.message); } });
refs.demoBtn.addEventListener('click', async () => { try { const data = await api('/api/cxr/sample'); data.demo = true; showResult(data); } catch (e) { alert('Error loading demo: ' + e.message); } });
refs.newAnalysisBtn.addEventListener('click', () => { setHidden(refs.results, true); state.result = null; refs.fileInput.value = ''; setFile(null); refs.patientContext.value = ''; refs.galleryBadge.textContent = ''; refs.previewImage.src = ''; refs.previewImage.style.display = 'none'; setHidden(refs.previewEmpty, true); });
setHidden(refs.results, true);
