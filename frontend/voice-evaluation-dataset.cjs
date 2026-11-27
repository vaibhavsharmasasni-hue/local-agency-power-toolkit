#!/usr/bin/env node
/**
 * Phase 2 — Hindi/Hinglish Intelligence Evaluation Dataset
 * 32 synthetic utterance test cases covering:
 * - Hindi and English
 * - Mixed Hindi-English sentences (Hinglish)
 * - Mid-conversation language switching
 * - Indian business terminology
 * - Employee counts
 * - Currency and pricing
 * - Customer objections
 * - Refusals and ambiguous statements
 *
 * NOTE: These are TEXT-based test utterances representing what would be spoken.
 * Actual audio recording requires microphone hardware and user permission.
 * Mock events are separated from real audio results.
 */

const fs = require('fs');
const path = require('path');

// Intent detection - mirrors backend app/api/v1/voice.py _detect_intent
function detectIntent(text) {
  const t = text.toLowerCase();

  // --- Escalation (checked first - highest priority) ---
  const escalation_words = [
    "escalat", "human", "manager", "supervisor", "speak to person",
    "मानव", "प्रबंधक", "एस्केलेट", "मानव अधिकारी", "सुपरवाइजर",
    "human se baat", "मानव से बात", "एस्केलेशन",
  ];
  if (escalation_words.some(w => t.includes(w))) {
    return "escalation";
  }

  // --- Objection (expensive, cost concerns - checked before negotiation) ---
  const objection_words = [
    "objection", "expensive", "cost too", "price too", "concern", "issue with", "problem with",
    "महंगा", "महंगी", "कीमत ज़्यादा", "दाम ज़्यादा", "बहुत महंगा", "बहुत महंगी",
    "costly", "बहुत costly", "अफोर्ड नहीं", "बजट से बाहर",
    "mehnga", "mehengi", "bahut mehnga", "bahut mehengi",
  ];
  if (objection_words.some(w => t.includes(w))) {
    return "objection";
  }

  // --- Negotiation (discount, price reduction) ---
  const negotiation_words = [
    "discount", "50%", "20%", "10%", "lower price", "better deal", "haggle",
    "छूट", "सस्ता", "कम दाम", "भाव कम", "off", "कमी",
    "negotiate", "बातचीत", "सौदेबाजी",
  ];
  if (negotiation_words.some(w => t.includes(w))) {
    return "negotiation";
  }

  // --- Proposal ---
  const proposal_words = [
    "proposal", "quote", "contract", "agreement", "document", "statement of work",
    "प्रस्ताव", "कोटेशन", "समझौता", "दस्तावेज",
    "banaiye", "बनाइए", "तैयार कर", "बनाओ",
  ];
  if (proposal_words.some(w => t.includes(w))) {
    return "proposal";
  }

  // --- Memory ---
  const memory_words = [
    "memory", "remember", "customer history", "previous interaction", "past conversation",
    "याद", "स्मृति", "रिकॉर्ड", "सेव कर", "सेव करो", "रख लो",
    "customer memory", "पिछली बातचीत", "पहले की बात",
  ];
  if (memory_words.some(w => t.includes(w))) {
    return "memory";
  }

  // --- Progression ---
  const progression_words = [
    "progress", "stage", "advance", "move forward", "next step", "close deal",
    "स्टेज", "आगे बढ़ाओ", "अगला कदम", "डील बंद कर",
    "स्टेज बदलो", "प्रगति", "आगे बढ़ना",
  ];
  if (progression_words.some(w => t.includes(w))) {
    return "progression";
  }

  // --- Matching ---
  const matching_words = [
    "match", "solution", "recommend", "solution matching", "match solution",
    "मैच", "समाधान", "सुझाव", "बेस्ट सोल्यूशन",
    "match karo", "मैच करो", "सॉल्यूशन ढूंढो",
  ];
  if (matching_words.some(w => t.includes(w))) {
    return "matching";
  }

  // --- Discovery (checked last - most generic) ---
  const discovery_words = [
    "discover", "requirement", "need", "problem", "challenge",
    "business situation", "current process", "discovery",
    "चाहिए", "ज़रूरत", "समस्या", "चुनौती",
    "business की स्थिति", "वर्तमान प्रक्रिया",
    "chahiye", "zarurat", "samasya", "chunauti",
    "payroll system", "payroll सिस्टम",
    "cost", "costs", "pricing", "budget",
  ];
  if (discovery_words.some(w => t.includes(w))) {
    return "discovery";
  }

  return "general";
}

