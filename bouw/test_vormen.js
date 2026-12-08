// Test voor enkelvoud en meervoud van begrippen in de lezer (termVormen in bouw/lezer/lezer.js).
// Gebruik: node bouw/test_vormen.js   (test_omzetten.py roept het aan als node er is)
const fs = require('fs'), path = require('path');
const src = fs.readFileSync(path.join(__dirname, 'lezer', 'lezer.js'), 'utf8');
const begin = src.indexOf('const VZ = '), eind = src.indexOf('const TERMEN = {}');
const termVormen = new Function(src.slice(begin, eind) + '; return termVormen;')();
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
console.log(`test_vormen: ${moet.length + niet.length - fout} van ${moet.length + niet.length} gevallen in orde`);
process.exit(fout ? 1 : 0);
