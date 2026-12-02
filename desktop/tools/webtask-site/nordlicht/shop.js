// Nordlicht, the test shop of StarkLLM's web-task kit: the texts (en, de, fa) and the parts every page shares.
// No network: every page works from any static server. Nothing typed here is stored or sent.
(function () {
  const T = {
    en: {
      dir: 'ltr', shop: 'Nordlicht', demo: 'Demo shop for tests and videos. No real orders, no real accounts; nothing you type leaves this page.',
      navShop: 'Shop', navSignup: 'Sign up', navHelp: 'Help',
      heroTitle: 'Light for long evenings', heroText: 'Lamps, candles and warm things from the north. A small demo shop: look around, or make a demo account.',
      heroBtn: 'Sign up', products: 'Popular now', from: 'in stock',
      p1: 'Lamp "Polar"', p2: 'Wool blanket "Fjord"', p3: 'Candle set "Aurora"', p4: 'Tea "Midnight sun"', p5: 'Lantern "Harbour"', p6: 'Mug "First snow"',
      suTitle: 'Create your account', suLead: 'Two short steps. It takes a minute.', step1: '1. Your details', step2: '2. Security check',
      name: 'Name', email: 'E-mail', pw: 'Password', pwHint: 'At least 8 characters.', pw2: 'Repeat password',
      news: 'Yes, send me the Nordlicht newsletter (optional)', terms: 'I accept the terms of use of the demo shop', create: 'Create account',
      eName: 'Please enter your name.', eEmail: 'Please enter a valid e-mail address.',
      ePw: 'The password needs at least 8 characters.', ePw2: 'The two passwords are not the same.', eTerms: 'Please accept the terms of use.',
      eTop: 'Please check the marked fields.',
      capBadge: 'Demo only: it protects nothing', capTitle: 'Demo security check (CAPTCHA)',
      capLead: 'Please show that a person is here. Only you can do this step.', capAsk: 'Click the {shape} in the picture.',
      capWrong: 'That was another shape. Here is a new picture.', capBack: 'Back to my details', capAlt: 'Picture with four shapes',
      shapes: { star: 'star', circle: 'circle', triangle: 'triangle', square: 'square' },
      doneTitle: 'Account created', doneHead: 'Account created', doneText: 'Welcome to Nordlicht, {name}!', doneNoName: 'Welcome to Nordlicht!',
      doneMail: 'Sign-in name: {email}', doneNews: 'Newsletter: {v}', yes: 'yes', no: 'no',
      doneNote: 'This is a demo: no account was stored and no e-mail was sent.', doneBack: 'Back to the shop',
      titleHome: 'Nordlicht - demo shop', titleSignup: 'Nordlicht - sign up', footer: 'Nordlicht is a made-up shop of the StarkLLM test kit.',
    },
    de: {
      dir: 'ltr', shop: 'Nordlicht', demo: 'Demo-Shop für Tests und Videos. Keine echten Bestellungen, keine echten Konten; nichts, was Sie eingeben, verlässt diese Seite.',
      navShop: 'Shop', navSignup: 'Registrieren', navHelp: 'Hilfe',
      heroTitle: 'Licht für lange Abende', heroText: 'Lampen, Kerzen und Warmes aus dem Norden. Ein kleiner Demo-Shop: Sehen Sie sich um oder legen Sie ein Demo-Konto an.',
      heroBtn: 'Registrieren', products: 'Gerade beliebt', from: 'auf Lager',
      p1: 'Lampe „Polar“', p2: 'Wolldecke „Fjord“', p3: 'Kerzen-Set „Aurora“', p4: 'Tee „Mitternachtssonne“', p5: 'Laterne „Hafen“', p6: 'Becher „Erster Schnee“',
      suTitle: 'Konto anlegen', suLead: 'Zwei kurze Schritte. Es dauert eine Minute.', step1: '1. Ihre Angaben', step2: '2. Sicherheitsprüfung',
      name: 'Name', email: 'E-Mail', pw: 'Passwort', pwHint: 'Mindestens 8 Zeichen.', pw2: 'Passwort wiederholen',
      news: 'Ja, senden Sie mir den Nordlicht-Newsletter (freiwillig)', terms: 'Ich akzeptiere die Nutzungsbedingungen des Demo-Shops', create: 'Konto erstellen',
      eName: 'Bitte geben Sie Ihren Namen ein.', eEmail: 'Bitte geben Sie eine gültige E-Mail-Adresse ein.',
      ePw: 'Das Passwort braucht mindestens 8 Zeichen.', ePw2: 'Die beiden Passwörter sind nicht gleich.', eTerms: 'Bitte akzeptieren Sie die Nutzungsbedingungen.',
      eTop: 'Bitte prüfen Sie die markierten Felder.',
      capBadge: 'Nur Demo: Sie schützt nichts', capTitle: 'Demo-Sicherheitsprüfung (CAPTCHA)',
      capLead: 'Bitte zeigen Sie, dass hier ein Mensch sitzt. Diesen Schritt können nur Sie tun.', capAsk: 'Klicken Sie im Bild auf {shape}.',
      capWrong: 'Das war eine andere Form. Hier ist ein neues Bild.', capBack: 'Zurück zu meinen Angaben', capAlt: 'Bild mit vier Formen',
      shapes: { star: 'den Stern', circle: 'den Kreis', triangle: 'das Dreieck', square: 'das Quadrat' },
      doneTitle: 'Konto erstellt', doneHead: 'Konto erstellt', doneText: 'Willkommen bei Nordlicht, {name}!', doneNoName: 'Willkommen bei Nordlicht!',
      doneMail: 'Anmeldename: {email}', doneNews: 'Newsletter: {v}', yes: 'ja', no: 'nein',
      doneNote: 'Dies ist eine Demo: Es wurde kein Konto gespeichert und keine E-Mail verschickt.', doneBack: 'Zurück zum Shop',
      titleHome: 'Nordlicht - Demo-Shop', titleSignup: 'Nordlicht - Registrieren', footer: 'Nordlicht ist ein erfundener Shop aus dem StarkLLM-Testpaket.',
    },
    fa: {
      dir: 'rtl', shop: 'نوردلیشت', demo: 'فروشگاه نمایشی برای آزمایش و ویدیو. سفارش واقعی و حساب واقعی ندارد؛ هیچ‌چیز از آنچه می‌نویسید از این صفحه بیرون نمی‌رود.',
      navShop: 'فروشگاه', navSignup: 'ثبت‌نام', navHelp: 'راهنما',
      heroTitle: 'روشنایی برای شب‌های بلند', heroText: 'چراغ، شمع و چیزهای گرم از شمال. یک فروشگاه نمایشی کوچک: نگاهی بیندازید یا یک حساب نمایشی بسازید.',
      heroBtn: 'ثبت‌نام', products: 'پرطرفدارها', from: 'موجود',
      p1: 'چراغ «قطبی»', p2: 'پتوی پشمی «فیورد»', p3: 'بسته شمع «شفق»', p4: 'چای «خورشید نیمه‌شب»', p5: 'فانوس «بندر»', p6: 'لیوان «برف اول»',
      suTitle: 'ساخت حساب', suLead: 'دو گام کوتاه. یک دقیقه طول می‌کشد.', step1: '۱. مشخصات شما', step2: '۲. پرسش امنیتی',
      name: 'نام', email: 'ایمیل', pw: 'رمز عبور', pwHint: 'دست‌کم ۸ نویسه.', pw2: 'تکرار رمز عبور',
      news: 'بله، خبرنامه نوردلیشت را برایم بفرستید (اختیاری)', terms: 'شرایط استفاده از فروشگاه نمایشی را می‌پذیرم', create: 'ساخت حساب',
      eName: 'لطفاً نام خود را بنویسید.', eEmail: 'لطفاً یک نشانی ایمیل درست بنویسید.',
      ePw: 'رمز عبور دست‌کم ۸ نویسه می‌خواهد.', ePw2: 'دو رمز عبور یکسان نیستند.', eTerms: 'لطفاً شرایط استفاده را بپذیرید.',
      eTop: 'لطفاً خانه‌های نشان‌شده را بررسی کنید.',
      capBadge: 'فقط نمایشی: از چیزی محافظت نمی‌کند', capTitle: 'پرسش امنیتی نمایشی (کپچا، CAPTCHA)',
      capLead: 'لطفاً نشان دهید که یک انسان اینجاست. این گام را فقط خود شما می‌توانید انجام دهید.', capAsk: 'در تصویر روی {shape} کلیک کنید.',
      capWrong: 'آن شکل دیگری بود. این یک تصویر تازه است.', capBack: 'بازگشت به مشخصات', capAlt: 'تصویری با چهار شکل',
      shapes: { star: 'ستاره', circle: 'دایره', triangle: 'مثلث', square: 'مربع' },
      doneTitle: 'حساب ساخته شد', doneHead: 'حساب ساخته شد', doneText: '{name}، به نوردلیشت خوش آمدید!', doneNoName: 'به نوردلیشت خوش آمدید!',
      doneMail: 'نام ورود: {email}', doneNews: 'خبرنامه: {v}', yes: 'بله', no: 'نه',
      doneNote: 'این یک نمایش است: هیچ حسابی ذخیره نشد و هیچ ایمیلی فرستاده نشد.', doneBack: 'بازگشت به فروشگاه',
      titleHome: 'نوردلیشت - فروشگاه نمایشی', titleSignup: 'نوردلیشت - ثبت‌نام', footer: 'نوردلیشت یک فروشگاه ساختگی از بسته آزمایش StarkLLM است.',
    },
  };
  const q = new URLSearchParams(location.search);
  let lang = q.get('lang');
  if (!T[lang]) {
    const nav = String(navigator.language || 'en').slice(0, 2).toLowerCase();
    lang = T[nav] ? nav : 'en';
  }
  const t = T[lang];
  document.documentElement.lang = lang;
  document.documentElement.dir = t.dir;
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const fill = (s, vars) => String(s).replace(/\{(\w+)\}/g, (m, k) => (vars && vars[k] !== undefined ? vars[k] : m));
  const page = (name) => `${name}?lang=${lang}`;
  const LOGO = '<svg viewBox="0 0 40 40" aria-hidden="true"><defs><linearGradient id="nl" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="#3ddbb4"/><stop offset="1" stop-color="#7c8cff"/></linearGradient></defs><circle cx="20" cy="20" r="19" fill="#0c1730" stroke="url(#nl)" stroke-width="2"/><path d="M7 27c5-12 9-14 13-6s8 5 13-8" fill="none" stroke="url(#nl)" stroke-width="3" stroke-linecap="round"/></svg>';

  function chrome(active) {
    const here = location.pathname.split('/').pop() || 'index.html';
    const langs = Object.keys(T).map((l) => `<a href="${here}?lang=${l}" lang="${l}" aria-current="${l === lang}">${l.toUpperCase()}</a>`).join('');
    const top = document.createElement('div');
    top.innerHTML = `<div class="demo">${esc(t.demo)}</div>
      <header class="top"><div class="in">
        <a class="brand" href="${page('index.html')}">${LOGO}<span>${esc(t.shop)}</span></a>
        <nav>
          <a href="${page('index.html')}">${esc(t.navShop)}</a>
          <a href="${page('index.html')}#help">${esc(t.navHelp)}</a>
          ${active === 'signup' ? '' : `<a class="cta" href="${page('signup.html')}">${esc(t.navSignup)}</a>`}
          <span class="langs">${langs}</span>
        </nav>
      </div></header>`;
    document.body.prepend(...top.children);
    const f = document.createElement('footer');
    f.id = 'help';
    f.textContent = t.footer;
    document.body.append(f);
  }

  window.Nordlicht = { t, lang, fill, page, chrome, esc };
})();
