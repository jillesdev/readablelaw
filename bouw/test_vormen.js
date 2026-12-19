// Test voor enkelvoud en meervoud van begrippen in de lezer (termVormen in bouw/lezer/lezer.js).
// Gebruik: node bouw/test_vormen.js   (test_omzetten.py roept het aan als node er is)
const fs = require('fs'), path = require('path');
const src = fs.readFileSync(path.join(__dirname, 'lezer', 'lezer.js'), 'utf8');
const begin = src.indexOf('const VZ = '), eind = src.indexOf('const TERMEN = {}');
const termVormen = new Function(src.slice(begin, eind) + '; return termVormen;')();
// gewone woorden die er net zo uitzien als een begrip (19 december 2026: "derde land" kreeg de definitie van "derde")
const b2 = src.indexOf('const GEEN_BEGRIP = '), e2 = src.indexOf('// opts.gezien:');
const geenBegrip = new Function(src.slice(b2, e2) + '; return geenBegrip;')();
const context = [   // term, taal, tekst ervoor, tekst erna, is het een gewoon woord?
  ['derde', 'nl', 'doorgifte aan een ', ' land', true], ['derde', 'nl', 'naar ', ' landen of', true], ['derde', 'nl', 'van een ', ', behalve', false],
  ['subject', 'en', 'shall be ', ' to the', true], ['Subject', 'en', '', ' matter', true], ['subjects', 'en', 'of data ', ', as', true], ['subjects', 'en', 'the ', ' of testing', false],
];
const moet = [
  ['consumer', 'en', 'consumers'], ['entity', 'en', 'entities'], ['personal data breach', 'en', 'personal data breaches'],
  ['provider of trust services', 'en', 'providers of trust services'], ['small enterprises', 'en', 'small enterprise'],
  ['online platform', 'en', 'online platforms'], ['process', 'en', 'processes'],
  ['consument', 'nl', 'consumenten'], ['bevoegde autoriteit', 'nl', 'bevoegde autoriteiten'], ['lidstaat', 'nl', 'lidstaten'],
  ['persoon', 'nl', 'personen'], ['verwerker', 'nl', 'verwerkers'], ['onlineplatform', 'nl', 'onlineplatforms'],
  ['handelaar', 'nl', 'handelaren'], ['risico', 'nl', "risico's"], ['instantie', 'nl', 'instanties'],
  ['elektronisch identificatiemiddel', 'nl', 'elektronische identificatiemiddelen'], ['ondernemingen', 'nl', 'onderneming'],
];
const niet = [['data', 'en', 'datas'], ['means', 'en', 'mean'], ['access', 'en', 'acces'], ['persoonsgegevens', 'nl', 'persoonsgegeven'], ['gegevens', 'nl', 'gegeven']];
let fout = 0;
for (const [t, l, v] of moet) if (!termVormen(t, l).includes(v)) { fout++; console.log(`  FOUT  ${t} (${l}) mist ${v}: ${termVormen(t, l).join(' | ')}`); }
for (const [t, l, v] of niet) if (termVormen(t, l).includes(v)) { fout++; console.log(`  FOUT  ${t} (${l}) geeft ten onrechte ${v}`); }
for (const [t, l, v, n, ja] of context) if (geenBegrip(t, l, v, n) !== ja) { fout++; console.log(`  FOUT  ${v}[${t}]${n} (${l}) ${ja ? 'is hier geen' : 'is hier wel een'} begrip`); }
const alle = moet.length + niet.length + context.length;
console.log(`test_vormen: ${alle - fout} van ${alle} gevallen in orde`);
process.exit(fout ? 1 : 0);