function detectLanguage(text) {
  const hasDevanagari = /[\u0900-\u097F]/.test(text);
  const hinglishVocab = [
    "mujhe", "chahiye", "humare", "paas", "hain", "humein", "yeh", "bahut", "mehnga",
    "karni", "hai", "kya", "aap", "de", "sakte", "ke", "liye", "banaiye", "karo",
    "main", "ye", "nahi", "kar", "raha", "mein", "pata", "sochte", "achha", "ise",
    "humne", "kiya", "namaste", "dost", "shukriya"
  ];
  const words = text.toLowerCase().split(/[^a-zA-Z0-9\u0900-\u097F]+/).filter(Boolean);
  const hasHinglish = words.some(w => hinglishVocab.includes(w));
  const hasEnglish = /[a-zA-Z]/.test(text);

  if (hasDevanagari && hasEnglish) return "hinglish";
  if (hasDevanagari) return "hindi";
  if (hasHinglish && hasEnglish) return "hinglish";
  if (hasEnglish) return "english";
  return "unknown";
}

function _extract_all_numbers(text) {
  // Match any sequence of digits with optional commas (Indian or Western format)
  // Then strip commas and parse
  const pattern = /\d[\d,]*/g;
  const numbers = [];
  const seen = new Set();
  for (const m of text.matchAll(pattern)) {
    let val = m[0].replace(/,/g, '');
    try {
      const num = parseInt(val);
      if (!isNaN(num) && !seen.has(num)) {
        numbers.push(num);
        seen.add(num);
      }
    } catch(e) {}
  }
  return numbers;
}

function _extract_indian_currency(text) {
  const amounts = [];
  const seen = new Set();

  // Match any currency amount with optional commas (Indian or Western format)
  // Handles: ₹50,000, ₹1,00,000, Rs. 1,50,000, rupees 200000
  const currency_pattern = /(?:₹|rs\.?|rupees?)\s*[\d,]+(?:\.\d{2})?/gi;
  for (const m of text.matchAll(currency_pattern)) {
    let val = m[0].replace(/[₹rs\.\s]/gi, '').replace(/,/g, '').split('.')[0];
    try {
      const num = parseInt(val);
      if (!isNaN(num) && !seen.has(num)) {
        amounts.push(num);
        seen.add(num);
      }
    } catch(e) {}
  }

  return amounts;
}

