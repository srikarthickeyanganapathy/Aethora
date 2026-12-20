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

// A silent illustration using the examples below. No microphone access.
const sample = document.querySelector('.voice-demo');
const pauseDemo = sample.querySelector('button');
const phrases = [...document.querySelectorAll('.examples div')];
const motion = matchMedia('(prefers-reduced-motion: reduce)');
let stopped = motion.matches;
let visible = false;
let timer;
let index = 0;
for (const [i, height] of [16,32,46,28,38,19,30,46,24,36,16].entries()) {
  const bar = document.createElement('i');
  bar.style.height = height + 'px';
  bar.style.setProperty('--beat', -i * .19 + 's');
  sample.querySelector('.wave').append(bar);
}
function showPhrase() {
  const phrase = phrases[index];
  const words = phrase.querySelector('b');
  const label = sample.querySelector('strong');
  label.lang = words.lang || 'en';
  label.textContent = words.textContent;
  const result = sample.querySelector('.outcome');
  result.textContent = phrase.querySelector('span').textContent;
  if (!motion.matches && visible) {
    for (const [i, part] of [label, result].entries()) {
      part.animate([{ opacity: 0, translate: '0 8px' }, { opacity: 1, translate: '0 0' }],
        { duration: 420, delay: i * 160, easing: 'ease-out', fill: 'backwards' });
    }
  }
}
function updateDemo() {
  clearInterval(timer);
  const running = visible && !stopped && !document.hidden;
  sample.classList.toggle('running', running);
  pauseDemo.setAttribute('aria-label', stopped ? 'Play voice demo' : 'Pause voice demo');
  pauseDemo.querySelector('path').setAttribute('d', stopped ? 'M6 3l15 9-15 9z' : 'M6 4h4v16H6zm8 0h4v16h-4z');
  if (running) timer = setInterval(() => {
    index = (index + 1) % phrases.length;
    showPhrase();
  }, 3400);
}
pauseDemo.addEventListener('click', () => { stopped = !stopped; updateDemo(); });
motion.addEventListener('change', () => { stopped = motion.matches; updateDemo(); });
document.addEventListener('visibilitychange', updateDemo);
showPhrase();
sample.hidden = false;
new IntersectionObserver(([entry]) => {
  visible = entry.isIntersecting;
  updateDemo();
}).observe(sample);
