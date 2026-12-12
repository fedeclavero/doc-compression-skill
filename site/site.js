const current = document.documentElement.lang;
const spanish = current === 'es';
const promptText = document.getElementById('message');
let preferred;
try { preferred = localStorage.getItem('docpress.lang'); } catch {}
for (const link of document.querySelectorAll('.langs a')) {
  link.addEventListener('click', () => {
    try { localStorage.setItem('docpress.lang', link.lang); } catch {}
  });
}
const language = navigator.languages?.[0] || navigator.language || 'en';
if (current === 'en' && (preferred === 'es' || (!preferred && /^es(-|$)/i.test(language))) && !location.search.includes('lang=en')) {
  location.replace(new URL(document.querySelector('link[hreflang="es"]').href).pathname + location.search + location.hash);
}
if (promptText) {
  if (!preferred && !spanish && !/^(en|es)(-|$)/i.test(language)) {
    const guide = document.querySelector('.prompt a').href;
    const messages = {
      pt: `Leia ${guide} e configure o DocPress com o Cli-craft no meu computador. Teste o exemplo e responda em português.`,
      fr: `Lis ${guide} et configure DocPress avec Cli-craft sur mon ordinateur. Teste l’exemple et réponds en français.`,
      de: `Lies ${guide} und richte DocPress mit Cli-craft auf meinem Computer ein. Teste das Beispiel und antworte auf Deutsch.`,
      it: `Leggi ${guide} e configura DocPress con Cli-craft sul mio computer. Prova l’esempio e rispondi in italiano.`,
      ja: `${guide} を読み、このパソコンに Cli-craft と DocPress を設定してください。サンプルを実行し、日本語で回答してください。`,
      zh: `请阅读 ${guide} ，在我的电脑上配置 DocPress 和 Cli-craft。运行示例并用中文回答。`
    };
    const translated = messages[language.split('-')[0]];
    if (translated) {
      promptText.textContent = translated;
      promptText.lang = language;
    } else try {
      const name = new Intl.DisplayNames(['en'], {type:'language'}).of(language);
      promptText.textContent = promptText.textContent.replace('English', name);
    } catch {}
  }
  const button = document.getElementById('copy');
  const label = button.querySelector('span');
  const original = label.textContent;
  button.hidden = false;
  button.onclick = async () => {
    try {
      await navigator.clipboard.writeText(promptText.textContent);
      label.textContent = spanish ? 'Copiado' : 'Copied';
      setTimeout(() => label.textContent = original, 2300);
    } catch {
      const range = document.createRange();
      range.selectNodeContents(promptText);
      window.getSelection().removeAllRanges();
      window.getSelection().addRange(range);
      label.textContent = spanish ? 'Copiá el texto seleccionado' : 'Copy selected text';
    }
  };
}
const search = document.querySelector('#filter');
if (search) {
  search.parentElement.hidden = false;
  search.oninput = () => {
    const query = search.value.trim().toLowerCase();
    const commands = document.querySelectorAll('.command');
    commands.forEach(item => item.hidden = !item.textContent.toLowerCase().includes(query));
    document.querySelector('#empty').hidden = !!document.querySelector('.command:not([hidden])');
  };
}