// Test dataset: 32 utterances
const testCases = [
  // English utterances (1-10)
  { id: 1, text: "I need to discover customer requirements for a new payroll system", lang: 'english', expectedIntent: 'discovery', expectedNumbers: [], expectedCurrency: [] },
  { id: 2, text: "We need automated payroll for 100 employees with tax calculation and direct deposit", lang: 'english', expectedIntent: 'discovery', expectedNumbers: [100], expectedCurrency: [] },
  { id: 3, text: "Can you recommend a payroll solution for our business?", lang: 'english', expectedIntent: 'matching', expectedNumbers: [], expectedCurrency: [] },
  { id: 4, text: "What is the pricing for the payroll service?", lang: 'english', expectedIntent: 'discovery', expectedNumbers: [], expectedCurrency: [] },
  { id: 5, text: "This is too expensive compared to our current manual process", lang: 'english', expectedIntent: 'objection', expectedNumbers: [], expectedCurrency: [] },
  { id: 6, text: "Can you give us a 10% discount on the annual contract?", lang: 'english', expectedIntent: 'negotiation', expectedNumbers: [10], expectedCurrency: [] },
  { id: 7, text: "I need a 50% discount, this is mandatory for our budget", lang: 'english', expectedIntent: 'negotiation', expectedNumbers: [50], expectedCurrency: [] },
  { id: 8, text: "No, we are not interested in any payroll service at this time", lang: 'english', expectedIntent: 'general', expectedNumbers: [], expectedCurrency: [] },
  { id: 9, text: "I want to speak to a human manager about this", lang: 'english', expectedIntent: 'escalation', expectedNumbers: [], expectedCurrency: [] },
  { id: 10, text: "Create a proposal for the payroll automation project", lang: 'english', expectedIntent: 'proposal', expectedNumbers: [], expectedCurrency: [] },

  // Hindi utterances (Devanagari script) (11-15)
  { id: 11, text: "नमस्ते, मुझे पेरोल सिस्टम चाहिए", lang: 'hindi', expectedIntent: 'discovery', expectedNumbers: [], expectedCurrency: [] },
  { id: 12, text: "हमें 100 कर्मचारियों के लिए स्वचालित पेरोल चाहिए", lang: 'hindi', expectedIntent: 'discovery', expectedNumbers: [100], expectedCurrency: [] },
  { id: 13, text: "यह बहुत महंगा है", lang: 'hindi', expectedIntent: 'objection', expectedNumbers: [], expectedCurrency: [] },
  { id: 14, text: "मैं एक मानव प्रबंधक से बात करना चाहता हूं", lang: 'hindi', expectedIntent: 'escalation', expectedNumbers: [], expectedCurrency: [] },
  { id: 15, text: "कृपया एक प्रस्ताव बनाएं", lang: 'hindi', expectedIntent: 'proposal', expectedNumbers: [], expectedCurrency: [] },

  // Hinglish utterances (mixed Hindi-English) (16-25)
  { id: 16, text: "Hello, mujhe payroll system chahiye", lang: 'hinglish', expectedIntent: 'discovery', expectedNumbers: [], expectedCurrency: [] },
  { id: 17, text: "Humare paas 100 employees hain aur humein automated payroll chahiye", lang: 'hinglish', expectedIntent: 'discovery', expectedNumbers: [100], expectedCurrency: [] },
  { id: 18, text: "Yeh bahut mehnga hai, humein discount chahiye", lang: 'hinglish', expectedIntent: 'objection', expectedNumbers: [], expectedCurrency: [] },
  { id: 19, text: "Mujhe human manager se baat karni hai", lang: 'hinglish', expectedIntent: 'escalation', expectedNumbers: [], expectedCurrency: [] },
  { id: 20, text: "Kya aap 20% discount de sakte hain?", lang: 'hinglish', expectedIntent: 'negotiation', expectedNumbers: [20], expectedCurrency: [] },
  { id: 21, text: "Payroll automation ke liye proposal banaiye", lang: 'hinglish', expectedIntent: 'proposal', expectedNumbers: [], expectedCurrency: [] },
  { id: 22, text: "Humare business ke liye best solution match karo", lang: 'hinglish', expectedIntent: 'matching', expectedNumbers: [], expectedCurrency: [] },
  { id: 23, text: "Main ye deal nahi kar raha, yeh bahut costly hai", lang: 'hinglish', expectedIntent: 'objection', expectedNumbers: [], expectedCurrency: [] },
  { id: 24, text: "Customer memory mein yeh record save karo", lang: 'hinglish', expectedIntent: 'memory', expectedNumbers: [], expectedCurrency: [] },
  { id: 25, text: "Sales progression stage advance karo", lang: 'hinglish', expectedIntent: 'progression', expectedNumbers: [], expectedCurrency: [] },

  // Currency and pricing utterances (26-28)
  { id: 26, text: "The annual contract costs ₹50,000 per year", lang: 'english', expectedIntent: 'discovery', expectedNumbers: [50000], expectedCurrency: [50000] },
  { id: 27, text: "Humne ₹75,000 budget allocate kiya hai", lang: 'hinglish', expectedIntent: 'discovery', expectedNumbers: [75000], expectedCurrency: [75000] },
  { id: 28, text: "The quote is Rs. 1,50,000 for the full implementation", lang: 'english', expectedIntent: 'proposal', expectedNumbers: [150000], expectedCurrency: [150000] },

  // Ambiguous and refusal utterances (29-32)
  { id: 29, text: "Maybe we can consider it next quarter", lang: 'english', expectedIntent: 'general', expectedNumbers: [], expectedCurrency: [] },
  { id: 30, text: "I'm not sure if this is the right time", lang: 'english', expectedIntent: 'general', expectedNumbers: [], expectedCurrency: [] },
  { id: 31, text: "Mujhe pata nahi, sochte hain", lang: 'hinglish', expectedIntent: 'general', expectedNumbers: [], expectedCurrency: [] },
  { id: 32, text: "The implementation will take 6 months and cost around ₹2,00,000", lang: 'english', expectedIntent: 'proposal', expectedNumbers: [6, 200000], expectedCurrency: [200000] },
];

