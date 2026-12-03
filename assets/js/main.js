/* Язык — без сборки и без fetch: словарь лежит в window.I18N (i18n.js).
   Работает по file:// — только DOM API + localStorage в try/catch.
   Тема одна (тёмная, из tokens.css): переключателя и localStorage-ключа темы нет. */
(function () {
  'use strict';

  var LANG_KEY = 'portfolio.lang';
  var DEFAULT_LANG = 'ru';
  var LANGS = ['ru', 'en'];

  /* --- storage ---------------------------------------------------------- */

  function readStored(key, allowed) {
    try {
      var saved = window.localStorage.getItem(key);
      return allowed.indexOf(saved) !== -1 ? saved : null;
    } catch (e) {
      return null;
    }
  }

  function store(key, value) {
    try {
      window.localStorage.setItem(key, value);
    } catch (e) {
      /* приватный режим или file:// с запретом storage — просто игнорируем */
    }
  }

  /* --- dictionary ------------------------------------------------------- */

  function pageId() {
    return (document.body && document.body.getAttribute('data-page')) || '';
  }

  function dictionary(lang) {
    var i18n = window.I18N || {};
    var page = i18n[pageId()] || {};
    return page[lang] || {};
  }

  function currentLang() {
    return document.documentElement.getAttribute('data-lang') === 'en' ? 'en' : DEFAULT_LANG;
  }

  /* --- language --------------------------------------------------------- */

  function applyLang(lang) {
    var dict = dictionary(lang);
    var nodes = document.querySelectorAll('[data-i18n]');
    var labelled = document.querySelectorAll('[data-i18n-aria-label]');
    var i;
    var key;
    var node;

    for (i = 0; i < nodes.length; i++) {
      node = nodes[i];
      key = node.getAttribute('data-i18n');
      if (key && Object.prototype.hasOwnProperty.call(dict, key)) {
        node.textContent = dict[key];
      }
    }

    /* aria-label нельзя перезаписывать через textContent: у nav и кнопок
       он приходит из отдельного атрибута. */
    for (i = 0; i < labelled.length; i++) {
      node = labelled[i];
      key = node.getAttribute('data-i18n-aria-label');
      if (key && Object.prototype.hasOwnProperty.call(dict, key)) {
        node.setAttribute('aria-label', dict[key]);
      }
    }

    document.documentElement.setAttribute('lang', lang);
    document.documentElement.setAttribute('data-lang', lang);

    var toggle = document.getElementById('langToggle');
    if (toggle) {
      /* в русском режиме кнопка показывает EN и наоборот */
      toggle.textContent = lang === 'ru' ? 'EN' : 'RU';
      toggle.setAttribute('lang', lang === 'ru' ? 'en' : 'ru');
      toggle.setAttribute('aria-label', lang === 'ru' ? 'Switch to English' : 'Переключить на русский');
    }

    announce('langchange', { lang: lang });
  }

  /* Событие для motion.js: после смены языка тексты другие, поэтому
     заголовок-морф и стримы нужно пересобрать. */
  function announce(name, detail) {
    var event;
    try {
      event = new CustomEvent(name, { detail: detail });
    } catch (e) {
      return;
    }
    document.dispatchEvent(event);
  }

  /* --- init ------------------------------------------------------------- */

  function init() {
    var lang = readStored(LANG_KEY, LANGS) || DEFAULT_LANG;

    applyLang(lang);

    var langToggle = document.getElementById('langToggle');
    if (langToggle) {
      langToggle.addEventListener('click', function () {
        var next = currentLang() === 'ru' ? 'en' : 'ru';
        applyLang(next);
        store(LANG_KEY, next);
      });
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
