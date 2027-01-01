/* opens and closes the index. the links are in each page's html, so search engines can read them */
(function () {
  var menu = document.getElementById('mj-menu'), open = document.querySelector('.mj-open');
  if (!menu || !open) return;
  var here = location.pathname.replace(/index\.html$/, '').replace(/^\/cv(\.html|\/)$/, '/cv');
  menu.querySelectorAll('nav a').forEach(function (a) { if (a.getAttribute('href') === here) a.setAttribute('aria-current', 'page'); });
  open.addEventListener('click', function () { menu.showModal(); menu.scrollTop = 0; });
  menu.addEventListener('click', function (e) { if (e.target.closest('a, .mj-close')) menu.close(); });
})();