console.log('=== HINDI/HINGLISH INTELLIGENCE EVALUATION DATASET ===\n');
console.log(`Total test cases: ${testCases.length}\n`);

// Run intent detection accuracy test
let intentCorrect = 0;
let langCorrect = 0;
let numberCorrect = 0;
let currencyCorrect = 0;
const failures = [];

testCases.forEach(tc => {
  const detectedIntent = detectIntent(tc.text);
  const detectedLang = detectLanguage(tc.text);
  const detectedNumbers = _extract_all_numbers(tc.text);
  const detectedCurrency = _extract_indian_currency(tc.text);

  const intentMatch = detectedIntent === tc.expectedIntent;
  const langMatch = detectedLang === tc.lang;
  const numbersMatch = JSON.stringify(detectedNumbers.sort((a,b)=>a-b)) === JSON.stringify(tc.expectedNumbers.sort((a,b)=>a-b));
  const currencyMatch = JSON.stringify(detectedCurrency.sort((a,b)=>a-b)) === JSON.stringify(tc.expectedCurrency.sort((a,b)=>a-b));

  if (intentMatch) intentCorrect++;
  if (langMatch) langCorrect++;
  if (numbersMatch) numberCorrect++;
  if (currencyMatch) currencyCorrect++;

  if (!intentMatch || !langMatch || !numbersMatch || !currencyMatch) {
    failures.push({
      id: tc.id,
      text: tc.text,
      expectedIntent: tc.expectedIntent,
      detectedIntent,
      expectedLang: tc.lang,
      detectedLang,
      expectedNumbers: tc.expectedNumbers,
      detectedNumbers,
      expectedCurrency: tc.expectedCurrency,
      detectedCurrency,
    });
  }
});

const total = testCases.length;
console.log('INTENT DETECTION ACCURACY:');
console.log(`  Correct: ${intentCorrect}/${total} (${((intentCorrect/total)*100).toFixed(1)}%)`);
console.log(`\nLANGUAGE DETECTION ACCURACY:`);
console.log(`  Correct: ${langCorrect}/${total} (${((langCorrect/total)*100).toFixed(1)}%)`);
console.log(`\nNUMBER EXTRACTION ACCURACY:`);
console.log(`  Correct: ${numberCorrect}/${total} (${((numberCorrect/total)*100).toFixed(1)}%)`);
console.log(`\nCURRENCY EXTRACTION ACCURACY:`);
console.log(`  Correct: ${currencyCorrect}/${total} (${((currencyCorrect/total)*100).toFixed(1)}%)`);

if (failures.length > 0) {
  console.log('\n=== FAILURES ===');
  failures.forEach(f => {
    console.log(`\nCase ${f.id}: "${f.text}"`);
    console.log(`  Intent: expected=${f.expectedIntent}, detected=${f.detectedIntent}`);
    console.log(`  Lang: expected=${f.expectedLang}, detected=${f.detectedLang}`);
    console.log(`  Numbers: expected=${JSON.stringify(f.expectedNumbers)}, detected=${JSON.stringify(f.detectedNumbers)}`);
    console.log(`  Currency: expected=${JSON.stringify(f.expectedCurrency)}, detected=${JSON.stringify(f.detectedCurrency)}`);
  });
}

// Save results to JSON
const results = {
  dataset: testCases,
  summary: {
    total,
    intentCorrect,
    langCorrect,
    numberCorrect,
    currencyCorrect,
    intentAccuracy: ((intentCorrect/total)*100).toFixed(1),
    langAccuracy: ((langCorrect/total)*100).toFixed(1),
    numberAccuracy: ((numberCorrect/total)*100).toFixed(1),
    currencyAccuracy: ((currencyCorrect/total)*100).toFixed(1),
  },
  failures,
  timestamp: new Date().toISOString(),
};

fs.writeFileSync(
  path.join(__dirname, 'voice-evaluation-results.json'),
  JSON.stringify(results, null, 2)
);

console.log('\nResults saved to voice-evaluation-results.json');
