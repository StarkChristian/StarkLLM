// Which local model writes which language well enough: backend/app/core/model_languages.json, measured with
// eval/model-languages. The same rule as backend/app/services/model_languages.py (there it is explained); both are tested
// with backend/tests/model_language_cases.json. Used for the model the first start downloads or chooses.
const fs = require('fs');
const path = require('path');

const GRADES = ['poor', 'unknown', 'usable', 'good']; // worst first

const languagesFile = (engineDir) => path.join(engineDir, 'backend', 'app', 'core', 'model_languages.json');

// The table, or null when the file is missing or broken (then no model is judged by its languages).
function loadLanguages(file) {
  try {
    const data = JSON.parse(fs.readFileSync(file, 'utf8'));
    return Array.isArray(data.models) ? data : null;
  } catch (e) {
    return null;
  }
}

const codeOf = (language) => String(language || '').trim().toLowerCase().replace('_', '-').split('-')[0];

function grade(name, language, data) {
  const [family, tag = ''] = String(name || '').trim().toLowerCase().split(/:(.*)/s);
  const size = tag.match(/^(e?[0-9.]+b)(?:-|$)/);
  const entry = ((data && data.models) || []).find((m) => m.family === family
    && (size ? m.sizes.includes(size[1]) : (!tag || tag === 'latest') && m.latest));
  const found = entry && entry.grades && entry.grades[codeOf(language)];
  return GRADES.includes(found) ? found : 'unknown';
}

const rank = (name, language, data) => GRADES.indexOf(grade(name, language, data));

// The first of the names unless it is poor in the language: then the best of the others, the first of equals.
function best(names, language, data) {
  if (grade(names[0], language, data) !== 'poor') return names[0];
  return names.reduce((a, b) => (rank(b, language, data) > rank(a, language, data) ? b : a));
}

module.exports = { languagesFile, loadLanguages, grade, best, GRADES };
