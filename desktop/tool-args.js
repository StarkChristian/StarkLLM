// The arguments of a tool call against the tool's input schema, before anything runs (#569). The same check as
// backend/app/services/tool_args.py: type, required, properties, additionalProperties: false, enum, const, items,
// minItems/maxItems, minLength/maxLength, minimum/maximum, anyOf/oneOf/allOf; anything else ($ref, format, pattern)
// is accepted. An optional argument given as null counts as not given.
// Used by the tools of MCP servers (mcp.js), n8n (n8n.js) and the web task (webtask-core.js): when the arguments do
// not match, the tool does not run and the model gets one short note to call again with the right arguments.

const MAX_PROBLEMS = 3;
const DEPTH = 12;

const TYPES = {
  string: (v) => typeof v === 'string',
  integer: (v) => typeof v === 'number' && Number.isInteger(v),
  number: (v) => typeof v === 'number' && Number.isFinite(v),
  boolean: (v) => typeof v === 'boolean',
  array: (v) => Array.isArray(v),
  object: (v) => v !== null && typeof v === 'object' && !Array.isArray(v),
  null: (v) => v === null,
};

const where = (path) => (path ? `argument "${path}"` : 'the arguments');
const join = (path, key) => (path ? `${path}.${key}` : key);
const isObj = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

function typeOk(value, kind) {
  const known = (Array.isArray(kind) ? kind : [kind]).filter((k) => TYPES[k]);
  return !known.length || known.some((k) => TYPES[k](value));
}

// what does not match, as short English lines (empty: it matches)
function problems(value, schema, path = '', depth = 0) {
  if (!isObj(schema) || depth > DEPTH) return [];
  let out = [];
  for (const key of ['anyOf', 'oneOf']) {
    const options = schema[key];
    if (Array.isArray(options) && options.length && !options.some((o) => !problems(value, o, path, depth + 1).length)) {
      out.push(`${where(path)} matches none of the allowed forms`);
    }
  }
  if (Array.isArray(schema.allOf)) for (const part of schema.allOf) out = out.concat(problems(value, part, path, depth + 1));
  if (schema.type !== undefined && !typeOk(value, schema.type)) {
    const name = Array.isArray(schema.type) ? schema.type.join(' or ') : String(schema.type);
    return out.concat(`${where(path)} must be ${/^[aeiou]/.test(name) ? 'an' : 'a'} ${name}`);
  }
  if (Array.isArray(schema.enum) && !schema.enum.some((x) => same(x, value))) {
    out.push(`${where(path)} must be one of: ${schema.enum.slice(0, 8).join(', ')}`);
  }
  if ('const' in schema && !same(schema.const, value)) out.push(`${where(path)} must be ${JSON.stringify(schema.const)}`);
  if (isObj(value)) {
    const props = isObj(schema.properties) ? schema.properties : {};
    const required = Array.isArray(schema.required) ? schema.required.filter((r) => typeof r === 'string') : [];
    for (const key of required) if (value[key] === undefined || value[key] === null) out.push(`${where(join(path, key))} is missing`);
    for (const [key, item] of Object.entries(value)) {
      if (item === null && !required.includes(key)) continue; // an optional argument given as null: as if not given
      if (Object.prototype.hasOwnProperty.call(props, key)) out = out.concat(problems(item, props[key], join(path, key), depth + 1));
      else if (schema.additionalProperties === false) out.push(`${where(join(path, key))} is not a parameter of this tool`);
    }
  } else if (Array.isArray(value)) {
    if (Number.isInteger(schema.minItems) && value.length < schema.minItems) out.push(`${where(path)} needs at least ${schema.minItems} item(s)`);
    if (Number.isInteger(schema.maxItems) && value.length > schema.maxItems) out.push(`${where(path)} has more than ${schema.maxItems} items`);
    if (isObj(schema.items)) {
      for (let i = 0; i < Math.min(value.length, 100); i++) {
        const found = problems(value[i], schema.items, `${path}[${i}]`, depth + 1);
        if (found.length) return out.concat(found);
      }
    }
  } else if (typeof value === 'string') {
    if (Number.isInteger(schema.minLength) && value.length < schema.minLength) out.push(`${where(path)} is too short`);
    if (Number.isInteger(schema.maxLength) && value.length > schema.maxLength) out.push(`${where(path)} is too long (at most ${schema.maxLength} characters)`);
  } else if (typeof value === 'number') {
    if (typeof schema.minimum === 'number' && value < schema.minimum) out.push(`${where(path)} must be at least ${schema.minimum}`);
    if (typeof schema.maximum === 'number' && value > schema.maximum) out.push(`${where(path)} must be at most ${schema.maximum}`);
  }
  return out;
}

// the problems of the arguments of a call against a tool's "parameters" schema (no schema: none)
function check(args, parameters) {
  if (!isObj(parameters)) return [];
  return problems(isObj(args) ? args : {}, { ...parameters, type: 'object' });
}

// The app's own tools (the web task) read numbers with Number() and yes/no loosely: "3" for a number and "true" for
// a yes are taken as they were meant before the check, at the top level of the arguments only.
function coerce(args, parameters) {
  if (!isObj(args) || !isObj(parameters) || !isObj(parameters.properties)) return args;
  const out = { ...args };
  for (const [key, spec] of Object.entries(parameters.properties)) {
    const v = out[key];
    if (typeof v !== 'string' || !isObj(spec)) continue;
    if ((spec.type === 'integer' || spec.type === 'number') && /^\s*-?\d+(\.\d+)?\s*$/.test(v)) out[key] = Number(v);
    else if (spec.type === 'boolean' && /^(true|false)$/i.test(v.trim())) out[key] = v.trim().toLowerCase() === 'true';
  }
  return out;
}

// the short note for the model (and the result the chat gets instead of a run)
function note(tool, found) {
  const what = found.slice(0, MAX_PROBLEMS).join('; ') + (found.length > MAX_PROBLEMS ? `; and ${found.length - MAX_PROBLEMS} more` : '');
  return `Error: the app did not run the tool ${tool}: ${what}. Call the tool once more with arguments that match its parameters, or answer without the tool.`.slice(0, 600);
}

module.exports = { problems, check, coerce, note };
