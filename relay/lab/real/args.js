// Small helpers of the kit's two scripts: their few options (--name value pairs and plain words) and error texts
// without addresses.
'use strict';

function parseArgs(argv) {
  const opts = { _: [] };
  for (let i = 0; i < argv.length; i += 1) {
    const a = argv[i];
    if (a.startsWith('--')) {
      const v = argv[i + 1];
      if (v === undefined || v.startsWith('--')) throw new Error(`${a} needs a value`);
      opts[a.slice(2)] = v;
      i += 1;
    } else opts._.push(a);
  }
  return opts;
}

// "host:port,host:port" -> [{ host, port }]
function parseStun(text) {
  return String(text).split(',').map((x) => {
    const at = x.lastIndexOf(':');
    const port = Number(x.slice(at + 1));
    if (at < 1 || !Number.isInteger(port) || port < 1 || port > 65535) throw new Error(`not host:port: ${x}`);
    return { host: x.slice(0, at), port };
  });
}

// an error text without addresses (a failed connect names the address it tried)
const scrub = (text) => String(text).replace(/\b\d{1,3}(\.\d{1,3}){3}(:\d+)?\b/g, '<address>').replace(/\[?\b[0-9a-f]{0,4}(:[0-9a-f]{0,4}){2,7}\]?(:\d+)?/gi, '<address>');

module.exports = { parseArgs, parseStun, scrub };
