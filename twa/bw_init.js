// Non-interactive driver for `bubblewrap init`.
// Feeds scripted answers to the interactive prompt layer.
const path = require('path');

const BUBBLEWRAP = 'C:\\tools\\node-v20.18.1-win-x64\\node_modules\\@bubblewrap\\cli';
const configMod = require(path.join(BUBBLEWRAP, 'dist', 'lib', 'config.js'));
const initMod = require(path.join(BUBBLEWRAP, 'dist', 'lib', 'cmds', 'init.js'));

const ARGS = {
  manifest: 'https://boris1985.pythonanywhere.com/manifest.json',
  directory: process.cwd(),
};

// Answers keyed by a substring of the prompt message (lowercased).
// Keys must match the real strings from bubblewrap strings.js.
const INPUTS = {
  'domain:': 'boris1985.pythonanywhere.com',
  'url path:': 'https://boris1985.pythonanywhere.com/',
  'application name:': 'Космические Шахматы',
  'short name:': 'КосмоШахматы',
  'application id:': 'com.boris1985.cosmicchess',
  'starting version code': '1',
  'splash screen color:': '#05051a',
  'status bar color:': '#05051a',
  'icon url:': 'https://boris1985.pythonanywhere.com/icon-512.png',
  'maskable icon url:': 'https://boris1985.pythonanywhere.com/icon-512.png',
  'monochrome icon url:': '',
  'key store location:': path.join(process.cwd(), 'android-keystore'),
  'key name:': 'android',
  'first and last names': 'Boris',
  'organizational unit': 'Cosmic Chess',
  'organization': 'Boris1985',
  'country': 'RU',
  'password for the key store:': 'cosmic2026play',
  'password for the key:': 'cosmic2026play',
};

const CONFIRMS = {
  'play billing': false,
  'geolocation': false,
  'app shortcuts': false,
  'do you want to create one now?': true,
  'create': true,
};

function findAnswer(table, message, fallback) {
  const m = String(message).toLowerCase();
  for (const key of Object.keys(table)) {
    if (m.includes(key.toLowerCase())) return table[key];
  }
  return fallback;
}

const prompt = {
  async printMessage(message) {
    console.log('[msg] ' + String(message).split('\n')[0]);
  },
  async promptInput(message, defaultValue, validateFunction) {
    const answer = findAnswer(INPUTS, message, defaultValue);
    if (validateFunction) {
      const res = await validateFunction(answer);
      if (res && typeof res.isError === 'function' && res.isError()) {
        throw new Error('Validation failed for "' + message + '": ' + res.value);
      }
      if (res && typeof res.unwrap === 'function') return res.unwrap();
    }
    console.log('[in ] ' + String(message).split('\n')[0] + ' => ' + answer);
    return answer;
  },
  async promptChoice(message, choices, defaultValue, validateFunction) {
    let answer = defaultValue;
    if (!choices.includes(answer)) answer = choices[0];
    console.log('[sel] ' + String(message).split('\n')[0] + ' => ' + answer);
    return answer;
  },
  async promptConfirm(message, defaultValue) {
    const answer = findAnswer(CONFIRMS, message, defaultValue);
    console.log('[yes] ' + String(message).split('\n')[0] + ' => ' + answer);
    return answer;
  },
  async promptPassword(message, validateFunction) {
    const answer = findAnswer(INPUTS, message, 'cosmic2026play');
    if (validateFunction) {
      const res = await validateFunction(answer);
      if (res && typeof res.isError === 'function' && res.isError()) {
        throw new Error('Password validation failed: ' + res.value);
      }
      if (res && typeof res.unwrap === 'function') return res.unwrap();
    }
    console.log('[pwd] ' + String(message).split('\n')[0] + ' => ********');
    return answer;
  },
};

(async () => {
  const config = await configMod.loadOrCreateConfig();
  const ok = await initMod.init(ARGS, config, prompt);
  console.log(ok ? 'INIT_OK' : 'INIT_FAIL');
  process.exit(ok ? 0 : 1);
})().catch((e) => {
  console.error('INIT_ERROR', e);
  process.exit(2);
});