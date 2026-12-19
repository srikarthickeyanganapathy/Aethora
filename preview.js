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
