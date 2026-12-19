const downloads = document.querySelector('.buttons');
if (navigator.userAgentData?.platform === 'Android' || /Android/i.test(navigator.userAgent)) {
  downloads.prepend(downloads.querySelector('a[href$=".apk"]'));
}

const controls = document.querySelector('.switch');
const phone = document.querySelector('.phone');
const remoteDescription = phone.alt;
controls.hidden = false;
controls.addEventListener('click', event => {
  const button = event.target.closest('button');
  if (!button) return;
  phone.src = button.dataset.image;
  phone.alt = phone.src.endsWith('remote.png') ? remoteDescription :
    'Trackpad screen with scrolling, mouse clicks and arrow keys';
  for (const item of controls.children) item.setAttribute('aria-pressed', String(item === button));
});

const dialog = document.querySelector('dialog');
document.querySelector('.preview').addEventListener('click', () => {
  const image = dialog.querySelector('img');
  image.src = phone.src;
  image.alt = phone.alt;
  dialog.showModal();
});
dialog.addEventListener('click', event => {
  if (event.target === dialog) dialog.close();
});
