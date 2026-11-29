const puppeteer = require('puppeteer');

(async () => {
  const browser = await puppeteer.launch({
    headless: 'new',
    args: ['--no-sandbox', '--disable-setuid-sandbox', '--disable-dev-shm-usage']
  });
  
  const page = await browser.newPage();
  
  // Listen for console messages from the page
  page.on('console', msg => {
    if (msg.text().includes('Web Speech API Capability Results:')) {
      // Don't log this one, it's not useful
    }
  });
  
  // Navigate to the capability test page
  await page.goto('file:///D:/vam%20ai%20agency/frontend/speech-capability-test.html', {
    waitUntil: 'networkidle2'
  });
  
  // Wait for voices to load
  await page.evaluate(() => {
    return new Promise((resolve) => {
      if (window.speechSynthesis.getVoices().length > 0) {
        resolve();
      } else {
        window.speechSynthesis.onvoiceschanged = () => resolve();
        setTimeout(() => resolve(), 5000); // timeout after 5 seconds
      }
    });
  });
  
  // Get the results from the page
  const results = await page.evaluate(() => {
    // Re-run the detection logic and return results
    const results = [];
    
    function log(label, value, detail) {
      results.push({ label, value: !!value, detail: detail || '' });
    }
    
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    const SpeechSynthesis = window.speechSynthesis;
    
    log('SpeechRecognition available', !!SpeechRecognition, SpeechRecognition ? 'Constructor found' : 'Not available');
    log('SpeechSynthesis available', !!SpeechSynthesis, SpeechSynthesis ? 'window.speechSynthesis found' : 'Not available');
    
    if (SpeechRecognition) {
      try {
        const rec = new SpeechRecognition();
        log('Recognition instance creation', true, 'new SpeechRecognition() succeeded');
        
        const testLangs = ['en-US', 'en-IN', 'hi-IN'];
        testLangs.forEach(lang => {
          try {
            rec.lang = lang;
            const actual = rec.lang;
            const supported = actual.startsWith(lang.split('-')[0]) || actual === lang;
            log(`Recognition lang ${lang}`, supported, `set=${lang}, actual=${actual}`);
          } catch(e) {
            log(`Recognition lang ${lang}`, false, e.message);
          }
        });
        
        log('continuous property', 'continuous' in rec, '');
        log('interimResults property', 'interimResults' in rec, '');
        log('maxAlternatives property', 'maxAlternatives' in rec, '');
        log('lang property', 'lang' in rec, '');
        log('onresult event', 'onresult' in rec, '');
        log('onerror event', 'onerror' in rec, '');
        log('onend event', 'onend' in rec, '');
        log('onsoundstart event', 'onsoundstart' in rec, '');
        log('onspeechstart event', 'onspeechstart' in rec, '');
        log('onspeechend event', 'onspeechend' in rec, '');
        log('onaudiostart event', 'onaudiostart' in rec, '');
        log('onaudioend event', 'onaudioend' in rec, '');
        log('start method', typeof rec.start === 'function', '');
        log('stop method', typeof rec.stop === 'function', '');
        log('abort method', typeof rec.abort === 'function', '');
        
        rec.abort();
      } catch(e) {
        log('Recognition instance creation', false, e.message);
      }
    }
    
    if (SpeechSynthesis) {
      try {
        const voices = SpeechSynthesis.getVoices();
        log('Synthesis voices available', voices.length > 0, `${voices.length} voices found`);
        
        voices.forEach((v, i) => {
          log(`Voice ${i}: ${v.name}`, true, `lang=${v.lang}, localService=${v.localService}, default=${v.default}`);
        });
        
        const hindiVoices = voices.filter(v => v.lang.startsWith('hi'));
        const englishVoices = voices.filter(v => v.lang.startsWith('en'));
        log('Hindi voices found', hindiVoices.length > 0, `${hindiVoices.length} Hindi voices`);
        log('English voices found', englishVoices.length > 0, `${englishVoices.length} English voices`);
        
        log('speak method', typeof SpeechSynthesis.speak === 'function', '');
        log('cancel method', typeof SpeechSynthesis.cancel === 'function', '');
        log('pause method', typeof SpeechSynthesis.pause === 'function', '');
        log('resume method', typeof SpeechSynthesis.resume === 'function', '');
        log('getVoices method', typeof SpeechSynthesis.getVoices === 'function', '');
        log('onvoiceschanged event', 'onvoiceschanged' in SpeechSynthesis, '');
        
        try {
          const utt = new SpeechSynthesisUtterance('test');
          log('Utterance creation', true, 'new SpeechSynthesisUtterance() succeeded');
          log('Utterance.lang property', 'lang' in utt, '');
          log('Utterance.text property', 'text' in utt, '');
          log('Utterance.rate property', 'rate' in utt, '');
          log('Utterance.pitch property', 'pitch' in utt, '');
          log('Utterance.volume property', 'volume' in utt, '');
          log('Utterance.voice property', 'voice' in utt, '');
          log('Utterance.onstart event', 'onstart' in utt, '');
          log('Utterance.onend event', 'onend' in utt, '');
          log('Utterance.onerror event', 'onerror' in utt, '');
        } catch(e) {
          log('Utterance creation', false, e.message);
        }
      } catch(e) {
        log('Synthesis voices', false, e.message);
      }
    }
    
    if (SpeechRecognition) {
      try {
        const rec = new SpeechRecognition();
        log('processLocally property', 'processLocally' in rec, 'Chrome 73+ offline recognition');
        rec.abort();
      } catch(e) {
        log('processLocally property', false, e.message);
      }
    }
    
    if (navigator.permissions) {
      log('Permissions API', true, 'navigator.permissions available');
    } else {
      log('Permissions API', false, 'navigator.permissions not available');
    }
    
    if (navigator.mediaDevices) {
      log('mediaDevices.getUserMedia', true, 'navigator.mediaDevices.getUserMedia available');
    } else {
      log('mediaDevices.getUserMedia', false, 'Not available');
    }
    
    return results;
  });
  
  console.log('\n=== WEB SPEECH API CAPABILITY RESULTS ===\n');
  results.forEach(r => {
    const status = r.value ? 'PASS' : 'FAIL';
    console.log(`[${status}] ${r.label}${r.detail ? ' - ' + r.detail : ''}`);
  });
  
  const total = results.length;
  const passed = results.filter(r => r.value === true).length;
  const failed = results.filter(r => r.value === false).length;
  
  console.log(`\n=== SUMMARY: ${passed}/${total} passed, ${failed} failed ===\n`);
  
  await browser.close();
})().catch(err => {
  console.error('Error:', err);
  process.exit(1);
});
