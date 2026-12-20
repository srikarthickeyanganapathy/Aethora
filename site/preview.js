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
  if (phone.getAttribute('src') === button.dataset.image) return;
  phone.src = button.dataset.image;
  if (matchMedia('(prefers-reduced-motion: no-preference)').matches) {
    phone.animate([{ opacity: .3, translate: '0 8px' }, { opacity: 1, translate: '0 0' }], { duration: 280, easing: 'ease-out' });
  }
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

const installation = document.querySelector('#installation');
function revealWarning() {
  installation.open = true;
}
document.querySelector('a[href="#installation"]').addEventListener('click', revealWarning);
function checkFragment() {
  if (location.hash === '#installation') {
    revealWarning();
    installation.scrollIntoView();
  }
}
window.addEventListener('hashchange', checkFragment);
checkFragment();

// Content stays visible without JavaScript or when motion is disabled.
if ('IntersectionObserver' in window && matchMedia('(prefers-reduced-motion: no-preference)').matches) {
    const entrances = new IntersectionObserver(entries => {
        for (const entry of entries) {
            if (!entry.isIntersecting) continue;
            entrances.unobserve(entry.target);
            if (entry.boundingClientRect.top > 0 && !entry.target.matches(':focus-within')) {
                entry.target.classList.add('enter');
            }
        }
    }, { threshold: 0.08 });
    document.querySelectorAll('.highlights article, .guide h2, .voice, #setup li, #questions h2').forEach(item => entrances.observe(item));
}
